
from pathlib import Path
import re

from pypdf import PdfReader
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import OllamaEmbeddings

from config import (
    POLICY_DIR,
    EMBEDDING_MODEL,
    OLLAMA_BASE_URL,
)


_VECTOR_STORE = None
_SOURCE_SIGNATURE = None


SECTION_HEADINGS = [
    "LOAN ELIGIBILITY POLICY",
    "DOCUMENTATION REQUIREMENTS",
    "RISK INDICATORS",
    "HUMAN OVERSIGHT",
]


def load_policy_documents():
    """Load PDF, TXT and Markdown policy documents."""

    documents = []

    for file_path in sorted(Path(POLICY_DIR).glob("*")):

        if not file_path.is_file():
            continue

        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            reader = PdfReader(str(file_path))

            for page_number, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""

                if text.strip():
                    documents.append(
                        Document(
                            page_content=text.strip(),
                            metadata={
                                "source": file_path.name,
                                "page": page_number,
                            },
                        )
                    )

        elif suffix in [".txt", ".md"]:
            text = file_path.read_text(encoding="utf-8")

            if text.strip():
                documents.append(
                    Document(
                        page_content=text.strip(),
                        metadata={
                            "source": file_path.name,
                            "page": "N/A",
                        },
                    )
                )

    return documents


def split_documents(documents):
    """Split policy documents using meaningful section headings."""

    chunks = []

    headings_pattern = "|".join(
        re.escape(heading) for heading in SECTION_HEADINGS
    )

    section_pattern = re.compile(
        rf"(?=^\s*(?:{headings_pattern})\s*$)",
        re.MULTILINE | re.IGNORECASE,
    )

    for document in documents:

        sections = section_pattern.split(document.page_content)

        for section in sections:

            section = section.strip()

            if not section:
                continue

            chunks.append(
                Document(
                    page_content=section,
                    metadata=document.metadata.copy(),
                )
            )

    # Remove duplicate sections.
    unique_chunks = []
    seen = set()

    for chunk in chunks:

        normalized = " ".join(
            chunk.page_content.lower().split()
        )

        if normalized and normalized not in seen:
            seen.add(normalized)
            unique_chunks.append(chunk)

    return unique_chunks


def get_source_signature():
    """Identify policy file changes."""

    signature = []

    for file_path in sorted(Path(POLICY_DIR).glob("*")):

        if file_path.is_file() and file_path.suffix.lower() in [
            ".pdf",
            ".txt",
            ".md",
        ]:
            stat = file_path.stat()

            signature.append(
                (
                    file_path.name,
                    stat.st_size,
                    stat.st_mtime_ns,
                )
            )

    return tuple(signature)


def build_vector_store():
    """Build or reuse the in-memory policy vector store."""

    global _VECTOR_STORE, _SOURCE_SIGNATURE

    current_signature = get_source_signature()

    if not current_signature:
        raise ValueError(
            f"No policy documents found in {POLICY_DIR}"
        )

    if (
        _VECTOR_STORE is not None
        and _SOURCE_SIGNATURE == current_signature
    ):
        return _VECTOR_STORE

    documents = load_policy_documents()

    if not documents:
        raise ValueError(
            "Policy documents were found, but no readable text was extracted."
        )

    chunks = split_documents(documents)

    if not chunks:
        raise ValueError(
            "No policy text chunks were generated."
        )

    embeddings = OllamaEmbeddings(
        model=EMBEDDING_MODEL,
        base_url=OLLAMA_BASE_URL,
    )

    vector_store = InMemoryVectorStore(embeddings)

    vector_store.add_documents(chunks)

    _VECTOR_STORE = vector_store
    _SOURCE_SIGNATURE = current_signature

    print(
        f"Policy ingestion completed: "
        f"{len(documents)} documents, "
        f"{len(chunks)} unique chunks."
    )

    return _VECTOR_STORE


if __name__ == "__main__":
    print("Loading loan policy documents...")

    vector_store = build_vector_store()

    print("RAG ingestion completed successfully!")
    print("Vector store created and indexed.")
