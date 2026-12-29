"""Clean source documents and split them into retrieval-ready chunks."""

import re
from collections import Counter

from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from it_support.config.settings import get_config


def clean_documents(
    documents: list[Document],
    excluded_pages: set[int] | None = None,
) -> list[Document]:
    """Clean document text while preserving source metadata.

    Removes excluded PDF pages, repeated page headers and footers,
    and unnecessary whitespace.
    """
    excluded_pages = excluded_pages or set()

    selected = [
        document
        for document in documents
        if document.metadata.get("page_number") not in excluded_pages
    ]

    # Identify repeated headers and footers across actual PDF pages.
    pdf_pages = [
        document.page_content.strip().splitlines()
        for document in selected
        if document.metadata.get("file_type") == "pdf" and document.page_content.strip()
    ]

    headers = Counter(page[0].strip() for page in pdf_pages if len(page) > 2)

    footers = Counter(page[-1].strip() for page in pdf_pages if len(page) > 2)

    cleaned = []

    for document in selected:
        text = document.page_content.strip()
        lines = text.splitlines()

        if document.metadata.get("file_type") == "pdf" and len(lines) > 2:
            if headers[lines[0].strip()] > 1:
                lines.pop(0)

            if footers[lines[-1].strip()] > 1:
                lines.pop()

        text = "\n".join(lines)

        text = re.sub(r"(?m)^[^\w\r\n]*(?:\r?\n|$)", "", text)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()

        if text:
            cleaned.append(
                Document(
                    page_content=text,
                    metadata=document.metadata.copy(),
                )
            )

    return cleaned


def chunk_document(
    documents: list[Document],
    excluded_pages: set[int] | None = None,
) -> list[Document]:
    """Create structure-aware chunks using LangChain text splitters.

    Preserves source metadata, Markdown headings and real PDF
    page numbers for retrieval and citations.
    """
    config = get_config()

    chunk_size = config["chunking"]["chunk_size"]
    chunk_overlap = config["chunking"]["chunk_overlap"]

    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("Invalid chunk size or overlap")

    documents = clean_documents(documents, excluded_pages)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "h1"),
            ("##", "h2"),
            ("###", "h3"),
            ("####", "h4"),
            ("#####", "h5"),
            ("######", "h6"),
        ],
        strip_headers=False,
    )

    prepared = []

    for document in documents:
        if document.metadata.get("file_type") == "md":
            sections = markdown_splitter.split_text(document.page_content)

            for section in sections:
                heading = next(
                    (
                        section.metadata[f"h{level}"]
                        for level in range(6, 0, -1)
                        if f"h{level}" in section.metadata
                    ),
                    "",
                )

                section.metadata.update(document.metadata)
                section.metadata["section_heading"] = heading

            prepared.extend(sections)

        else:
            prepared.append(document)

    chunks = [
        chunk
        for chunk in splitter.split_documents(prepared)
        if re.search(r"\w", chunk.page_content)
    ]

    for index, chunk in enumerate(chunks, start=1):
        chunk.metadata["anchor"] = chunk.metadata.get("section_heading") or (
            f"page-{chunk.metadata['page_number']}"
            if "page_number" in chunk.metadata
            else f"chunk-{index}"
        )

    return chunks
