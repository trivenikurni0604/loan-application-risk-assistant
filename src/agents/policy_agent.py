
from langchain_ollama import ChatOllama
from src.retrieval.search import search_loan_policy


llm = ChatOllama(
    model="qwen2.5:3b",
    temperature=0
)


def answer_policy_question(question: str):

    documents = search_loan_policy(question)

    context = "\n\n".join(
        doc["content"] for doc in documents
    )

    prompt = f"""
You are a banking loan policy assistant.

Answer the question using ONLY the
provided loan policy information.

If the information is unavailable,
clearly state that the policy does not
provide sufficient information.

Do not invent loan eligibility rules.

POLICY CONTEXT:
{context}

QUESTION:
{question}

Provide a clear and structured answer.
"""

    response = llm.invoke(prompt)

    return response.content


if __name__ == "__main__":

    question = (
        "What documents are required "
        "for a salaried loan applicant?"
    )

    answer = answer_policy_question(question)

    print("\nAI POLICY RESPONSE:\n")
    print(answer)
