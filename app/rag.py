
import hashlib
import uuid
from io import BytesIO
from pathlib import Path

import chromadb
import pymupdf
import pytesseract

from PIL import Image

from chromadb.utils.embedding_functions import (
    SentenceTransformerEmbeddingFunction
)

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import (
    CHROMA_DIR,
    CHROMA_COLLECTION_NAME,
    EMBEDDING_MODEL,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    TESSERACT_CMD,
    OCR_LANG,
    OCR_DPI,
    OCR_MIN_TEXT_CHARS
)


# =====================================================
# 1. TESSERACT CONFIGURATION
# =====================================================

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def check_tesseract():
    """
    Check whether Tesseract OCR is installed and accessible.
    """

    try:
        version = pytesseract.get_tesseract_version()
        print(f"Tesseract OCR detected: {version}")
        return True

    except Exception as error:
        raise RuntimeError(
            "Tesseract OCR was not found. "
            "Check TESSERACT_CMD in your .env file. "
            f"Current path: {TESSERACT_CMD}. "
            f"Details: {error}"
        )


# =====================================================
# 2. CHROMADB CONFIGURATION
# =====================================================

print("Initializing ChromaDB...")

chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_DIR)
)

embedding_function = SentenceTransformerEmbeddingFunction(
    model_name=EMBEDDING_MODEL
)

collection = chroma_client.get_or_create_collection(
    name=CHROMA_COLLECTION_NAME,
    embedding_function=embedding_function,
    metadata={
        "hnsw:space": "cosine"
    }
)

print("ChromaDB initialized successfully!")


# =====================================================
# 3. TEXT SPLITTER
# =====================================================

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""]
)


# =====================================================
# 4. FILE HASH
# =====================================================

def calculate_file_hash(file_content: bytes) -> str:
    """
    Generate SHA-256 hash for duplicate detection.
    """

    return hashlib.sha256(file_content).hexdigest()


# =====================================================
# 5. DOCUMENT ID GENERATION
# =====================================================

def generate_document_id(
    user_id,
    file_hash: str
) -> str:
    """
    Generate a stable document ID for each user's file.
    """

    unique_value = f"{user_id}:{file_hash}"

    return str(
        uuid.uuid5(
            uuid.NAMESPACE_URL,
            unique_value
        )
    )


# =====================================================
# 6. CHROMA FILTER HELPER
# =====================================================

def build_document_filter(
    user_id,
    filename=None,
    document_id=None
):
    """
    Build filters to isolate each user's documents.
    """

    if user_id is None:
        raise ValueError(
            "user_id is required for document isolation."
        )

    conditions = [
        {
            "user_id": str(user_id)
        }
    ]

    if filename:
        conditions.append(
            {
                "source": filename
            }
        )

    if document_id:
        conditions.append(
            {
                "document_id": document_id
            }
        )

    if len(conditions) == 1:
        return conditions[0]

    return {
        "$and": conditions
    }


# =====================================================
# 7. DUPLICATE DOCUMENT CHECK
# =====================================================

def check_duplicate_document(
    file_hash: str,
    user_id
):
    """
    Check whether the same file is already indexed
    for the current user.
    """

    result = collection.get(
        where={
            "$and": [
                {
                    "user_id": str(user_id)
                },
                {
                    "file_hash": file_hash
                }
            ]
        },
        include=["metadatas"]
    )

    if not result["ids"]:
        return None

    metadata = result["metadatas"][0]

    return {
        "document_id": metadata.get("document_id"),
        "filename": metadata.get("source"),
        "file_hash": metadata.get("file_hash")
    }


# =====================================================
# 8. PDF TEXT EXTRACTION
# =====================================================

