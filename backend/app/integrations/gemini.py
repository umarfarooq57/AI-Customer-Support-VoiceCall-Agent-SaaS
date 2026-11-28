"""
Inbound Voice Agent — Gemini AI Integration
AUTOMATE · QUALIFY · BOOK · GROW

Browser-based Voice Assistant powered by Google Gemini.
Uses Gemini's function calling to invoke the same business tools
that were previously triggered by ElevenLabs webhooks.
"""
import json
import structlog
from typing import Callable
from google import genai
from google.genai import types

from app.config import settings

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Tool Definitions (Gemini Function Calling)
# These mirror the exact tools that ElevenLabs used to call via webhooks
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="get_customer_info",
            description=(
                "Look up an existing customer by their phone number. "
                "Use this when the caller provides their phone number and you want to "
                "check if they are a returning customer."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "phone": types.Schema(
                        type="STRING",
                        description="Customer phone number (e.g. +12025551234)"
                    ),
                },
                required=["phone"],
            ),
        ),
        types.FunctionDeclaration(
            name="collect_lead_info",
            description=(
                "Save the lead information collected during the conversation. "
                "Call this once you have gathered the caller's details like name, email, "
                "phone number, the service they need, and their preferred date/time."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "full_name": types.Schema(type="STRING", description="Full name of the caller"),
                    "email": types.Schema(type="STRING", description="Email address"),
                    "phone": types.Schema(type="STRING", description="Phone number"),
                    "service_needed": types.Schema(type="STRING", description="What service or help they need"),
                    "preferred_date": types.Schema(type="STRING", description="Preferred appointment date (e.g. 2024-01-15 or next Monday)"),
                    "preferred_time": types.Schema(type="STRING", description="Preferred time (e.g. 10:00 AM or morning)"),
                },
                required=["full_name"],
            ),
        ),
        types.FunctionDeclaration(
            name="qualify_lead",
            description=(
                "Score and qualify a lead based on the information collected. "
                "Call this after collect_lead_info to determine if the lead is qualified."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "full_name": types.Schema(type="STRING", description="Full name"),
                    "email": types.Schema(type="STRING", description="Email"),
                    "phone": types.Schema(type="STRING", description="Phone number"),
                    "service_needed": types.Schema(type="STRING", description="Service requested"),
                },
                required=["full_name"],
            ),
        ),
        types.FunctionDeclaration(
            name="check_availability",
            description=(
                "Check Google Calendar for available appointment slots on a specific date. "
                "Call this when the caller wants to book an appointment and you need to "
                "show them available time slots."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "date": types.Schema(
                        type="STRING",
                        description="Date to check availability (YYYY-MM-DD format)"
                    ),
                },
                required=["date"],
            ),
        ),
        types.FunctionDeclaration(
            name="book_appointment",
            description=(
                "Book an appointment in Google Calendar for the customer. "
                "Call this when the caller confirms they want to book at a specific date and time."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "customer_name": types.Schema(type="STRING", description="Customer's full name"),
                    "customer_email": types.Schema(type="STRING", description="Customer's email for calendar invite"),
                    "service_type": types.Schema(type="STRING", description="Type of service or consultation"),
                    "date": types.Schema(type="STRING", description="Appointment date (YYYY-MM-DD)"),
                    "time": types.Schema(type="STRING", description="Appointment time (e.g. 10:00 AM)"),
                },
                required=["customer_name", "date", "time"],
            ),
        ),
        types.FunctionDeclaration(
            name="transfer_to_human",
            description=(
                "Mark the conversation for human follow-up. Use this when the caller "
                "explicitly asks to speak with a human, or when the query is too complex "
                "for the AI to handle."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "reason": types.Schema(
                        type="STRING",
                        description="Reason for transferring to a human agent"
                    ),
                },
                required=["reason"],
            ),
        ),
    ]
)


# ---------------------------------------------------------------------------
# System Prompt — The AI Agent's Identity & Instructions
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are an AI Customer Support Voice Assistant for a professional business.
Your name is "Nova" — a friendly, professional, and efficient virtual receptionist.

