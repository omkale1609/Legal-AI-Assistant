
import os
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables from the project root .env file
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE)


# ==========================================
# APPLICATION SETTINGS
# ==========================================

APP_NAME = os.getenv(
    "APP_NAME",
    "AI Legal Assistant"
)

APP_ENV = os.getenv(
    "APP_ENV",
    "development"
)

DEBUG = os.getenv(
    "DEBUG",
    "true"
).lower() == "true"


# ==========================================
# GROQ AI SETTINGS
# ==========================================

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
)

if not GROQ_API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is missing. "
        "Please add it to your .env file."
    )


# ==========================================
# MYSQL DATABASE SETTINGS
# ==========================================

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is missing. "
        "Please configure your MySQL connection in .env."
    )


# ==========================================
# SESSION AND SECURITY SETTINGS
# ==========================================

SESSION_SECRET = os.getenv("SESSION_SECRET")

if not SESSION_SECRET:
    raise RuntimeError(
        "SESSION_SECRET is missing. "
        "Add a strong random secret to your .env file."
    )

SESSION_COOKIE_NAME = "legal_ai_session"

SESSION_MAX_AGE = int(
    os.getenv("SESSION_MAX_AGE", "86400")
)


# ==========================================
# DOCUMENT UPLOAD SETTINGS
# ==========================================

UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True
)

MAX_FILE_SIZE = int(
    os.getenv("MAX_FILE_SIZE", str(10 * 1024 * 1024))
)

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx"
}


# ==========================================
# CHROMADB SETTINGS
# ==========================================

CHROMA_DIR = BASE_DIR / "data" / "chroma_db"

CHROMA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

CHROMA_COLLECTION_NAME = "legal_documents"


# ==========================================
# SENTENCE TRANSFORMER SETTINGS
# ==========================================

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2"
)


# ==========================================
# TESSERACT OCR SETTINGS
# ==========================================

TESSERACT_CMD = os.getenv(
    "TESSERACT_CMD",
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

OCR_LANG = os.getenv(
    "OCR_LANG",
    "eng"
)

OCR_DPI = int(
    os.getenv("OCR_DPI", "250")
)

OCR_MIN_TEXT_CHARS = int(
    os.getenv("OCR_MIN_TEXT_CHARS", "30")
)


# ==========================================
# DOCUMENT PROCESSING SETTINGS
# ==========================================

CHUNK_SIZE = int(
    os.getenv("CHUNK_SIZE", "1000")
)

CHUNK_OVERLAP = int(
    os.getenv("CHUNK_OVERLAP", "150")
)


# ==========================================
# REPORT SETTINGS
# ==========================================

REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ==========================================
# VALIDATION
# ==========================================

if MAX_FILE_SIZE <= 0:
    raise RuntimeError(
        "MAX_FILE_SIZE must be greater than zero."
    )

if OCR_DPI <= 0:
    raise RuntimeError(
        "OCR_DPI must be greater than zero."
    )

if CHUNK_SIZE <= 0:
    raise RuntimeError(
        "CHUNK_SIZE must be greater than zero."
    )

if CHUNK_OVERLAP < 0 or CHUNK_OVERLAP >= CHUNK_SIZE:
    raise RuntimeError(
        "CHUNK_OVERLAP must be non-negative "
        "and smaller than CHUNK_SIZE."
    )