def extract_pdf_pages(file_content: bytes):
    """
    Extract text from normal PDFs.

    If a page contains very little text, Tesseract
    OCR is automatically used for that page.

    Returns:
        List of dictionaries containing page number,
        extracted text and extraction method.
    """

    extracted_pages = []

    try:
        pdf_document = pymupdf.open(
            stream=file_content,
            filetype="pdf"
        )

    except Exception as error:
        raise ValueError(
            f"Unable to open PDF document: {error}"
        )

    try:
        total_pages = len(pdf_document)

        for page_index in range(total_pages):

            page = pdf_document[page_index]

            page_number = page_index + 1

            # -----------------------------------------
            # NORMAL PDF TEXT EXTRACTION
            # -----------------------------------------

            text = page.get_text("text").strip()

            extraction_method = "text_extraction"

            # -----------------------------------------
            # OCR FALLBACK FOR SCANNED PAGES
            # -----------------------------------------

            if len(text) < OCR_MIN_TEXT_CHARS:

                print(
                    f"Page {page_number}: "
                    "Insufficient text. Starting Tesseract OCR..."
                )

                try:
                    # Render PDF page into an image.
                    scale = OCR_DPI / 72

                    matrix = pymupdf.Matrix(
                        scale,
                        scale
                    )

                    pixmap = page.get_pixmap(
                        matrix=matrix,
                        alpha=False
                    )

                    image = Image.frombytes(
                        "RGB",
                        [
                            pixmap.width,
                            pixmap.height
                        ],
                        pixmap.samples
                    )

                    # Run Tesseract OCR.
                    ocr_text = pytesseract.image_to_string(
                        image,
                        lang=OCR_LANG,
                        config="--psm 3"
                    ).strip()

                    if ocr_text:
                        text = ocr_text
                        extraction_method = "tesseract_ocr"

                        print(
                            f"Page {page_number}: "
                            "OCR completed successfully."
                        )

                    else:
                        extraction_method = "ocr_no_text"

                        print(
                            f"Page {page_number}: "
                            "No readable text detected."
                        )

                except Exception as error:

                    raise RuntimeError(
                        f"OCR failed on PDF page "
                        f"{page_number}: {error}"
                    )

            else:
                print(
                    f"Page {page_number}: "
                    "Normal PDF text extraction successful."
                )

            if text.strip():

                extracted_pages.append(
                    {
                        "page": page_number,
                        "text": text,
                        "method": extraction_method
                    }
                )

    finally:
        pdf_document.close()

    if not extracted_pages:
        raise ValueError(
            "No readable text was found in this PDF. "
            "Check the PDF quality and Tesseract language installation."
        )

    return extracted_pages


# =====================================================
# 9. WORD DOCUMENT EXTRACTION
# =====================================================

def extract_docx_pages(file_content: bytes):
    """
    Extract paragraphs and tables from DOCX documents.

    Word pagination is not reliably available through
    python-docx, so extracted content uses page 1 as
    a document-level reference.
    """

    from docx import Document as WordDocument

    try:
        word_document = WordDocument(
            BytesIO(file_content)
        )

    except Exception as error:
        raise ValueError(
            f"Unable to open Word document: {error}"
        )

    content_parts = []

    # Extract paragraphs.
    for paragraph in word_document.paragraphs:

        text = paragraph.text.strip()

        if text:
            content_parts.append(text)

    # Extract tables.
    for table in word_document.tables:

        for row in table.rows:

            row_values = []

            for cell in row.cells:

                cell_text = cell.text.strip()

                if cell_text:
                    row_values.append(cell_text)

            if row_values:
                content_parts.append(
                    " | ".join(row_values)
                )

    full_text = "\n\n".join(content_parts)

    if not full_text.strip():
        raise ValueError(
            "No readable text found in the Word document."
        )

    return [
        {
            "page": 1,
            "text": full_text,
            "method": "docx_extraction"
        }
    ]


# =====================================================
# 10. GENERAL DOCUMENT EXTRACTION
# =====================================================

def extract_document_text(
    filename: str,
    file_content: bytes
):
    """
    Extract text based on the file extension.
    """

    extension = Path(filename).suffix.lower()

    if extension == ".pdf":

        return extract_pdf_pages(file_content)

    elif extension == ".docx":

        return extract_docx_pages(file_content)

    else:

        raise ValueError(
            "Unsupported file format. "
            "Only PDF and DOCX files are supported."
        )


# =====================================================
# 11. DOCUMENT PROCESSING AND INDEXING
# =====================================================

