
from src.retrieval.ingestion import build_vector_store


def search_loan_policy(question: str, k: int = 2):
    """
    Retrieve relevant policy sections using semantic similarity.
    Remove exact duplicate and substantially overlapping results.
    """

    if not question or not question.strip():
        raise ValueError("Search question cannot be empty.")

    if k < 1:
        raise ValueError("k must be at least 1.")

    vector_store = build_vector_store()

    results = vector_store.similarity_search(
        question.strip(),
        k=max(k * 2, 4),
    )

    retrieved_context = []
    seen_exact = set()

    for result in results:

        content = result.page_content.strip()

        if not content:
            continue

        normalized_content = " ".join(
            content.lower().split()
        )

        if normalized_content in seen_exact:
            continue

        already_covered = any(
            normalized_content in existing
            or existing in normalized_content
            for existing in seen_exact
        )

        if already_covered:
            continue

        seen_exact.add(normalized_content)

        retrieved_context.append({
            "content": content,
            "source": result.metadata.get("source"),
            "page": result.metadata.get("page", "N/A"),
        })

        if len(retrieved_context) >= k:
            break

    return retrieved_context


if __name__ == "__main__":

    test_questions = [
        "What are the loan eligibility criteria?",
        "What documents are required for a salaried applicant?",
        "What are the loan risk indicators?",
        "Who makes the final lending decision?",
    ]

    for question in test_questions:

        print("\n" + "=" * 70)
        print("QUESTION:", question)
        print("=" * 70)

        results = search_loan_policy(question, k=2)

        for index, result in enumerate(results, start=1):
            print(f"\nResult {index}")
            print("Source:", result["source"])
            print("Page:", result["page"])
            print("Content:\n", result["content"])
