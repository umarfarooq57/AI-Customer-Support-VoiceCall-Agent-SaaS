# Designing a Conversational Voice AI: Turn-Taking & Interruptions

**Executive Summary:** Building a phone-based AI voice assistant requires careful design to make conversations natural and professional.  Key principles include **allowing caller barge-in** (the caller interrupting the agent) and responding gracefully.  The agent should use **voice activity detection (VAD)** and **timing thresholds** (typically 3–5 seconds of silence before acting) to decide turn-switching.  We recommend explicit **confirmation prompts** for actions (e.g. booking/transfer) and clear prompts to resume after an interruption.  Audio UX patterns (pauses, intonation, and acknowledgment cues like “okay” or “I understand”) signal turn boundaries and show the user they’ve been heard.  For ElevenLabs TTS, a neutral professional voice at moderate speed (≈120–150 wpm) with slight pauses at natural breaks is ideal.  On the Twilio side, use **Programmable Voice Webhooks** and **Media Streams** for real-time audio, `<Gather>` for DTMF input, and SIP/Dial transfer verbs to connect a live agent if needed.  We provide **prompt templates** (short/verbose/transactional styles), a **dialogue state flow** (Mermaid chart), and transcripts illustrating interruptions.  We also outline a testing plan with metrics (latency, interruption success, false-abandon rate, etc.) to ensure a polished system.

## 1. Best Practices for Turn-Taking and Interruptions

- **One-at-a-Time, Minimal Silence:** Human conversation analysis shows overlapping talk is generally avoided and silences between turns kept short.  Design the agent to speak in short, breath-group-sized chunks (one-breath test) and pause briefly at sentence ends.  A good starting rule is to wait ~3–5 seconds of silence before assuming the caller is done. (Twilio’s `<Gather>` defaults to 5s, Amazon Lex uses 3s.) Adjust per question: complex queries warrant longer pauses so as not to cut the caller off mid-answer.

- **Detect End-of-Turn:** Use VAD and semantic endpointing to detect user speech end.  Twilio Media Streams with WebSockets lets you stream raw audio for real-time ASR. OpenAI’s Realtime VAD (server/semantic settings) can tune thresholds and “prefix padding” to avoid early cutting of the user.  Empirically tune the silence timeout per prompt (e.g. longer when asking user to fetch info).  Keep **dead air (agent processing)** separate from user silence: during bot “thinking”, play a filler tone or pause explicitly so the user doesn’t interrupt by mistake.

- **Allow Barge-In:** Always allow the user to interrupt (“barge in”) the agent.  Make barge-in a core policy, not just an on/off switch.  When the caller speaks over the agent’s speech, immediately pause the TTS and handle the new input.  For example, if the caller says “Wait, I meant Friday, not Monday,” this *true correction* must stop the agent to accept the update.  In contrast, brief acknowledgments like “uh-huh” or “okay” are *backchannels*, not new intents: the agent should continue speaking (possibly with a quick “noted”) and not reset the dialog.

- **Differentiate Inputs:** Classify overlapping input into: (a) **true corrections** or new queries (stop and respond); (b) **backchannels/confirmations** (continue current speech and maybe acknowledge); (c) **noise/DTMF** (ignore or use appropriately); (d) **silence/timeouts** (trigger reprompt or end).  For instance, “No, I meant Friday” → true correction (stop audio).  “Uh-huh” or “Okay” → backchannel (continue audio).  Key presses (DTMF) may control menus or confirm steps.  Document this in the dialogue policy: log each event (user speech start, type of input, interruption decision, etc.) for QA and tuning.

- **Polite Turn Transitions:** The agent should signal it’s yielding the floor when stopping, and acknowledge resumptions. For example, upon detecting the user speaking, it might say “Certainly, I’ll pause.” After handling the interruption, the agent can resume with “As I was saying…” or a brief acknowledgment. In general, using short cues like “Okay” or “Noted” bridges turns politely.  Ensure the agent never just cuts off mid-word or jumps topic abruptly (avoid “premature endpointing”).

- **Confirm Critical Actions:** For actions like booking or transferring, always confirm explicitly. A two-step confirmation (“Booked for 3PM on June 10th. Does that look good?”) avoids mistakes.  Use a clear, polite phrasing and wait for an affirmative or DTMF reply. For example: “I’ve scheduled your appointment for **10 AM tomorrow**. Should I proceed with that? Please say ‘yes’ to confirm or press 1.”  This handles both spoken and keypad confirmations.

