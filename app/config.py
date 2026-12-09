
import os
from dotenv import load_dotenv

load_dotenv()

APP_NAME = os.getenv(
    "APP_NAME",
    "AI Legal Assistant"
)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./legal_assistant.db"
)
