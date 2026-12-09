
import uuid
from pathlib import Path
from io import BytesIO

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from pypdf import PdfReader
from docx import Document

from langchain_text_splitters import RecursiveCharacterTextSplitter


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

CHROMA_PATH = BASE_DIR / "data" / "chroma_db"

CHROMA_PATH.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. CHROMADB CONFIGURATION
# --------------------------------------------------

chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_PATH)
)

embedding_function = SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

collection = chroma_client.get_or_create_collection(
    name="legal_documents",
    embedding_function=embedding_function,
    metadata={"hnsw:space": "cosine"}
)


# --------------------------------------------------
# 3. TEXT SPLITTER
# --------------------------------------------------

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=150,
    separators=["\n\n", "\n", " ", ""]
)


# --------------------------------------------------
# 4. EXTRACT TEXT FROM PDF
# --------------------------------------------------

def extract_pdf(file_content):

    reader = PdfReader(BytesIO(file_content))

    extracted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text() or ""

        if text.strip():

            extracted_pages.append({
                "text": text,
                "page": page_number
            })

    return extracted_pages


# --------------------------------------------------
# 5. EXTRACT TEXT FROM DOCX
# --------------------------------------------------

def extract_docx(file_content):

    document = Document(BytesIO(file_content))

    text = "\n".join(
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    )

    if not text.strip():
        return []

    return [{
        "text": text,
        "page": 0
    }]


# --------------------------------------------------
# 6. PROCESS AND STORE DOCUMENT
# --------------------------------------------------

def process_document(filename, file_content):

    extension = Path(filename).suffix.lower()

    if extension == ".pdf":

        pages = extract_pdf(file_content)

    elif extension == ".docx":

        pages = extract_docx(file_content)

    else:

        raise ValueError(
            "Only PDF and DOCX files are supported."
        )

    if not pages:

        raise ValueError(
            "No readable text found in the document. "
            "The PDF may be scanned or empty."
        )

    documents = []
    metadatas = []
    ids = []

    for page_data in pages:

        chunks = text_splitter.split_text(
            page_data["text"]
        )

        for chunk_index, chunk in enumerate(chunks):

            documents.append(chunk)

            metadatas.append({
                "source": Path(filename).name,
                "page": page_data["page"],
                "chunk": chunk_index
            })

            ids.append(str(uuid.uuid4()))

    if not documents:

        raise ValueError(
            "No text chunks were generated."
        )

    # Store document chunks in ChromaDB
    collection.add(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )

    return {
        "filename": Path(filename).name,
        "total_pages": len(pages),
        "total_chunks": len(documents)
    }


# --------------------------------------------------
# 7. RETRIEVE RELEVANT DOCUMENTS
# --------------------------------------------------

def retrieve_documents(question, top_k=4):

    total_documents = collection.count()

    if total_documents == 0:
        return []

    results = collection.query(
        query_texts=[question],
        n_results=min(top_k, total_documents),
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    retrieved_documents = []

    if not results["documents"] or not results["documents"][0]:
        return []

    for document, metadata, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):

        retrieved_documents.append({
            "content": document,
            "source": metadata["source"],
            "page": metadata["page"],
            "distance": distance
        })

    return retrieved_documents


# --------------------------------------------------
# 8. GET DOCUMENT COUNT
# --------------------------------------------------

def get_document_count():

    return collection.count()
