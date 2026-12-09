
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from groq import AsyncGroq, APIError

from app.config import APP_NAME
from app.rag import (
    process_document,
    retrieve_documents,
    list_uploaded_documents,
    delete_document
)


# Load environment variables
load_dotenv()


# FastAPI application
app = FastAPI(
    title=APP_NAME,
    description="AI-powered legal document analysis platform",
    version="1.0.0"
)


# Static files and templates
app.mount(
    "/static",
    StaticFiles(directory="app/static"),
    name="static"
)

templates = Jinja2Templates(directory="app/templates")


# Groq configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

client = AsyncGroq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


# Request model
class LegalQuestion(BaseModel):
    question: str


# ---------------------------------------
# HOME PAGE
# ---------------------------------------

@app.get("/")
async def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# ---------------------------------------
# HEALTH CHECK
# ---------------------------------------

@app.get("/health")
async def health():

    return {
        "status": "healthy",
        "application": APP_NAME
    }
    
@app.get("/documents")
async def get_documents():

    documents = list_uploaded_documents()

    return {
        "total_documents": len(documents),
        "documents": documents
    }


@app.delete("/documents/{filename}")
async def remove_document(filename: str):

    deleted = delete_document(filename)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    return {
        "message": "Document deleted successfully.",
        "filename": filename
    }


# ---------------------------------------
# DOCUMENT UPLOAD API
# ---------------------------------------

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):

    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in [".pdf", ".docx"]:

        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are allowed."
        )

    content = await file.read()

    if not content:

        raise HTTPException(
            status_code=400,
            detail="File is empty."
        )

    if len(content) > 10 * 1024 * 1024:

        raise HTTPException(
            status_code=400,
            detail="File size must be less than 10 MB."
        )

    try:

        result = process_document(filename, content)

        return {
            "message": "Document uploaded and processed successfully.",
            "filename": result["filename"],
            "total_pages": result["total_pages"],
            "total_chunks": result["total_chunks"]
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        print("Document processing error:", error)

        raise HTTPException(
            status_code=500,
            detail="Document processing failed."
        )

    finally:
        await file.close()


# ---------------------------------------
# ASK LEGAL QUESTION API
# ---------------------------------------

@app.post("/ask")
async def ask_question(data: LegalQuestion):

    if client is None:

        raise HTTPException(
            status_code=500,
            detail="Groq API key is not configured."
        )

    if not data.question.strip():

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:

        retrieved_docs = retrieve_documents(data.question)

        if not retrieved_docs:

            raise HTTPException(
                status_code=400,
                detail="Upload a legal document before asking questions."
            )

        context = "\n\n".join(
            f"Source: {doc['source']}, Page: {doc['page']}\n{doc['content']}"
            for doc in retrieved_docs
        )

        response = await client.chat.completions.create(

            model=GROQ_MODEL,

            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a legal information assistant. "
                        "Answer using the provided document context. "
                        "If the context does not contain the answer, "
                        "say that the document does not provide enough information. "
                        "Do not invent legal facts or citations. "
                        "This is general legal information, not legal advice."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Document context:\n{context}\n\n"
                        f"Question: {data.question}"
                    )
                }
            ],

            max_completion_tokens=1200
        )

        return {
            "answer": response.choices[0].message.content,
            "sources": [
                {
                    "filename": doc["source"],
                    "page": doc["page"]
                }
                for doc in retrieved_docs
            ]
        }

    except HTTPException:
        raise

    except APIError as error:

        print("Groq API error:", error)

        raise HTTPException(
            status_code=502,
            detail="Groq API request failed. Check your API key and model."
        )

    except Exception as error:

        print("Question answering error:", error)

        raise HTTPException(
            status_code=500,
            detail="Question answering failed."
        )
