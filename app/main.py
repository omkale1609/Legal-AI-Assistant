
import json
import uuid
from pathlib import Path
from typing import Optional
from xml.sax.saxutils import escape

from fastapi import (
    FastAPI,
    Request,
    Depends,
    UploadFile,
    File,
    HTTPException
)

from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    FileResponse
)

from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from pydantic import BaseModel, Field, EmailStr

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from groq import AsyncGroq

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer
)
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch

from docx import Document as WordDocument

from app.config import (
    APP_NAME,
    GROQ_API_KEY,
    GROQ_MODEL,
    SESSION_SECRET,
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE,
    UPLOAD_DIR,
    REPORT_DIR,
    MAX_FILE_SIZE,
    ALLOWED_EXTENSIONS
)

from app.database.connection import (
    get_db,
    create_tables,
    check_database_connection
)

from app.database.models import (
    User,
    Document,
    ChatSession,
    ChatMessage,
    AnalysisResult,
    DocumentInsight,
    Report
)

from app.security import (
    hash_password,
    verify_password
)

from app.rag import (
    process_document,
    retrieve_documents,
    retrieve_all_document_chunks,
    delete_document,
    delete_document_by_id,
    check_tesseract
)


# =====================================================
# 1. APPLICATION INITIALIZATION
# =====================================================

# main.py is assumed to be in the project root folder.


# =====================================================
# 1. APPLICATION INITIALIZATION
# =====================================================

# main.py is inside the app folder.
BASE_DIR = Path(__file__).resolve().parent

TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

# Create required folders.
TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# Verify frontend files.
if not (TEMPLATE_DIR / "index.html").exists():
    raise FileNotFoundError(
        f"index.html not found in: {TEMPLATE_DIR}"
    )

if not (TEMPLATE_DIR / "login.html").exists():
    raise FileNotFoundError(
        f"login.html not found in: {TEMPLATE_DIR}"
    )

if not (TEMPLATE_DIR / "register.html").exists():
    raise FileNotFoundError(
        f"register.html not found in: {TEMPLATE_DIR}"
    )

if not (STATIC_DIR / "css").exists():
    print(f"Warning: CSS folder not found: {STATIC_DIR / 'css'}")

if not (STATIC_DIR / "js").exists():
    print(f"Warning: JS folder not found: {STATIC_DIR / 'js'}")


# Initialize FastAPI only once.
app = FastAPI(
    title=APP_NAME,
    description="AI-powered Legal Document Analysis and Management System",
    version="2.2.0"
)

# Session configuration.
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie=SESSION_COOKIE_NAME,
    max_age=SESSION_MAX_AGE,
    same_site="lax",
    https_only=False
)

# Static files.
app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static"
)

# HTML templates.
templates = Jinja2Templates(
    directory=str(TEMPLATE_DIR)
)

# Groq AI client.
client = AsyncGroq(
    api_key=GROQ_API_KEY
)

# =====================================================
# 2. DATABASE STARTUP
# =====================================================

@app.on_event("startup")
def startup_event():

    print("\nStarting Legal AI Assistant...")

    try:
        create_tables()
        print("Database initialized successfully.")

    except Exception as error:
        print(f"Database initialization error: {error}")
        raise

    try:
        check_tesseract()
        print("Tesseract OCR is available.")

    except Exception as error:
        print(f"OCR configuration warning: {error}")

    print("Legal AI Assistant is ready!\n")


# =====================================================
# 3. REQUEST MODELS
# =====================================================

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LegalQuestion(BaseModel):
    question: str = Field(min_length=2, max_length=5000)
    filename: Optional[str] = None


class ComparisonRequest(BaseModel):
    first_filename: str
    second_filename: str


class ReportRequest(BaseModel):
    filename: str
    report_type: str
    report_format: str = "pdf"


# =====================================================
# 4. AUTHENTICATION HELPERS
# =====================================================

def get_current_user(
    request: Request,
    db: Session
):

    user_id = request.session.get("user_id")

    if not user_id:
        return None

    try:

        user = db.query(User).filter(
            User.id == int(user_id),
            User.is_active.is_(True)
        ).first()

        if not user:
            request.session.clear()

        return user

    except (ValueError, TypeError):

        request.session.clear()
        return None


def require_user(
    request: Request,
    db: Session
):

    user = get_current_user(request, db)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Please log in to continue."
        )

    return user


def get_owned_document(
    db: Session,
    user_id: int,
    filename: str
):

    document = db.query(Document).filter(
        Document.user_id == user_id,
        Document.filename == filename
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    return document


def get_document_path(document: Document):

    path = Path(document.file_path).resolve()

    user_folder = (
        UPLOAD_DIR / str(document.user_id)
    ).resolve()

    if user_folder not in path.parents:
        raise HTTPException(
            status_code=403,
            detail="Invalid document path."
        )

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document file is missing."
        )

    return path


# =====================================================
# 5. GROQ AI HELPERS
# =====================================================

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
            raise ValueError("Empty response from AI service.")

        return content.strip()

    except HTTPException:
        raise

    except Exception as error:

        print(f"Groq API error: {error}")

        raise HTTPException(
            status_code=502,
            detail="AI service is temporarily unavailable. Please try again."
        )