def process_document(
    filename: str,
    file_content: bytes,
    user_id
):
    """
    Process a document, extract its text, split it
    into chunks, generate embeddings and store them
    in ChromaDB.

    Every chunk is linked to its owner.
    """

    if not file_content:
        raise ValueError(
            "Uploaded document is empty."
        )

    if user_id is None:
        raise ValueError(
            "A valid user_id is required."
        )

    extension = Path(filename).suffix.lower()

    if extension not in {".pdf", ".docx"}:
        raise ValueError(
            "Only PDF and DOCX documents are supported."
        )

    # -----------------------------------------
    # FILE HASH AND DUPLICATE CHECK
    # -----------------------------------------

    file_hash = calculate_file_hash(file_content)

    duplicate = check_duplicate_document(
        file_hash,
        user_id
    )

    if duplicate:

        return {
            "status": "duplicate",
            "message": "This document has already been uploaded.",
            "document_id": duplicate["document_id"],
            "filename": duplicate["filename"],
            "file_hash": file_hash,
            "total_pages": 0,
            "total_chunks": 0
        }

    document_id = generate_document_id(
        user_id,
        file_hash
    )

    # -----------------------------------------
    # EXTRACT DOCUMENT TEXT
    # -----------------------------------------

    extracted_pages = extract_document_text(
        filename,
        file_content
    )

    total_pages = (
        len(extracted_pages)
        if extension == ".pdf"
        else 1
    )

    # -----------------------------------------
    # SPLIT TEXT INTO CHUNKS
    # -----------------------------------------

    split_documents = []

    for extracted_page in extracted_pages:

        page_number = extracted_page["page"]

        page_text = extracted_page["text"]

        page_documents = text_splitter.create_documents(
            [page_text],
            metadatas=[
                {
                    "page": page_number,
                    "source": filename
                }
            ]
        )

        for document in page_documents:

            split_documents.append(
                {
                    "text": document.page_content,
                    "page": page_number
                }
            )

    if not split_documents:
        raise ValueError(
            "Unable to create document chunks."
        )

    # -----------------------------------------
    # PREPARE CHROMADB DATA
    # -----------------------------------------

    chunk_ids = []
    chunk_texts = []
    chunk_metadatas = []

    for index, chunk in enumerate(split_documents):

        chunk_id = str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"{document_id}:{index}"
            )
        )

        chunk_ids.append(chunk_id)

        chunk_texts.append(
            chunk["text"]
        )

        chunk_metadatas.append(
            {
                "document_id": document_id,
                "user_id": str(user_id),
                "source": filename,
                "filename": filename,
                "file_hash": file_hash,
                "file_type": extension.replace(".", ""),
                "page": int(chunk["page"]),
                "chunk": int(index)
            }
        )

    # -----------------------------------------
    # STORE IN CHROMADB
    # -----------------------------------------

    batch_size = 100

    for start in range(
        0,
        len(chunk_ids),
        batch_size
    ):

        end = start + batch_size

        collection.add(
            ids=chunk_ids[start:end],
            documents=chunk_texts[start:end],
            metadatas=chunk_metadatas[start:end]
        )

    print(
        f"Document indexed successfully: {filename}"
    )

    print(
        f"Total pages: {total_pages}"
    )

    print(
        f"Total chunks: {len(chunk_ids)}"
    )

    return {
        "status": "success",
        "message": "Document processed successfully.",
        "document_id": document_id,
        "filename": filename,
        "file_hash": file_hash,
        "total_pages": total_pages,
        "total_chunks": len(chunk_ids),
        "extraction_methods": list(
            dict.fromkeys(
                page["method"]
                for page in extracted_pages
            )
        )
    }


# =====================================================
# 12. SEMANTIC DOCUMENT RETRIEVAL
# =====================================================

