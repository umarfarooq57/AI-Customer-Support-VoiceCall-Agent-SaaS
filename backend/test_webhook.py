import asyncio
import os
import time
import hmac
import hashlib
import json
import urllib.request
from uuid import uuid4
from app.database import AsyncSessionLocal
from app.models import Organization, Agent

# Dummy test data (fixed UUIDs so we don't recreate them every run)
TEST_ORG_ID = "11111111-1111-1111-1111-111111111111"
TEST_AGENT_ID = "22222222-2222-2222-2222-222222222222"
ELEVENLABS_AGENT_ID = "test_11labs_agent_xyz"

async def setup_test_data():
    """Create a test organization and agent in the DB so the webhook doesn't fail."""
    from sqlalchemy import select
    
    async with AsyncSessionLocal() as session:
        # Check if org exists
        org = await session.get(Organization, TEST_ORG_ID)
        if not org:
            org = Organization(id=TEST_ORG_ID, name="Test Company")
            session.add(org)
            
        # Check if agent exists by elevenlabs_agent_id
        stmt = select(Agent).where(Agent.elevenlabs_agent_id == ELEVENLABS_AGENT_ID)
        result = await session.execute(stmt)
        agent = result.scalar_one_or_none()
        
        if not agent:
            agent = Agent(
                id=TEST_AGENT_ID,
                organization_id=TEST_ORG_ID,
                name="Test Sales Agent",
                elevenlabs_agent_id=ELEVENLABS_AGENT_ID
            )
            session.add(agent)
            
        await session.commit()
        print("✅ Test Organization and Agent ready in DB.")

def generate_elevenlabs_signature(payload_str: str, secret: str) -> str:
    """Generate the eleven-signature header exactly like ElevenLabs does."""
    timestamp = str(int(time.time()))
    signed_payload = f"{timestamp}.{payload_str}"
    
    # Create HMAC SHA256 signature
    mac = hmac.new(
        secret.encode('utf-8'),
        signed_payload.encode('utf-8'),
        hashlib.sha256
    )
    signature = mac.hexdigest()
    return f"t={timestamp},v0={signature}"

async def test_webhook():
    # 1. Setup DB
    await setup_test_data()
    
    # 2. Get the secret from the app config
    from app.config import settings
    secret = settings.elevenlabs_webhook_secret
    if not secret:
        print("⚠️ Warning: ELEVENLABS_WEBHOOK_SECRET is empty in your .env file!")
        print("The backend will reject this request. Please add a secret to .env and restart Uvicorn.")
        secret = "dummy"
    
    # 3. Create a fake ElevenLabs post-call payload
    payload = {
        "conversation_id": "conv_999999",
        "agent_id": ELEVENLABS_AGENT_ID,
        "duration_seconds": 120,
        "recording_url": "https://api.elevenlabs.io/recording/123",
        "summary": "Customer wanted to book a property viewing. Collected details.",
        "data_collection_results": {
            "full_name": "Ali Khan",
            "phone": "+923001234567",
            "service_needed": "House Viewing"
        },
        "transcript": [
            {"role": "agent", "message": "Hello! How can I help you?", "time_in_call_secs": 1.0},
            {"role": "user", "message": "I want to view a house.", "time_in_call_secs": 4.5}
        ]
    }
    
    payload_str = json.dumps(payload)
    
    # 4. Generate valid signature
    signature_header = generate_elevenlabs_signature(payload_str, secret)
    
    # 5. Send HTTP POST request to your running backend
    url = "http://localhost:8000/api/v1/webhooks/elevenlabs/post-call"
    
    req = urllib.request.Request(url, data=payload_str.encode('utf-8'), method='POST')
    req.add_header('Content-Type', 'application/json')
    req.add_header('ElevenLabs-Signature', signature_header)
    
    print(f"\nSending simulated webhook to {url}...")
    try:
        response = urllib.request.urlopen(req)
        response_body = response.read().decode('utf-8')
        print(f"✅ Webhook Success! Status Code: {response.getcode()}")
        print(f"Response Body: {json.dumps(json.loads(response_body), indent=2)}")
    except urllib.error.HTTPError as e:
        print(f"❌ Webhook Failed! Status Code: {e.code}")
        print(f"Error Body: {e.read().decode('utf-8')}")
    except Exception as e:
        print(f"❌ Connection Error: {e}")
        print("Make sure your Uvicorn backend is running!")

if __name__ == "__main__":
    asyncio.run(test_webhook())