def parse_json_response(response: str):

    cleaned = response.strip()

    if cleaned.startswith("```"):

        cleaned = cleaned.replace("```json", "", 1)
        cleaned = cleaned.replace("```", "")

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("AI did not return valid JSON.")

    return json.loads(cleaned[start:end + 1])


# =====================================================
# 6. DOCUMENT INSIGHTS BATCHING HELPERS
# =====================================================

INSIGHTS_BATCH_SIZE = 12000
INSIGHTS_CONSOLIDATION_GROUP_SIZE = 5


def build_insights_batches(chunks):

    batches = []
    current_batch = ""

    for chunk in chunks:

        page = chunk.get("page", "Unknown")
        text = chunk.get("text", "")

        if not text:
            continue

        page_text = f"\n[Page {page}]\n{text}\n"

        while page_text:

            available = (
                INSIGHTS_BATCH_SIZE - len(current_batch)
            )

            if available <= 0:

                if current_batch.strip():
                    batches.append(current_batch)

                current_batch = ""
                available = INSIGHTS_BATCH_SIZE

            current_batch += page_text[:available]
            page_text = page_text[available:]

            if len(current_batch) >= INSIGHTS_BATCH_SIZE:

                batches.append(current_batch)
                current_batch = ""

    if current_batch.strip():
        batches.append(current_batch)

    return batches


INSIGHTS_EXTRACTION_PROMPT = """
You are an expert legal document information extraction assistant.

Extract information only from the supplied document text.

Return valid JSON with exactly these keys:

{
  "parties": [],
  "agreement_details": {},
  "financial_information": [],
  "deadlines": [],
  "responsibilities": [],
  "termination_conditions": [],
  "missing_or_unclear_information": [],
  "processing_metadata": {}
}

PARTIES:
Extract party names, roles, addresses and available details.

AGREEMENT_DETAILS:
Extract agreement title, agreement date, effective date,
expiry date, agreement type, jurisdiction and governing law.

FINANCIAL_INFORMATION:
Extract payment amounts, deposits, fees, penalties,
payment schedules, taxes and financial obligations.

DEADLINES:
Extract dates, renewal dates, notice periods,
submission dates and other deadlines.

RESPONSIBILITIES:
Identify the responsibilities of every party.

TERMINATION_CONDITIONS:
Extract termination rights, conditions, notice requirements
and consequences.

MISSING_OR_UNCLEAR_INFORMATION:
Identify important missing information, ambiguous terms
and unclear obligations.

PROCESSING_METADATA:
Provide a short description of the extraction.

IMPORTANT:
- Include page numbers wherever possible.
- Use empty arrays or objects when information is absent.
- Never invent names, dates or amounts.
- Return JSON only.
"""


INSIGHTS_CONSOLIDATION_PROMPT = """
You are consolidating legal information extracted from
different batches of the SAME legal document.

You will receive up to five JSON extraction results.

Combine their information into one accurate JSON object.

Use exactly these keys:

{
  "parties": [],
  "agreement_details": {},
  "financial_information": [],
  "deadlines": [],
  "responsibilities": [],
  "termination_conditions": [],
  "missing_or_unclear_information": [],
  "processing_metadata": {}
}

RULES:
1. Preserve all important extracted information.
2. Merge duplicate entries.
3. Do not remove important differences between clauses.
4. Preserve page numbers.
5. If dates or amounts conflict, report the conflict.
6. Do not invent missing information.
7. Use empty arrays or objects where appropriate.
8. Return valid JSON only.
"""


async def extract_insights_from_batch(
    batch_text: str,
    batch_number: int,
    total_batches: int
):

    prompt = f"""
Extract legal information from batch {batch_number}
of {total_batches}.

DOCUMENT TEXT:

{batch_text}
"""

    response = await generate_ai_response(
        INSIGHTS_EXTRACTION_PROMPT,
        prompt
    )

    return parse_json_response(response)


async def consolidate_insights_group(
    group,
    group_number: int
):

    prompt = f"""
Consolidation group: {group_number}

EXTRACTION RESULTS:

{json.dumps(group, ensure_ascii=False)}
"""

    response = await generate_ai_response(
        INSIGHTS_CONSOLIDATION_PROMPT,
        prompt
    )

    return parse_json_response(response)


async def consolidate_all_insights(batch_results):

    current_results = batch_results

    while len(current_results) > 1:

        next_results = []

        groups = [
            current_results[index:index + INSIGHTS_CONSOLIDATION_GROUP_SIZE]
            for index in range(
                0,
                len(current_results),
                INSIGHTS_CONSOLIDATION_GROUP_SIZE
            )
        ]

        for group_number, group in enumerate(groups, start=1):

            if len(group) == 1:
                next_results.append(group[0])
                continue

            consolidated = await consolidate_insights_group(
                group,
                group_number
            )

            next_results.append(consolidated)

        current_results = next_results

    return current_results[0]