def retrieve_documents(
    question: str,
    top_k: int = 4,
    filename: str = None,
    min_relevance: float = None,
    user_id=None
):
    """
    Search document chunks using semantic similarity.

    Results are restricted to the current user's documents.
    """

    if not question or not question.strip():
        return []

    if user_id is None:
        raise ValueError(
            "user_id is required for secure document retrieval."
        )

    where_filter = build_document_filter(
        user_id=user_id,
        filename=filename
    )

    results = collection.query(
        query_texts=[question],
        n_results=max(1, top_k),
        where=where_filter,
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    retrieved_documents = []

    documents = results.get("documents", [[]])[0]

    metadatas = results.get("metadatas", [[]])[0]

    distances = results.get("distances", [[]])[0]

    for text, metadata, distance in zip(
        documents,
        metadatas,
        distances
    ):

        # Cosine distance is converted into a
        # similarity-style relevance score.
        relevance = max(
            0.0,
            min(1.0, 1.0 - float(distance))
        )

        if (
            min_relevance is not None
            and relevance < min_relevance
        ):
            continue

        retrieved_documents.append(
            {
                "text": text,
                "content": text,
                "metadata": metadata,
                "filename": metadata.get("source"),
                "page": metadata.get("page"),
                "score": relevance,
                "relevance": relevance
            }
        )

    return retrieved_documents


# =====================================================
# 13. RETRIEVE ALL CHUNKS FOR A DOCUMENT
# =====================================================

def retrieve_all_document_chunks(
    filename: str,
    user_id
):
    """
    Retrieve all indexed chunks for a particular
    document belonging to a particular user.
    """

    where_filter = build_document_filter(
        user_id=user_id,
        filename=filename
    )

    results = collection.get(
        where=where_filter,
        include=[
            "documents",
            "metadatas"
        ]
    )

    documents = []

    combined = zip(
        results.get("documents", []),
        results.get("metadatas", [])
    )

    for text, metadata in combined:

        documents.append(
            {
                "text": text,
                "content": text,
                "metadata": metadata,
                "page": metadata.get("page"),
                "chunk": metadata.get("chunk")
            }
        )

    documents.sort(
        key=lambda item: (
            item["page"] or 0,
            item["chunk"] or 0
        )
    )

    return documents


# =====================================================
# 14. LIST USER DOCUMENTS IN CHROMADB
# =====================================================

def list_indexed_documents(user_id):
    """
    Return indexed document information for one user.
    """

    if user_id is None:
        raise ValueError(
            "user_id is required."
        )

    results = collection.get(
        where={
            "user_id": str(user_id)
        },
        include=["metadatas"]
    )

    documents = {}

    for metadata in results.get("metadatas", []):

        document_id = metadata.get("document_id")

        if document_id not in documents:

            documents[document_id] = {
                "document_id": document_id,
                "filename": metadata.get("source"),
                "file_hash": metadata.get("file_hash"),
                "file_type": metadata.get("file_type"),
                "total_chunks": 0
            }

        documents[document_id]["total_chunks"] += 1

    return list(documents.values())


# =====================================================
# 15. DELETE DOCUMENT FROM CHROMADB
# =====================================================

def delete_document(
    filename: str,
    user_id
):
    """
    Delete a document's chunks only for the owner.
    """

    where_filter = build_document_filter(
        user_id=user_id,
        filename=filename
    )

    existing = collection.get(
        where=where_filter,
        include=["metadatas"]
    )

    if not existing["ids"]:
        return False

    collection.delete(
        ids=existing["ids"]
    )

    print(
        f"Deleted indexed document: {filename}"
    )

    return True


# =====================================================
# 16. DELETE BY DOCUMENT ID
# =====================================================

def delete_document_by_id(
    document_id: str,
    user_id
):
    """
    Delete indexed chunks by document ID and owner.
    """

    where_filter = build_document_filter(
        user_id=user_id,
        document_id=document_id
    )

    existing = collection.get(
        where=where_filter,
        include=["metadatas"]
    )

    if not existing["ids"]:
        return False

    collection.delete(
        ids=existing["ids"]
    )

    return True


# =====================================================
# 17. DOCUMENT CHUNK COUNT
# =====================================================

def get_document_chunk_count(
    filename: str,
    user_id
):
    """
    Return the number of chunks indexed for a document.
    """

    where_filter = build_document_filter(
        user_id=user_id,
        filename=filename
    )

    results = collection.get(
        where=where_filter,
        include=[]
    )

    return len(results.get("ids", []))


print("Legal AI RAG module loaded successfully!")
