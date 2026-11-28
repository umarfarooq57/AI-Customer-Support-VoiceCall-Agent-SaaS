"""
Test Multi-turn Voice Assistant Conversation: Inquiry -> Availability -> Confirmation -> Booking -> DB Sync
"""
import asyncio
import httpx
from app.main import app

async def main():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver", timeout=60.0) as client:
        print("\n--- 1. Starting Chat Session ---")
        res = await client.post("/api/v1/chat/start", json={
            "agent_name": "Nova",
            "business_name": "Acme Medspa Clinic",
            "business_type": "medspa",
            "language": "en"
        })
        session_id = res.json()["session_id"]
        print(f"Session started: {session_id}")

        print("\n--- 2. Turn 1: Caller introduces self and service needed ---")
        res = await client.post("/api/v1/chat/message", json={
            "session_id": session_id,
            "message": "Hi, I am Zainab Tariq, phone is +923005551234, email is zainab@example.com. I want to book a facial aesthetics treatment tomorrow."
        })
        print("Nova:", res.json().get("response"))

        print("\n--- 3. Turn 2: Caller selects specific time slot ---")
        res = await client.post("/api/v1/chat/message", json={
            "session_id": session_id,
            "message": "Please book it for 10:00 AM under Zainab Tariq."
        })
        data2 = res.json()
        print("Status code:", res.status_code)
        print("Nova:", data2.get("response"))
        if res.status_code != 200:
            print("Error details:", data2)
        print("Tools executed:", [tc["name"] for tc in data2.get("tool_calls", [])])

        print("\n--- 4. Ending Call Session ---")
        res = await client.post("/api/v1/chat/end", json={
            "session_id": session_id
        })
        end_data = res.json()
        print("End Call Outcome:")
        print("  -> Summary:", end_data.get("summary"))
        print("  -> Call ID:", end_data.get("call_id"))
        print("  -> Lead Created:", end_data.get("lead_created"))
        print("  -> Appointment Booked:", end_data.get("appointment_booked"))

        print("\n--- 5. Verifying DB Dashboards ---")
        stats = (await client.get("/api/v1/dashboard/stats")).json()
        print("Stats:", stats)

        appts = (await client.get("/api/v1/dashboard/appointments")).json().get("items", [])
        print(f"Total Appointments in DB: {len(appts)}")
        if appts:
            print("Latest Appointment Title:", appts[0]["title"])
            print("Customer:", appts[0]["customer"])
            print("Google Meet Link:", appts[0]["google_meet_url"])

        leads = (await client.get("/api/v1/dashboard/leads")).json().get("items", [])
        print(f"Total Leads in DB: {len(leads)}")
        if leads:
            print("Latest Lead:", leads[0]["full_name"], "| Score:", leads[0]["qualification_score"])

if __name__ == "__main__":
    asyncio.run(main())
