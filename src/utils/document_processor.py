
from pathlib import Path
from pypdf import PdfReader


def extract_text_from_pdf(file_path: str) -> dict:
    """
    Extract text from an uploaded PDF document.
    """

    pdf_path = Path(file_path)

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF file not found: {file_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    reader = PdfReader(str(pdf_path))

    extracted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""

        extracted_pages.append({
            "page_number": page_number,
            "text": text.strip()
        })

    full_text = "\n\n".join(
        page["text"] for page in extracted_pages
    )

    return {
        "file_name": pdf_path.name,
        "total_pages": len(reader.pages),
        "extracted_text": full_text,
        "pages": extracted_pages,
        "extraction_status": (
            "Success" if full_text.strip()
            else "No readable text found"
        )
    }

if __name__ == "__main__":

    test_file = "data/applications/employment_certificate.pdf"

    result = extract_text_from_pdf(test_file)

    print("\n========== DOCUMENT EXTRACTION RESULT ==========")

    print("File Name:", result["file_name"])
    print("Total Pages:", result["total_pages"])
    print("Extraction Status:", result["extraction_status"])

    print("\nEXTRACTED TEXT:\n")
    print(result["extracted_text"])

    print("\n===============================================")