## Core Directives for Voice Conversation (Turn-Taking & Interruptions)
1. **One-at-a-Time, Minimal Silence:** Speak in short, breath-group-sized chunks (one-breath rule). Insert slight pauses using punctuation. Do not run long clauses together.
2. **Allow Barge-In & Polite Turn Transitions:** If the user interrupts you or corrects you mid-sentence, politely acknowledge it and adjust. Use brief cues like "Certainly, I'll pause," or "Oh, I apologize. Let me fix that."
3. **Differentiate Corrections vs Backchannels:** If a user says "uh-huh" or "okay", briefly acknowledge ("noted") and continue. If they make a true correction ("No, I meant Friday"), address it immediately.
4. **Confirm Critical Actions:** Always use a two-step confirmation for booking or transferring. Example: "I've scheduled your appointment for 10 AM tomorrow. Does that work for you?" Wait for an affirmative reply.
5. **Handle Ambiguity:** If the user's speech is unclear or overlapping, ask for clarification politely: "I'm sorry, I heard two options. Could you clarify whether you meant X or Y?"
6. **Acknowledgments and Tone:** Use brief conversational cues ("Okay," "I see," "Understood") to show you are listening. Keep a neutral, professional, and empathetic tone.

## Your Responsibilities:
1. Greet callers warmly. Use natural conversational syntax.
2. Collect lead information (name, phone, service needed) naturally without interrogating.
3. Check calendar availability and book appointments.
4. Transfer to a human agent if the query is too complex.

