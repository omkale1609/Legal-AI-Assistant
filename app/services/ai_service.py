
import json

from groq import AsyncGroq
from fastapi import HTTPException

from app.config import GROQ_API_KEY, GROQ_MODEL


client = AsyncGroq(
    api_key=GROQ_API_KEY
)


async def generate_ai_response(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2
):
    try:
        response = await client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            temperature=temperature
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError(
                "Empty response from AI service."
            )

        return content.strip()

    except HTTPException:
        raise

    except Exception as error:
        print("Groq API error:", error)

        raise HTTPException(
            status_code=502,
            detail=(
                "AI service is temporarily unavailable. "
                "Please try again."
            )
        )


def parse_json_response(response: str):
    if not response:
        raise ValueError("Empty AI response.")

    cleaned = response.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.replace("```json", "", 1)
        cleaned = cleaned.replace("```", "")

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end == -1:
        raise ValueError(
            "AI did not return valid JSON."
        )

    try:
        return json.loads(
            cleaned[start:end + 1]
        )

    except json.JSONDecodeError as error:
        raise ValueError(
            "AI returned invalid JSON."
        ) from error


async def generate_json_response(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2
):
    response = await generate_ai_response(
        system_prompt,
        user_prompt,
        temperature
    )

    try:
        return parse_json_response(response)

    except ValueError as error:
        raise HTTPException(
            status_code=502,
            detail="AI returned an invalid structured response."
        ) from error
