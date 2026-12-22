"""Send only a synthetic test question to each provider."""

from dotenv import load_dotenv

load_dotenv()
from backend.app.llm import answer
import httpx

for provider in ("groq", "gemini"):
    try:
        result = answer(
            "What is the return period?",
            [
                dict(
                    document="demo",
                    location="section 1",
                    id="a",
                    text="The return period is 14 days.",
                    cosine=0.9,
                )
            ],
            provider,
        )
        print(provider, result["answer"], result["usage"])
    except httpx.HTTPStatusError as e:
        print(provider, e.response.status_code, "provider rejected request")
    except Exception as e:
        print(provider, type(e).__name__)