# =====================================================
# 7. AUTHENTICATION ROUTES
# =====================================================

@app.get("/", response_class=HTMLResponse)
async def home(
    request: Request,
    db: Session = Depends(get_db)
):

    user = get_current_user(request, db)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "app_name": APP_NAME,
            "user": user
        }
    )


@app.get("/reports-page", response_class=HTMLResponse)
async def reports_page(
    request: Request,
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)

    if not user:
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="reports.html",
        context={
            "request": request,
            "app_name": APP_NAME,
            "user": user
        }
    )


@app.get("/register", response_class=HTMLResponse)
async def register_page(
    request: Request,
    db: Session = Depends(get_db)
):

    user = get_current_user(request, db)

    if user:
        return RedirectResponse(
            url="/",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={
            "request": request,
            "app_name": APP_NAME
        }
    )


@app.post("/register")
async def register_user(
    data: RegisterRequest,
    db: Session = Depends(get_db)
):

    full_name = data.full_name.strip()
    email = str(data.email).strip().lower()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid full name."
        )

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(data.password)
    )

    try:

        db.add(user)
        db.commit()

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    except Exception as error:

        db.rollback()
        print(f"Registration error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to create your account."
        )

    return {
        "success": True,
        "message": "Registration successful. Please log in.",
        "redirect": "/login"
    }


@app.get("/login", response_class=HTMLResponse)
async def login_page(
    request: Request,
    db: Session = Depends(get_db)
):

    user = get_current_user(request, db)

    if user:
        return RedirectResponse(
            url="/",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "request": request,
            "app_name": APP_NAME
        }
    )


@app.post("/login")
async def login_user(
    data: LoginRequest,
    request: Request,
    db: Session = Depends(get_db)
):

    email = str(data.email).strip().lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    if not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    request.session.clear()
    request.session["user_id"] = user.id

    return {
        "success": True,
        "message": "Login successful.",
        "redirect": "/"
    }


@app.post("/logout")
async def logout_user(request: Request):

    request.session.clear()

    return {
        "success": True,
        "message": "Logged out successfully.",
        "redirect": "/login"
    }


@app.get("/api/me")
async def current_user_details(
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email
    }


# =====================================================
# 8. INSIGHTS PAGE
# =====================================================