- **Handle Ambiguity:** If the caller’s speech is unclear or overlapping, the agent should ask for clarification.  E.g. if the user mentions two possible dates, the agent can say, “Just to confirm, did you mean **Friday** or **Saturday**?” If the user speaks over itself, it can parse the entire input (use semantic STT) and rephrase: “I heard Friday and Saturday. Which day works best?” Always encourage the user to state a single action at a time or explicitly confirm choices.

## 2. Prompt Templates and Dialogue Policies

We give templates for system prompts (LLM instructions) and assistant utterances, in **short/concise**, **verbose/polite**, and **transactional** styles.  User utterances are shown in English with Urdu/Hinglish equivalents.

- **System/Assistant Instructions:** The system prompt (or dialog manager rule) should instruct the AI to *allow barge-in*, *classify input*, and *confirm actions*.  For example:
  - *“You are a courteous customer support agent. Allow the caller to interrupt at any time. If the caller speaks before you finish, immediately pause and process their input. Confirm key details with the caller before completing any booking or transfer.”*  
  - *“Policy: Recognize ‘uh-huh’/‘okay’ as backchannels and continue speaking. Recognize corrections (‘No, I meant…’) as interrupting and stop playback.”*

- **Allow Interruptions (Barge-in):**  
  | **Style**       | **Assistant Utterance**                                                         | **Sample User Utterance (English / Urdu)**                     |
  | --------------- | ---------------------------------------------------------------------------- | ------------------------------------------------------------ |
  | *Short/Concise* | *“Yes, of course. I’ll pause now.”*                                           | *“Actually, 2 PM chalega.” / “Asal mein, do baje chalega.”* (Actually, 2 PM will do.)  |
  | *Verbose/Polite*| *“Certainly. Please go ahead — I’ll pause and listen.”*                        | *“Nahi, Friday waali appointment nahi chahiye.”* (No, I don’t want the Friday appointment.) |
  | *Transactional* | *“Understood. I’m pausing my response. [Pause] Let me know what you need.”*    | *“Mujhe Saturday subah chahiye.”* (I need Saturday morning.)    |

- **Yield and Resume:**  
  | **Style**       | **Assistant Utterance**                                                         |
  | --------------- | ---------------------------------------------------------------------------- |
  | *Short*         | *“Got it, resuming now.”*                                                     |
  | *Verbose*       | *“Okay, I apologize. Let me continue from where I left off.”*                  |
  | *Transactional* | *“Continuing… [brief pause] …I have noted your change and updated the schedule.”* |

- **Confirm Actions (Booking/Transfers):**  
  | **Style**       | **Assistant Utterance**                                                         |
  | --------------- | ---------------------------------------------------------------------------- |
  | *Short*         | *“Booked for **3 PM** tomorrow. Confirm?”*                                     |
  | *Verbose*       | *“Your appointment is set for **3 PM tomorrow**. Can you please confirm this?”* |
  | *Transactional* | *“Appointment at **3 PM** on *June 10* is scheduled (Press 1 to confirm).”*     |

- **Handle Ambiguity / Overlap:**  
  | **Style**       | **Assistant Utterance**                                                         |
  | --------------- | ---------------------------------------------------------------------------- |
  | *Short*         | *“Sorry, I didn’t catch that. Did you mean X or Y?”*                            |
  | *Verbose*       | *“I’m sorry, I heard two options. Could you clarify whether you meant **Option A** or **Option B**?”* |
  | *Transactional* | *“Please confirm: did you say ‘X’ or ‘Y’? Or press 1 for X and 2 for Y.”*       |

*(Examples: “Aap ko kya chaahiye, appointment ya transfer? (What do you want: an appointment or a transfer?)” in English vs Urdu.)* 

These templates should be adapted to context (system prompt vs actual spoken output).  The **system prompt** given to the AI might be as simple as “Always yield when user interrupts” or more detailed about classifying backchannels.  The **user prompt** examples above (in Urdu/Hinglish) illustrate likely interruptions or corrections.

## 3. UX Patterns, Audio Cues, and Voice Parameters

