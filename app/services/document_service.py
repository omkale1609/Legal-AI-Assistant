
import uuid
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import (
    UPLOAD_DIR,
    MAX_FILE_SIZE,
    ALLOWED_EXTENSIONS
)

from app.database.models import Document

from app.rag import (
    process_document,
    delete_document_by_id
)


def validate_document(filename, content):
    original_filename = Path(filename or "").name

    if not original_filename:
        raise HTTPException(
            status_code=400,
            detail="Please select a document."
        )

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are allowed."
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit."
        )

    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file."
        )

    if extension == ".docx" and not content.startswith(b"PK"):
        raise HTTPException(
            status_code=400,
            detail="Invalid DOCX file."
        )

    return original_filename, extension


def upload_document_file(
    filename: str,
    content: bytes,
    user_id: int,
    db: Session
):
    original_filename, extension = validate_document(
        filename,
        content
    )

    user_folder = UPLOAD_DIR / str(user_id)
    user_folder.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{extension}"
    file_path = user_folder / stored_filename

    processing_result = None
    file_created = False

    try:
        processing_result = process_document(
            stored_filename,
            content,
            user_id
        )

        if not processing_result:
            raise ValueError("Document processing failed.")

        if processing_result.get("status") == "duplicate":
            return {
                "success": True,
                "duplicate": True,
                "message": "This document is already uploaded.",
                "filename": processing_result.get("filename"),
                "original_filename": original_filename
            }

        file_path.write_bytes(content)
        file_created = True

        document = Document(
            document_id=processing_result["document_id"],
            user_id=user_id,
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
                "extraction_methods", []
            )
        }

    except Exception as error:
        db.rollback()

        if file_created and file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass

        if processing_result and processing_result.get("document_id"):
            try:
                delete_document_by_id(
                    processing_result["document_id"],
                    user_id
                )
            except Exception as cleanup_error:
                print("Vector cleanup error:", cleanup_error)

        if isinstance(error, HTTPException):
            raise

        print("Document upload error:", error)

        raise HTTPException(
            status_code=500,
            detail="Document upload or processing failed."
        )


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


def delete_document_file(
    document: Document,
    db: Session
):
    path = get_document_path(document)

    try:
        from app.rag import delete_document

        delete_document(
            document.filename,
            document.user_id
        )

        db.delete(document)
        db.commit()

        if path.exists():
            path.unlink()

        return {
            "success": True,
            "message": "Document deleted successfully."
        }

    except Exception as error:
        db.rollback()
        print("Document deletion error:", error)

        raise HTTPException(
            status_code=500,
            detail="Document deletion failed."
        )
