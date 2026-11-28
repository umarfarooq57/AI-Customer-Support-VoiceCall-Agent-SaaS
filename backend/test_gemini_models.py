from app.config import settings
from google import genai

c = genai.Client(api_key=settings.gemini_api_key)
for m in ['gemini-2.5-flash-lite', 'gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-flash-lite-latest']:
    try:
        r = c.models.generate_content(model=m, contents='say hello in one word')
        print(m, 'SUCCESS:', r.text.strip())
        break
    except Exception as e:
        print(m, 'FAILED:', type(e).__name__, str(e)[:150])