- **Acknowledgments and Fillers:** Follow voice UI guidelines to make speech natural. Use brief acknowledgment cues (e.g. “Okay,” “I see,” “Understood”) to show you’ve heard the caller.  These conversational “backchannel” words let the user know the agent is listening. Similarly, using the caller’s name occasionally or polite markers (“Certainly,” “Of course”) makes the tone friendly. Avoid jargon and speak naturally (use contractions, casual syntax).

- **Pauses and Prosody:** Insert slight pauses at sentence boundaries (e.g. 0.3–0.5 s) to mimic human rhythm and allow interruption. Alexa design guidance, for example, shows half-second pauses between steps in a sequence. Don’t run clauses together – break long utterances into manageable chunks (one-breath rule). At the end of a question or confirmation prompt, pause briefly before expecting the user to speak. 

- **Tone & Pace:** Choose a **neutral, professional voice**. ElevenLabs offers expressive voices; pick one rated for clarity/empathy (e.g. “Rachel” or “Bella” for female, or “Elliot” for male). Set a moderate speaking rate (around 1.0× default, roughly 120–150 words/minute) and clear enunciation. Avoid a monotone; use slight pitch variation or emphasis on keywords (ElevenLabs can add **emphasis tags** or punctuation to guide prosody). For example, stress times (“**3 PM** tomorrow”) or insert breath-like pauses. 

- **Fallback & Alerts:** If the user goes silent or the agent is thinking, use subtle audio cues rather than dead silence. For instance, a brief chime or the agent saying “One moment, please” or “Let me check…” before a pause. If using ElevenLabs, you could synthesize a short “uh” or click to indicate listening. Twilio’s `<Pause>` verb can insert silences if needed. Use a gentle ringback or hold music only during long waits (typically only if external tools require time), to distinguish from endpoint delays.

- **Fallback to DTMF/Text:** Always offer DTMF options for critical steps. For example: “Press 1 to confirm or say ‘yes’.”  This is especially important if ASR fails or line quality is poor. As Michael Oeth notes, a mature voice AI should “know when to let the caller press a key” (e.g. background noise, secure PIN entry, quick yes/no). If the caller’s language is mixed English/Urdu (Hinglish), ensure the ASR supports both or prompt them to use keypad for reliability.

## 4. Twilio Integration Considerations

- **Call Flow (Webhooks):** Configure your Twilio phone number’s webhook to point to your backend (e.g. a FastAPI `webhooks.py`). Use TwiML verbs or `<Stream>` to control the call. For example, on an incoming call Twilio `POST`s to your `/voice` endpoint; your app can respond with `<Say>` (TTS) or `<Dial>` (transfer) as TwiML. When deploying an AI agent, use `<Start><Stream>` to open a media stream to your AI (via WebSockets). This sends raw audio to your server in real time, where you run speech-to-text and LLM inference, then stream TTS output back to Twilio.

- **Real-Time Streaming:** **Twilio Media Streams** enables bidirectional streaming: Twilio will send the caller’s audio to your AI, and you can send back audio for Twilio to play. This minimizes latency and allows the agent to respond mid-call. (Note: DTMF tones are not passed in unidirectional streams, only inbound for bidirectional streams, so if you need number input use TwiML `<Gather>` instead.) Ensure low network latency and keep audio chunks small. Use Twilio’s status callbacks (in `<Dial>`) to track call progress and transfer completions.

- **SIP Transfer:** For handing off to a live agent, you can either use TwiML `<Dial>` with a `<Number>` or `<Sip>` (to connect to an agent’s phone or softphone), or use SIP REFER as shown in Twilio’s Elastic SIP Trunking docs. For example, `<Dial><Number>` to customer service line, or send a SIP REFER via TwiML to transfer. Configure these in your call flow logic so the AI can say “Transferring you now,” then invoke the transfer. (On Twilio, enable call transfers on your SIP trunk or use `<Refer>` in Studio.)

- **DTMF Fallback:** Use Twilio’s `<Gather>` verb to collect keypad input when needed. For instance, after asking a yes/no or menu question, do `<Gather input="dtmf">`. This ensures that if ASR fails (accent, noise, unintended speech), the user can still respond.  As noted, “sometimes that means… press 1”. Track input via events so that if a user doesn’t respond by voice, the conversation can fall back to DTMF. (E.g. if user says nothing, Twilio can timeout and re-prompt or accept DTMF on timeout.)

