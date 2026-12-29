"""Load approved knowledge base files as LangChain Documents."""

from pathlib import Path

from langchain_community.document_loaders import (
    Docx2txtLoader,
    PyPDFLoader,
    TextLoader,
)
from langchain_core.documents import Document

from it_support.config.settings import get_config


def load_document(path: Path) -> list[Document]:
    """Validate and load PDF, DOCX, Markdown or TXT source files.

    Returns native LangChain Documents with source metadata and
    real page numbers for PDF documents.
    """
    config = get_config()

    if not path.is_file():
        raise ValueError("Document file does not exist")

    max_size = config["documents"]["max_file_size_mb"] * 1024 * 1024

    if path.stat().st_size > max_size:
        raise ValueError("Document exceeds the configured size limit")

    suffix = path.suffix.lower()

    if suffix == ".pdf":
        documents = PyPDFLoader(str(path)).load()

    elif suffix == ".docx":
        documents = Docx2txtLoader(str(path)).load()

    elif suffix in {".md", ".txt"}:
        documents = TextLoader(str(path), encoding="utf-8").load()

    else:
        raise ValueError(f"Unsupported document type: {suffix}")

    if not any(document.page_content.strip() for document in documents):
        raise ValueError("Document contains no readable text")

    for document in documents:
        metadata: dict[str, str | int] = {
            "file_name": path.name,
            "file_type": suffix.lstrip("."),
        }

        if suffix == ".pdf" and "page" in document.metadata:
            metadata["page_number"] = int(document.metadata["page"]) + 1

        document.metadata = metadata

    return documents