@app.get("/insights", response_class=HTMLResponse)
async def insights_page(
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    return templates.TemplateResponse(
        request=request,
        name="insights.html",
        context={
            "request": request,
            "app_name": APP_NAME,
            "user": user
        }
    )


# =====================================================
# 9. DOCUMENT UPLOAD
# =====================================================

@app.post("/upload")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    original_filename = Path(
        file.filename or ""
    ).name

    if not original_filename:
        raise HTTPException(
            status_code=400,
            detail="Please select a document."
        )

    extension = Path(
        original_filename
    ).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are allowed."
        )

    file_content = await file.read(MAX_FILE_SIZE + 1)
    await file.close()

    if not file_content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit."
        )

    user_folder = UPLOAD_DIR / str(user.id)
    user_folder.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{extension}"
    file_path = user_folder / stored_filename

    processing_result = None
    file_created = False

    try:

        processing_result = process_document(
            stored_filename,
            file_content,
            user.id
        )

        if not processing_result:
            raise ValueError(
                "Document processing returned no result."
            )

        if processing_result.get("status") == "duplicate":
            return {
                "success": True,
                "duplicate": True,
                "message": "This document is already uploaded.",
                "filename": processing_result.get("filename"),
                "original_filename": original_filename
            }

        file_path.write_bytes(file_content)
        file_created = True

        document = Document(
            document_id=processing_result["document_id"],
            user_id=user.id,
            filename=stored_filename,
            original_filename=original_filename,
            file_path=str(file_path),
            file_hash=processing_result["file_hash"],
            file_type=extension.replace(".", ""),
            total_pages=processing_result["total_pages"],
            total_chunks=processing_result["total_chunks"],
            status="processed"
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        return {
            "success": True,
            "duplicate": False,
            "message": "Document uploaded and processed successfully.",
            "filename": document.filename,
            "original_filename": document.original_filename,
            "total_pages": document.total_pages,
            "total_chunks": document.total_chunks,
            "extraction_methods": processing_result.get(
                "extraction_methods",
                []
            )
        }

    except HTTPException:

        db.rollback()
        raise

    except Exception as error:

        db.rollback()

        if file_created and file_path.exists():

            try:
                file_path.unlink()
            except OSError as cleanup_error:
                print(f"File cleanup warning: {cleanup_error}")

        if processing_result:

            try:
                delete_document_by_id(
                    processing_result.get("document_id", ""),
                    user.id
                )

            except Exception as cleanup_error:
                print(f"Vector cleanup warning: {cleanup_error}")

        print(f"Document upload error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Document upload or processing failed."
        )


# =====================================================
# 10. DOCUMENT LIBRARY
# =====================================================

@app.get("/documents")
async def list_documents(
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    documents = db.query(Document).filter(
        Document.user_id == user.id
    ).order_by(
        Document.uploaded_at.desc()
    ).all()

    # A document is counted as analyzed after a saved risk/clause
    # analysis or a completed Document Insights extraction.
    analysis_document_ids = {
        row[0]
        for row in db.query(AnalysisResult.document_id).join(
            Document,
            AnalysisResult.document_id == Document.id
        ).filter(
            Document.user_id == user.id,
            AnalysisResult.analysis_type.in_(
                ["risk_analysis", "clause_analysis"]
            )
        ).distinct().all()
    }

    insights_document_ids = {
        row[0]
        for row in db.query(DocumentInsight.document_id).join(
            Document,
            DocumentInsight.document_id == Document.id
        ).filter(
            Document.user_id == user.id,
            DocumentInsight.extraction_status == "completed"
        ).distinct().all()
    }

    analyzed_document_ids = analysis_document_ids | insights_document_ids

    return {
        "success": True,
        "total": len(documents),
        "total_documents": len(documents),
        "documents": [
            {
                "id": doc.id,
                "document_id": doc.document_id,
                "filename": doc.filename,
                "original_filename": doc.original_filename,
                "file_type": doc.file_type,
                "total_pages": doc.total_pages,
                "total_chunks": doc.total_chunks,
                "status": doc.status,
                "analyzed": doc.id in analyzed_document_ids,
                "uploaded_at": (
                    doc.uploaded_at.isoformat()
                    if doc.uploaded_at
                    else None
                )
            }
            for doc in documents
        ]
    }


@app.get("/documents/search")
async def search_documents(
    request: Request,
    q: str = "",
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    query = db.query(Document).filter(
        Document.user_id == user.id
    )

    if q.strip():

        search_term = f"%{q.strip()}%"

        query = query.filter(
            Document.original_filename.ilike(search_term)
        )

    documents = query.order_by(
        Document.uploaded_at.desc()
    ).all()

    return {
        "success": True,
        "documents": [
            {
                "filename": doc.filename,
                "original_filename": doc.original_filename,
                "total_pages": doc.total_pages,
                "status": doc.status
            }
            for doc in documents
        ]
    }


# =====================================================
# 11. VIEW AND DOWNLOAD DOCUMENTS
# =====================================================

@app.get("/view/{filename}")
async def view_document(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    path = get_document_path(document)

    media_type = (
        "application/pdf"
        if document.file_type == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    return FileResponse(
        path=str(path),
        media_type=media_type,
        filename=document.original_filename,
        content_disposition_type="inline"
    )


@app.get("/download/{filename}")
async def download_document(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    path = get_document_path(document)

    return FileResponse(
        path=str(path),
        filename=document.original_filename
    )


# =====================================================
# 12. DOCUMENT SUMMARY
# =====================================================

@app.post("/documents/{filename}/summary")
async def summarize_document(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    get_owned_document(
        db,
        user.id,
        filename
    )

    chunks = retrieve_all_document_chunks(
        filename,
        user.id
    )

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="No indexed document content found."
        )

    document_text = "\n\n".join(
        chunk.get("text", "")
        for chunk in chunks
    )

    document_text = document_text[:50000]

    if not document_text.strip():
        raise HTTPException(
            status_code=404,
            detail="Document text is empty."
        )

    system_prompt = """
You are an experienced legal document analysis assistant.

Create a structured summary with these sections:

1. Document Overview
2. Parties Involved
3. Purpose of Agreement
4. Important Terms and Conditions
5. Financial Information
6. Important Dates and Deadlines
7. Responsibilities of Each Party
8. Termination Conditions
9. Important Observations

Do not invent facts.
If information is missing, say Not Mentioned.
This is informational assistance, not a substitute for legal advice.
"""

    summary = await generate_ai_response(
        system_prompt,
        f"Summarize this legal document:\n\n{document_text}"
    )

    return {
        "success": True,
        "filename": filename,
        "summary": summary
    }


# =====================================================
# 13. DOCUMENT INSIGHTS EXTRACTION
# =====================================================

@app.post("/documents/{filename}/insights")
async def extract_document_insights(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    chunks = retrieve_all_document_chunks(
        filename,
        user.id
    )

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="No document text available for extraction."
        )

    batches = build_insights_batches(chunks)

    if not batches:
        raise HTTPException(
            status_code=404,
            detail="No readable document content was found."
        )

    batch_results = []

    for batch_number, batch_text in enumerate(batches, start=1):

        try:

            result = await extract_insights_from_batch(
                batch_text,
                batch_number,
                len(batches)
            )

            if not isinstance(result, dict):
                raise ValueError("Invalid extraction result.")

            batch_results.append(result)

        except Exception as error:

            print(
                f"Insights batch {batch_number} failed: {error}"
            )

            raise HTTPException(
                status_code=502,
                detail=(
                    f"AI extraction failed while processing "
                    f"batch {batch_number} of {len(batches)}."
                )
            )

    try:

        final_insights = await consolidate_all_insights(
            batch_results
        )

        if not isinstance(final_insights, dict):
            raise ValueError("Invalid consolidated insights.")

    except Exception as error:

        print(f"Insights consolidation error: {error}")

        raise HTTPException(
            status_code=502,
            detail="Unable to consolidate document insights."
        )

    required_fields = {
        "parties": [],
        "agreement_details": {},
        "financial_information": [],
        "deadlines": [],
        "responsibilities": [],
        "termination_conditions": [],
        "missing_or_unclear_information": [],
        "processing_metadata": {}
    }

    for key, default_value in required_fields.items():

        if key not in final_insights:
            final_insights[key] = default_value

    final_insights["processing_metadata"] = {
        "total_pages": document.total_pages,
        "total_chunks": len(chunks),
        "total_batches": len(batches),
        "batch_size_characters": INSIGHTS_BATCH_SIZE,
        "consolidation_group_size": (
            INSIGHTS_CONSOLIDATION_GROUP_SIZE
        ),
        "extraction_status": "completed"
    }

    try:

        existing = db.query(DocumentInsight).filter(
            DocumentInsight.document_id == document.id
        ).first()

        if existing:

            existing.insights = final_insights
            existing.total_pages = document.total_pages
            existing.total_chunks_processed = len(chunks)
            existing.total_batches = len(batches)
            existing.extraction_status = "completed"

        else:

            insight = DocumentInsight(
                document_id=document.id,
                insights=final_insights,
                total_pages=document.total_pages,
                total_chunks_processed=len(chunks),
                total_batches=len(batches),
                extraction_status="completed"
            )

            db.add(insight)

        db.commit()

    except Exception as error:

        db.rollback()

        print(f"Insights database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to save document insights."
        )

    return {
        "success": True,
        "message": "Document insights extracted successfully.",
        "filename": filename,
        "document_id": document.document_id,
        "insights": final_insights,
        "total_pages": document.total_pages,
        "pages_processed": document.total_pages,
        "total_chunks_processed": len(chunks),
        "chunks_processed": len(chunks),
        "total_batches": len(batches),
        "extraction_status": "completed"
    }


@app.get("/documents/{filename}/insights")
async def get_document_insights(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    insight = db.query(DocumentInsight).filter(
        DocumentInsight.document_id == document.id
    ).first()

    if not insight:

        return {
            "success": True,
            "exists": False,
            "filename": filename,
            "document_id": document.document_id,
            "insights": None,
            "total_pages": document.total_pages,
            "total_chunks_processed": 0,
            "total_batches": 0,
            "extraction_status": "not_started"
        }

    return {
        "success": True,
        "exists": True,
        "filename": filename,
        "document_id": document.document_id,
        "insights": insight.insights,
        "total_pages": insight.total_pages,
        "pages_processed": insight.total_pages,
        "total_chunks_processed": insight.total_chunks_processed,
        "chunks_processed": insight.total_chunks_processed,
        "total_batches": insight.total_batches,
        "extraction_status": insight.extraction_status,
        "created_at": (
            insight.created_at.isoformat()
            if insight.created_at
            else None
        )
    }


@app.delete("/documents/{filename}/insights")
async def delete_document_insights(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    insight = db.query(DocumentInsight).filter(
        DocumentInsight.document_id == document.id
    ).first()

    if insight:

        try:
            db.delete(insight)
            db.commit()

        except Exception as error:

            db.rollback()
            print(f"Insights deletion error: {error}")

            raise HTTPException(
                status_code=500,
                detail="Unable to delete document insights."
            )

    return {
        "success": True,
        "message": "Document insights deleted successfully."
    }


# =====================================================
# 14. RISK ANALYSIS
# =====================================================

@app.post("/documents/{filename}/risk-analysis")
async def analyze_document_risk(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    chunks = retrieve_all_document_chunks(
        filename,
        user.id
    )

    document_text = "\n\n".join(
        chunk.get("text", "")
        for chunk in chunks
    )[:50000]

    if not document_text.strip():
        raise HTTPException(
            status_code=404,
            detail="Document content is unavailable."
        )

    system_prompt = """
You are a legal contract risk analysis assistant.

Return valid JSON with these keys:

{
  "overall_risk": "Low, Medium or High",
  "risk_score": 0,
  "summary": "",
  "risks": [
    {
      "title": "",
      "level": "Low, Medium or High",
      "explanation": "",
      "page": null,
      "recommendation": "",
      "suggested_wording": ""
    }
  ],
  "positive_points": [],
  "missing_protections": [],
  "general_recommendations": []
}

Do not invent legal provisions.
Explain why each risk matters.
Include page numbers when available.
Use cautious language.
This is informational assistance, not legal advice.
Return JSON only.
"""

    response = await generate_ai_response(
        system_prompt,
        f"Analyze the following document for risk:\n\n{document_text}"
    )

    try:
        result = parse_json_response(response)

    except Exception as error:

        print(f"Risk analysis JSON error: {error}")

        raise HTTPException(
            status_code=502,
            detail="Invalid AI risk analysis response."
        )

    analysis = AnalysisResult(
        document_id=document.id,
        analysis_type="risk_analysis",
        risk_level=result.get("overall_risk", "Unknown"),
        result=result,
        summary=result.get("summary", "")
    )

    try:

        db.add(analysis)
        db.commit()
        db.refresh(analysis)

    except Exception as error:

        db.rollback()
        print(f"Risk analysis database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to save risk analysis."
        )

    return {
        "success": True,
        "filename": filename,
        "analysis_id": analysis.id,
        "analysis": result
    }


# =====================================================
# 15. CLAUSE ANALYSIS
# =====================================================

@app.post("/documents/{filename}/clause-analysis")
async def analyze_document_clauses(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    chunks = retrieve_all_document_chunks(
        filename,
        user.id
    )

    document_text = "\n\n".join(
        f"[Page {chunk.get('page', 'Unknown')}]\n"
        f"{chunk.get('text', '')}"
        for chunk in chunks
    )[:50000]

    if not document_text.strip():
        raise HTTPException(
            status_code=404,
            detail="Document content is unavailable."
        )

    system_prompt = """
You are a legal clause analysis assistant.

Return valid JSON:

{
  "summary": "",
  "important_clauses": [
    {
      "name": "",
      "explanation": "",
      "page": null,
      "risk_level": "Low, Medium or High",
      "observation": ""
    }
  ],
  "missing_clauses": [
    {
      "name": "",
      "importance": "",
      "recommendation": ""
    }
  ],
  "unclear_clauses": [
    {
      "name": "",
      "problem": "",
      "suggestion": ""
    }
  ]
}

Look for payment, confidentiality, termination,
liability, indemnity, dispute resolution, governing law,
renewal, obligations and other relevant clauses.

Do not claim a clause is missing if an equivalent
provision exists under a different heading.

Return JSON only.
"""

    response = await generate_ai_response(
        system_prompt,
        f"Analyze the following agreement clauses:\n\n{document_text}"
    )

    try:
        result = parse_json_response(response)

    except Exception as error:

        print(f"Clause analysis JSON error: {error}")

        raise HTTPException(
            status_code=502,
            detail="Invalid AI clause analysis response."
        )

    analysis = AnalysisResult(
        document_id=document.id,
        analysis_type="clause_analysis",
        result=result,
        summary=result.get("summary", "")
    )

    try:

        db.add(analysis)
        db.commit()
        db.refresh(analysis)

    except Exception as error:

        db.rollback()
        print(f"Clause analysis database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to save clause analysis."
        )

    return {
        "success": True,
        "filename": filename,
        "analysis_id": analysis.id,
        "analysis": result
    }


# =====================================================
# 16. DOCUMENT COMPARISON
# =====================================================

@app.post("/compare")
@app.post("/documents/compare")
async def compare_documents(
    comparison: ComparisonRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    user = require_user(request, db)

    first_document = get_owned_document(db, user.id, comparison.first_filename)
    second_document = get_owned_document(db, user.id, comparison.second_filename)

    if first_document.id == second_document.id:
        raise HTTPException(status_code=400, detail="Select two different documents.")

    first_chunks = retrieve_all_document_chunks(first_document.filename, user.id)
    second_chunks = retrieve_all_document_chunks(second_document.filename, user.id)

    first_text = "\n\n".join(
        str(chunk.get("text") or chunk.get("content") or "")
        for chunk in first_chunks
    ).strip()
    second_text = "\n\n".join(
        str(chunk.get("text") or chunk.get("content") or "")
        for chunk in second_chunks
    ).strip()

    if not first_text or not second_text:
        raise HTTPException(
            status_code=404,
            detail="One or both documents have no readable indexed text. Re-upload the document and try again."
        )

    # Keep the combined prompt within a practical context budget.
    first_text = first_text[:14000]
    second_text = second_text[:14000]

    system_prompt = """You are an experienced legal document comparison assistant.
Compare the two supplied documents carefully. Use ONLY information present in the documents.
Do not invent clauses, dates, amounts, or differences. If a detail is absent, say 'Not stated'.
Return concise, valid Markdown (not JSON) using exactly these headings:
## Overview
## Key Differences
Use a Markdown table with columns: Topic | Document 1 | Document 2 | Legal/Practical Impact.
## Similarities
## Changed, Added or Removed Terms
## Financial and Date Differences
## Important Observations
If there are no items in a section, state that none were identified.
"""

    response = await generate_ai_response(
        system_prompt,
        f"""DOCUMENT 1 — {first_document.original_filename}:
{first_text}

DOCUMENT 2 — {second_document.original_filename}:
{second_text}

Compare the documents and follow the required Markdown structure.""",
        temperature=0.1
    )

    if not response or not response.strip():
        raise HTTPException(status_code=502, detail="The AI returned an empty comparison. Please try again.")

    result = response.strip()
    analysis = AnalysisResult(
        document_id=first_document.id,
        analysis_type="document_comparison",
        result={
            "first_document": first_document.original_filename,
            "second_document": second_document.original_filename,
            "comparison": result
        },
        summary=result[:1000]
    )

    try:
        db.add(analysis)
        db.commit()
        db.refresh(analysis)
    except Exception as error:
        db.rollback()
        print(f"Comparison database error: {error}")
        raise HTTPException(status_code=500, detail="Unable to save document comparison.")

    return {
        "success": True,
        "analysis_id": analysis.id,
        "first_document": first_document.original_filename,
        "second_document": second_document.original_filename,
        "comparison": result
    }


# =====================================================
# 17. LEGAL AI CHATBOT
# =====================================================

@app.post("/ask")
async def ask_legal_question(
    question_data: LegalQuestion,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    filename = question_data.filename

    if filename:

        get_owned_document(
            db,
            user.id,
            filename
        )

    retrieved = retrieve_documents(
        question=question_data.question,
        top_k=5,
        filename=filename,
        user_id=user.id
    )

    if not retrieved:

        return {
            "success": True,
            "answer": (
                "I could not find relevant information in "
                "your uploaded documents. Please upload a "
                "document or ask a question related to its contents."
            ),
            "sources": []
        }

    context_parts = []
    sources = []

    for index, item in enumerate(retrieved, start=1):

        metadata = item.get("metadata", {})

        source_name = metadata.get("source", "Unknown")
        page = metadata.get("page", "Unknown")

        context_parts.append(
            f"""
SOURCE {index}
Document: {source_name}
Page: {page}

Content:
{item.get('text', '')}
"""
        )

        sources.append({
            "filename": source_name,
            "page": page,
            "relevance": round(
                float(item.get("relevance", 0)),
                3
            ),
            "content": item.get("text", "")[:500]
        })

    context = "\n\n".join(context_parts)

    system_prompt = """
You are LegalAI, an intelligent legal document assistant.

Answer questions using the supplied document context.

Rules:

1. Use supplied context as the primary source.
2. Do not invent contract terms or facts.
3. Cite document page numbers.
4. Explain legal language clearly.
5. If the answer is unavailable, say so.
6. Mention important uncertainties.
7. Do not present yourself as a lawyer.
8. Provide informational assistance only.

Keep the answer structured and understandable.
"""

    answer = await generate_ai_response(
        system_prompt,
        f"""
DOCUMENT CONTEXT:

{context}

USER QUESTION:

{question_data.question}
"""
    )

    return {
        "success": True,
        "answer": answer,
        "sources": sources
    }


# =====================================================
# 18. ANALYSIS HISTORY
# =====================================================

@app.get("/documents/{filename}/analysis-history")
async def get_analysis_history(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    results = db.query(AnalysisResult).filter(
        AnalysisResult.document_id == document.id
    ).order_by(
        AnalysisResult.created_at.desc()
    ).all()

    return {
        "success": True,
        "history": [
            {
                "id": result.id,
                "analysis_type": result.analysis_type,
                "risk_level": result.risk_level,
                "summary": result.summary,
                "result": result.result,
                "created_at": (
                    result.created_at.isoformat()
                    if result.created_at
                    else None
                )
            }
            for result in results
        ]
    }


# =====================================================
# 19. REPORT GENERATION HELPERS
# =====================================================

def create_pdf_report(
    title: str,
    content: str,
    output_path: Path
):

    pdf_document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch
    )

    styles = getSampleStyleSheet()

    story = [
        Paragraph(
            escape(title),
            styles["Title"]
        ),
        Spacer(1, 20)
    ]

    for line in content.splitlines():

        if not line.strip():
            story.append(Spacer(1, 6))
            continue

        story.append(
            Paragraph(
                escape(line),
                styles["BodyText"]
            )
        )

        story.append(Spacer(1, 8))

    pdf_document.build(story)


def create_docx_report(
    title: str,
    content: str,
    output_path: Path
):

    document = WordDocument()

    document.add_heading(
        title,
        level=0
    )

    for line in content.splitlines():

        if line.strip():
            document.add_paragraph(line)

    document.save(str(output_path))


# =====================================================
# 20. GENERATE REPORT
# =====================================================

@app.post("/reports/generate")
async def generate_report(
    data: ReportRequest,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        data.filename
    )

    report_type = data.report_type.strip().lower()
    report_format = data.report_format.strip().lower()

    allowed_types = {
        "summary",
        "risk_analysis",
        "clause_analysis"
    }

    if report_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Invalid report type."
        )

    if report_format not in {"pdf", "docx"}:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX reports are supported."
        )

    content = ""
    report_data = {}

    if report_type == "summary":

        chunks = retrieve_all_document_chunks(
            data.filename,
            user.id
        )

        document_text = "\n\n".join(
            chunk.get("text", "")
            for chunk in chunks
        )[:50000]

        if not document_text.strip():
            raise HTTPException(
                status_code=404,
                detail="No document content found."
            )

        content = await generate_ai_response(
            "Create a structured legal document summary.",
            document_text
        )

        report_data = {
            "summary": content
        }

    else:

        previous_analysis = db.query(AnalysisResult).filter(
            AnalysisResult.document_id == document.id,
            AnalysisResult.analysis_type == report_type
        ).order_by(
            AnalysisResult.created_at.desc()
        ).first()

        if not previous_analysis:
            raise HTTPException(
                status_code=404,
                detail="Run this analysis before generating the report."
            )

        report_data = previous_analysis.result or {}

        content = json.dumps(
            report_data,
            indent=2,
            ensure_ascii=False,
            default=str
        )

    report_id = uuid.uuid4().hex
    output_filename = f"{report_id}.{report_format}"

    output_folder = REPORT_DIR / str(user.id)
    output_folder.mkdir(parents=True, exist_ok=True)

    full_path = output_folder / output_filename

    title = f"{report_type.replace('_', ' ').title()} Report"

    try:

        if report_format == "pdf":

            create_pdf_report(
                title,
                content,
                full_path
            )

        else:

            create_docx_report(
                title,
                content,
                full_path
            )

        report = Report(
            user_id=user.id,
            document_id=document.id,
            report_type=report_type,
            title=title,
            file_path=str(full_path),
            report_data=report_data
        )

        db.add(report)
        db.commit()
        db.refresh(report)

    except Exception as error:

        db.rollback()

        if full_path.exists():
            full_path.unlink()

        print(f"Report generation error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to generate the report."
        )

    return {
        "success": True,
        "message": "Report generated successfully.",
        "report_id": report.id,
        "filename": output_filename,
        "download_url": f"/reports/{report.id}/download"
    }


# =====================================================
# 21. REPORT HISTORY
# =====================================================

@app.get("/reports")
async def list_reports(
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    reports = db.query(Report).filter(
        Report.user_id == user.id
    ).order_by(
        Report.created_at.desc()
    ).all()

    return {
        "success": True,
        "reports": [
            {
                "id": report.id,
                "title": report.title,
                "report_type": report.report_type,
                "document_id": report.document_id,
                "created_at": (
                    report.created_at.isoformat()
                    if report.created_at
                    else None
                ),
                "download_url": (
                    f"/reports/{report.id}/download"
                )
            }
            for report in reports
        ]
    }


@app.get("/reports/{report_id}/download")
async def download_report(
    report_id: int,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    report = db.query(Report).filter(
        Report.id == report_id,
        Report.user_id == user.id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    if not report.file_path:
        raise HTTPException(
            status_code=404,
            detail="Report file is unavailable."
        )

    path = Path(report.file_path).resolve()

    report_folder = (
        REPORT_DIR / str(user.id)
    ).resolve()

    if report_folder not in path.parents:
        raise HTTPException(
            status_code=403,
            detail="Invalid report path."
        )

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Report file is missing."
        )

    return FileResponse(
        path=str(path),
        filename=path.name
    )


# =====================================================
# 22. DELETE DOCUMENT
# =====================================================

@app.delete("/documents/{filename}")
async def remove_document(
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):

    user = require_user(request, db)

    document = get_owned_document(
        db,
        user.id,
        filename
    )

    path = get_document_path(document)

    # Delete the vector data first.
    try:

        delete_document(
            filename,
            user.id
        )

    except Exception as error:

        print(f"Vector deletion error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to remove document search data."
        )

    try:

        linked_reports = db.query(Report).filter(
            Report.document_id == document.id,
            Report.user_id == user.id
        ).all()

        for report in linked_reports:

            if report.file_path:

                report_path = Path(
                    report.file_path
                ).resolve()

                report_folder = (
                    REPORT_DIR / str(user.id)
                ).resolve()

                if report_folder in report_path.parents:

                    if report_path.is_file():
                        report_path.unlink()

            db.delete(report)

        db.query(DocumentInsight).filter(
            DocumentInsight.document_id == document.id
        ).delete(synchronize_session=False)

        db.query(AnalysisResult).filter(
            AnalysisResult.document_id == document.id
        ).delete(synchronize_session=False)

        db.delete(document)
        db.commit()

    except Exception as error:

        db.rollback()

        print(f"Document database deletion error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to delete document records."
        )

    try:

        if path.exists():
            path.unlink()

    except OSError as error:
        print(f"Document file cleanup warning: {error}")

    return {
        "success": True,
        "message": "Document deleted successfully."
    }


# =====================================================
# 23. HEALTH CHECK
# =====================================================

@app.get("/health")
async def health_check():

    try:
        database_status = check_database_connection()
    except Exception as error:
        print(f"Database health check error: {error}")
        database_status = False

    try:

        import pytesseract

        ocr_version = str(
            pytesseract.get_tesseract_version()
        )

        ocr_status = "available"

    except Exception:

        ocr_version = None
        ocr_status = "unavailable"

    return {
        "status": (
            "healthy"
            if database_status
            else "degraded"
        ),
        "application": APP_NAME,
        "database": (
            "connected"
            if database_status
            else "disconnected"
        ),
        "ocr": ocr_status,
        "ocr_version": ocr_version,
        "ai_provider": "Groq"
    }


# =====================================================
# 24. ERROR HANDLING
# =====================================================

@app.exception_handler(404)
async def not_found_handler(
    request: Request,
    error
):

    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "message": "Page or resource not found."
        }
    )


print("Legal AI Assistant backend loaded successfully!")