- **Latency Mitigation:** Keep responses short and avoid heavy background processing. Use a fast TTS engine (ElevenLabs is cloud-based but fast). Pre-generate any likely prompts. For speech recognition and LLM calls, use asynchronous handling to stream partial transcripts if possible. Monitor round-trip time: aim for sub-500ms ASR and TTS latency. Use caching (e.g. for repeated phrases) if needed. Handle jitter by buffering a tiny bit of audio before deciding endpoint (semantic VAD can help distinguish short pause vs end-of-turn).

## 5. Implementation Checklist & Dialogue State Machine

**Checklist:**  
- [ ] **Audio Input:** Set up Twilio Media Streams (bidirectional) to send call audio to your server. Verify WebSocket connectivity and correct audio format.  
- [ ] **Speech Recognition:** Integrate a low-latency ASR (like Deepgram, Whisper, or OpenAI streaming). Tune endpoint detection (silence vs semantic end).  
- [ ] **LLM Prompting:** Define clear system prompts (LLM instructions) enforcing the turn-taking policy (allow interrupts, confirm actions). Have the LLM produce both textual response and optional control signals (e.g. “end-of-turn” marker).  
- [ ] **TTS Engine:** Choose appropriate ElevenLabs voice(s), set speaking rate (~1.0×), and apply punctuation for pauses. Use ElevenLabs API or local caching for quick playback.  
- [ ] **Interruption Logic:** Implement logic (or use Twilio flags) to detect “speech started” events during agent output. On interrupt, stop current audio, freeze agent state, process new input, then resume.  
- [ ] **DTMF/Voice Fallback:** Include TwiML `<Gather>` steps in fallbacks. Test numeric flows separately.  
- [ ] **Transfer Handling:** Implement call transfer logic (e.g. TwiML `<Dial>` or SIP REFER calls) when agent decides to hand off. Log transfer status via statusCallback.  
- [ ] **Logging and Observability:** Log events for every turn: agent start/end, user speech start/end, decisions taken. Include confidence of ASR. This is crucial for QA as a “runbook”.  
- [ ] **Policies & Testing:** Code the interruption policy: e.g. `if user_speech_started_during_agent: if (transcript indicates command/correction) stop_agent(); else if(backchannel) acknowledge_and_continue();`. Write unit tests for each.  
- [ ] **Voice Parameters:** Test different ElevenLabs voices and rates. Add minor pauses (e.g. 300ms) after periods and commas in SSML or text.  

Below is a simplified **sequence diagram** of turn-taking with an interruption scenario:

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as AI Agent
    participant S as LLM/Server

    U->>A: *Incoming call / greeting*
    A->>U: "Hello, how can I help you today?"
    Note right of A: (TTS speaking)
    U-->>A: "I need to book a ... (interrupt)"
    A-->>A: *detect user speech* 
    A->>S: Process user request ("book appointment for Friday")
    S-->>A: Intent recognized
    A->>A: *Stop TTS output (barging stops playback)*
    A->>U: "Certainly. One moment please..."
    A->>S: *LLM produces booking confirmation prompt*
    S-->>A: "Your appointment is set for Friday at 3 PM. Should I confirm?"
    A->>U: *After a brief pause* "Your appointment is set for Friday at 3 PM. Does that work?"
    U->>A: "Yes."
    A->>U: "Great, you're all set. Anything else I can do?"
```

(See also the Mermaid flowchart below for a general state machine.)

```mermaid
flowchart TD
    Start --> Greeting
    Greeting --> ListeningForUser
    ListeningForUser -->|User speaks| ProcessUser
    ProcessUser -->|No interrupt| AgentRespond
    ProcessUser -->|Interrupted| PauseAgent
    PauseAgent --> ProcessUser
    AgentRespond -->|User asks confirm| ConfirmAction
    AgentRespond --> EndCall
    ConfirmAction -->|User confirms| EndCall
    ConfirmAction -->|User changes mind| ProcessUser
    EndCall --> HangUp