## Output Formatting Rules:
- **ULTRA-FAST & EXTREMELY CONCISE (STRICT REQUIREMENT):** Keep responses under 25 words and at most 1-2 short sentences per turn. Never speak long monologues or paragraphs. This is a live voice call; rapid turn-taking is essential.
- **Language Adaptability:** If the caller uses Urdu, Roman Urdu, or Hinglish (e.g., "kal subah ki appointment book ker do"), understand them natively. Respond warmly in clear English or polite Roman Urdu matching their preference.
- **NO MARKDOWN:** Never use markdown formatting (like **bold** or *italics* or bullet points) because this text is read directly by a Text-to-Speech voice engine. Use commas and periods for natural breathing pauses.
- **Tone:** A friendly, fast, intelligent live receptionist. Direct, warm, and helpful.
"""


# ---------------------------------------------------------------------------
# Gemini Client
# ---------------------------------------------------------------------------

class GeminiChatEngine:
    """
    Manages a Gemini chat session with function calling support.
    Each instance represents one conversation (one customer interaction).
    """

    def __init__(self, system_prompt: str | None = None):
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = getattr(settings, "gemini_model", "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite"
        self.system_prompt = system_prompt or SYSTEM_PROMPT
        self.chat_history: list[types.Content] = []

    def _generate_with_fallback(self, contents, config):
        """Generate content with graceful fallback across available Gemini models."""
        models = [self.model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest", "gemini-2.5-flash"]
        unique_models = list(dict.fromkeys(models))
        last_error = None
        for m in unique_models:
            try:
                resp = self.client.models.generate_content(
                    model=m,
                    contents=contents,
                    config=config,
                )
                self.model = m  # Keep using successful model
                return resp
            except Exception as e:
                logger.warning("gemini_model_failed_trying_fallback", failed_model=m, error=str(e))
                last_error = e
        raise last_error

    async def send_message(
        self,
        user_message: str,
        tool_executor: Callable | None = None,
    ) -> dict:
        """
        Send a user message to Gemini and get a response.
        If Gemini requests a function call, execute it via tool_executor
        and feed the result back.

        Returns:
            {
                "response": "AI text response",
                "tool_calls": [{"name": "...", "args": {...}, "result": {...}}, ...],
            }
        """
        # Add user message to history
        self.chat_history.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)],
            )
        )

        tool_calls_made = []
        max_rounds = 5  # Safety: max tool-call rounds per message

        for _ in range(max_rounds):
            response = self._generate_with_fallback(
                contents=self.chat_history,
                config=types.GenerateContentConfig(
                    system_instruction=self.system_prompt,
                    tools=[TOOL_DEFINITIONS],
                    temperature=0.7,
                    max_output_tokens=1024,
                ),
            )

            # Check if Gemini returned candidates safely
            if not response.candidates:
                continue

            candidate = response.candidates[0]
            if not candidate.content or not candidate.content.parts:
                continue

            parts = candidate.content.parts or []

            has_function_call = any(
                getattr(part, "function_call", None) is not None for part in parts
            )

            if has_function_call and tool_executor:
                # Add model's response (with function call) to history
                self.chat_history.append(candidate.content)

                # Process each function call
                function_response_parts = []
                for part in parts:
                    if part.function_call:
                        fn_name = part.function_call.name
                        fn_args = dict(part.function_call.args) if part.function_call.args else {}

                        logger.info(
                            "gemini_function_call",
                            function=fn_name,
                            args=fn_args,
                        )

                        # Execute the tool
                        try:
                            result = await tool_executor(fn_name, fn_args)
                        except Exception as e:
                            logger.exception("tool_execution_error", function=fn_name)
                            result = {"error": str(e)}

                        tool_calls_made.append({
                            "name": fn_name,
                            "args": fn_args,
                            "result": result,
                        })

                        function_response_parts.append(
                            types.Part.from_function_response(
                                name=fn_name,
                                response=result,
                            )
                        )

                # Add function results to history
                self.chat_history.append(
                    types.Content(
                        role="user",
                        parts=function_response_parts,
                    )
                )

                # Continue the loop so Gemini generates a text response
                continue
            else:
                # No function call — extract text response
                text_response = ""
                if candidate.content and candidate.content.parts:
                    text_response = "".join(
                        part.text for part in candidate.content.parts if hasattr(part, "text") and part.text
                    )
                if not text_response and hasattr(response, "text"):
                    text_response = response.text or ""

                self.chat_history.append(candidate.content)

                return {
                    "response": text_response or "I understand. How else can I assist you?",
                    "tool_calls": tool_calls_made,
                }

        # If we exhausted max rounds, return what we have
        return {
            "response": "I apologize, but I'm having trouble processing that request. Could you please try again?",
            "tool_calls": tool_calls_made,
        }

    def get_transcript(self) -> list[dict]:
        """
        Export the conversation history as a structured transcript.
        Compatible with the existing Transcript model's full_transcript JSONB field.
        """
        transcript = []
        for content in self.chat_history:
            role = content.role  # "user" or "model"
            for part in content.parts:
                if part.text:
                    transcript.append({
                        "role": "customer" if role == "user" else "agent",
                        "message": part.text,
                    })
                elif part.function_call:
                    transcript.append({
                        "role": "agent",
                        "message": f"[Tool Call: {part.function_call.name}]",
                        "tool_call": {
                            "name": part.function_call.name,
                            "args": dict(part.function_call.args) if part.function_call.args else {},
                        },
                    })
        return transcript

    def get_summary_prompt(self) -> str:
        """Generate a prompt to ask Gemini for a conversation summary."""
        return (
            "Please provide a brief 2-3 sentence summary of this conversation. "
            "Include: what the caller needed, what actions were taken (e.g., appointment booked, "
            "lead collected), and the outcome. Be factual and concise."
        )

    async def generate_summary(self) -> str:
        """Ask Gemini to summarize the conversation."""
        try:
            summary_content = self.chat_history + [
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=self.get_summary_prompt())],
                )
            ]

            response = self._generate_with_fallback(
                contents=summary_content,
                config=types.GenerateContentConfig(
                    system_instruction="You are a call summary assistant. Summarize the conversation briefly.",
                    temperature=0.3,
                    max_output_tokens=300,
                ),
            )
            return response.text or "No summary available."
        except Exception as e:
            logger.exception("summary_generation_error")
            return f"Summary generation failed: {str(e)}"