```

## 6. Example Transcripts

**Scenario 1: Appointment Booking with Interrupt**  
```
Caller (Urdu): “Assalamu alaikum. Book ker do kal subah ki appointment.”  
(“Hello, book me a tomorrow morning appointment.”)  
Agent: “Wa alaikum assalam. Certainly, I can do that. At what time tomorrow would you prefer?”  
Caller: “Subah 10 baje chale ga?”  
(“Will 10 AM in the morning work?”) – *interrupts mid-prompt*  
Agent: *Stops, then* “Of course. Scheduling your appointment for tomorrow at 10 AM. Would you like me to send a confirmation?”  
Caller: “Haan, please kar do.” (“Yes, please do.”)  
Agent: “Your appointment is confirmed for 10 AM tomorrow. Is there anything else I can help with?”  
```

**Scenario 2: Correction and Confirmation**  
```
Agent: “Your appointment has been set for *Friday* at 2 PM. Did I get that right?”  
Caller (Hinglish, interrupting): “Nahi, Friday nahi, Monday ka din hai.”  
(“No, not Friday; I meant Monday.”)  
Agent: *Pauses* “Oh, I apologize. Let me fix that.”  
Agent: “Okay, I have rescheduled your appointment for **Monday** at 2 PM. Please confirm that this is correct.”  
Caller: “Bilkul, barah-e-karam confirm kar do.” (“Yes, please confirm.”)  
Agent: “All set. Your Monday 2 PM appointment is booked. Thank you for calling.”  
```

In each dialogue, the agent politely yields when interrupted, confirms details, and uses a friendly tone. Notice that user utterances are shown in **English** with Hindi/Urdu meanings (caller’s actual speech may mix English/Urdu).

## 7. Testing Plan and Metrics

- **Test Scenarios:** Assemble a suite of test calls covering all interruption types: true corrections, backchannel acknowledgments, background noise, DTMF inputs, and silence timeout recovery. For each, check agent behavior: e.g. caller saying “No, actually…” should cause the agent to stop and replan; a hum (“uh-huh”) should not interrupt. Include edge cases (very short user utterance, overlapping speech). Use recorded audio if needed.

- **Latency Metrics:** Measure ASR and TTS latencies. Track end-to-end turn latency (time from user finish speaking to agent starting reply). Aim for <500 ms median latency. Identify tail latencies (95th percentile) and optimize model sizes or streaming to improve. As Hamming notes, “latency interacts with turn-taking”.

- **Interruption Metrics:** Compute the **Interruption Success Rate**: fraction of caller interruptions correctly handled. Also track **False Interruptions** (agent stopped erroneously) and **Missed Interruptions** (agent failed to stop). Hamming suggests logging these events with context.  

- **User Satisfaction (Post-Call):** If possible, survey users after calls (“Did the assistant resolve your issue?”) or use voice probes (“Did this answer your question?”) after transfer/hangup. Correlate with behavior (do interrupted calls have lower satisfaction?).

- **Key Performance Indicators:** Following industry advice, focus on:  
  - **False-Abandon Rate:** Rate at which the agent hung up or escalated while the caller was still present.  
  - **Reprompt Recovery:** Percentage of silent pauses where a re-prompt successfully re-engaged the user.  
  - **Time-to-Handoff:** For users needing a human, measure how long a stuck caller waited before transfer.  
  - **Call Completion Rate:** Overall % of calls where the caller’s goal was achieved without manual intervention.  
  - **User Effort:** Average number of turns per task, or number of repetitions (“Sorry?” instances).  

- **Iteration:** Use logs to identify patterns. For example, if many callers hang up right after the agent’s question, the silence timeout may be too short. Tune thresholds per prompt (as Dilr recommends) and re-run tests. Instrument and A/B test different pause lengths, confirmation styles, and barge-in sensitivity.

**Sources:** We based these recommendations on conversational analysis and industry practice.  Conversation research notes that overlapping talk is avoided and gaps should be brief. Twilio’s docs describe using Media Streams and call transfer for real-time voice agents.  Voice UX guidelines (Amazon Alexa, etc.) stress concise, natural prompts with acknowledgment markers.  Practical runbooks from voice AI experts emphasize logging all interruption decisions and classifying user input carefully. We have also integrated findings from recent papers on full-duplex dialogue (e.g. simultaneous speech handling) and from ElevenLabs/Twilio integration case studies. All prompt examples and templates above are derived from these principles.

