# Loan Application Risk Assistant

## 1. Project Overview

The **Loan Application Risk Assistant** is an AI-assisted loan application assessment prototype designed to support preliminary loan document review, policy retrieval, financial risk analysis, and human review.

The application uses multiple agents orchestrated through LangGraph to process applicant information, extract information from submitted PDF documents, retrieve relevant loan policies, identify potential risks, and generate preliminary recommendations.

The system does not approve or reject loans. Final lending decisions remain with authorized loan officers.

## 2. Objectives

- Automate extraction of information from loan application documents.
- Validate applicant information against submitted documents.
- Identify missing mandatory documents and insufficient document periods.
- Retrieve relevant loan eligibility policies using Retrieval-Augmented Generation (RAG).
- Perform cross-document consistency checks.
- Reconcile bank statement balances.
- Calculate existing EMI-to-income ratio.
- Generate explainable risk indicators and preliminary recommendations.
- Maintain assessment history and support human reviewer updates.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.13 |
| User Interface | Streamlit |
| Agent Orchestration | LangGraph |
| LLM Framework | LangChain |
| Local Language Model | Ollama – Qwen 2.5 3B |
| Embedding Model | Ollama – nomic-embed-text |
| Retrieval | InMemoryVectorStore |
| Document Processing | PyPDF |
| Database | SQLite |
| Data Processing | Pandas |

## 4. System Architecture

The application follows a multi-agent workflow.

### Agent Components

**1. Policy Retrieval Agent**
- Loads loan policy documents.
- Splits policy content into searchable chunks.
- Generates embeddings using the Ollama embedding model.
- Retrieves relevant policy information based on applicant assessment requirements.

**2. Document Processing Agent**
- Processes uploaded PDF documents.
- Identifies document types.
- Extracts relevant applicant information.
- Identifies missing fields.
- Compares extracted information against applicant-provided details.
- Checks document periods and identifies potential discrepancies.

**3. Loan Assessment Agent**
- Validates mandatory application fields.
- Retrieves relevant loan policy context.
- Coordinates document processing and validation.
- Performs preliminary financial risk analysis.
- Aggregates risk indicators and recommendations.
- Generates a structured assessment report.

**4. Human Review Component**
- Saves assessment records in SQLite.
- Displays previous assessments.
- Allows reviewers to update review status.
- Captures reviewer comments.

### Workflow

Applicant Information + PDF Documents  
↓  
Application Validation  
↓  
Policy Retrieval (RAG)  
↓  
Document Processing Agent  
↓  
Cross-Document Validation  
↓  
Financial Risk Analysis  
↓  
Risk Indicators and Recommendations  
↓  
Structured Assessment Report  
↓  
SQLite Review History  
↓  
Authorized Loan Officer Review

## 5. Key Features

### Applicant Information
- Applicant name and age.
- Employment type.
- Monthly income.
- Existing monthly EMI.
- Requested loan amount.
- Applicant-provided credit score.

### Document Management

Supports processing of:
- Identity proof.
- Address proof.
- Employment certificate/details.
- Salary slips.
- Bank statements.

### Document Validation
- Document type identification.
- Field extraction.
- Applicant and document information comparison.
- Missing mandatory document detection.
- Salary slip period checks.
- Bank statement period checks.
- Cross-document consistency validation.

### Financial Risk Analysis
- Existing EMI-to-income ratio calculation.
- Income and existing obligation review.
- Bank statement reconciliation.
- Identification of potential financial risk indicators.

### Policy Retrieval (RAG)
- Retrieves relevant loan eligibility requirements.
- Uses local embeddings and a local language model.
- Provides policy context for preliminary assessment.

### Explainability
- Displays extracted document information.
- Shows validation results.
- Identifies missing documents and discrepancies.
- Presents risk indicators and recommendations.

### Human Oversight
- Maintains assessment history.
- Supports reviewer status updates.
- Stores reviewer comments.
- Keeps final lending decisions with authorized loan officers.

## 6. Project Structure

```text
loan-application-risk-assistant/
│
├── data/
│   ├── policies/
│   └── applications/
│
├── src/
│   ├── agents/
│   │   ├── loan_agent.py
│   │   ├── document_agent.py
│   │   ├── document_agent.py
│   │   └── policy_agent.py
│   │
│   ├── retrieval/
│   │   ├── ingestion.py
│   │   ├── retriever.py
│   │   └── search.py
│   │
│   └── utils/
│       ├── document_processor.py
│       └── review_history.py
│
├── tests/
│   └── test_loan_agent.py
│
├── logs/
│   └── loan_reviews.db
│
├── app.py
├── app_backup.py
├── config.py
├── requirements.txt
├── .env
├── .gitignore
├── README.md
└── README_backup.md
```

## 7. Prerequisites

Install the following before running the application:

- Python 3.13
- Ollama
- VS Code or another Python IDE

Download the required Ollama models:

```powershell
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

Ensure Ollama is running locally.

## 8. Installation and Setup

### Step 1: Navigate to the project directory

```powershell
cd "loan-application-risk-assistant"
```

### Step 2: Create a virtual environment

```powershell
python -m venv .venv
```

### Step 3: Install project dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 4: Configure Ollama

Ensure the local Ollama service is accessible at:

```text
http://localhost:11434
```

The configured models are:

- LLM: qwen2.5:3b
- Embeddings: nomic-embed-text

### Step 5: Configure loan policies

Place the loan policy documents inside:

```text
data/policies/
```

The application uses these documents as its policy knowledge base.

## 9. Running the Application

From the project root, execute:

```powershell
python -m streamlit run app.py
```

Alternatively, using the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local Streamlit URL displayed in the terminal, normally:

```text
http://localhost:8501
```

## 10. Application Navigation

### New Assessment
- Enter applicant information.
- Upload loan application PDF documents.
- Run the assessment.
- Review extracted information and validation results.
- Download the assessment report.

### Review History
- View saved assessments.
- Open previous assessment reports.
- Update review status.
- Add reviewer comments.

### Technical Logs
- View the latest assessment ID and available session debug information.
- Inspect the latest assessment output.
- Detailed agent execution messages are available in the VS Code terminal.

## 11. Automated Testing

The project includes automated unit tests covering application validation, document processing, period validation, bank statement reconciliation, and risk assessment reporting.

### Run automated tests

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_loan_agent -v
```

### Latest Test Results

| Test Category | Result |
|---|---|
| Loan application validation | Passed |
| Document processing and validation | Passed |
| Bank statement reconciliation | Passed |
| Period validation | Passed |
| Risk assessment report | Passed |
| Total automated tests | 20/20 Passed |

**Test Execution Status: SUCCESS**

### Dependency Verification

Run:

```powershell
.\.venv\Scripts\python.exe -m pip check
```

Latest result:

```text
No broken requirements found.
```

## 12. Sample Assessment Results

The sample application used for testing contains:

| Field | Value |
|---|---:|
| Applicant | Applicant A |
| Age | 30 |
| Monthly Income | ₹65,000 |
| Existing Monthly EMI | ₹15,000 |
| Loan Amount Requested | ₹8,00,000 |
| Credit Score (Applicant Provided) | 750 |
| Documents Submitted | 5 |
| Successful Extractions | 5 |
| Failed Extractions | 0 |

### Sample Financial Analysis

EMI-to-income ratio:

15,000 / 65,000 × 100 = 23.08%

### Sample Bank Reconciliation

| Particulars | Amount |
|---|---:|
| Opening Balance | ₹25,000 |
| Total Credits | ₹65,000 |
| Total Debits | ₹27,000 |
| Calculated Closing Balance | ₹63,000 |
| Reported Closing Balance | ₹63,000 |
| Difference | ₹0 |

### Observed Documentation Risks

- Only one month of salary slips was available instead of the required three months.
- Only one month of bank statements was available instead of the required six months.

The system identifies these as documentation gaps and recommends obtaining additional documents.

## 13. Limitations and Assumptions

- The application is a local prototype, not a production lending platform.
- Document extraction does not independently authenticate documents.
- Credit scores and applicant information are not verified against external institutions.
- No live credit bureau or banking integration is implemented.
- The sample policy does not define a numerical EMI-to-income acceptance threshold.
- The retrieval vector store is maintained in memory and is rebuilt when the application process restarts.
- The system provides preliminary recommendations only.
- Final lending decisions require authorized human review.

## 14. Future Enhancements

Potential future improvements include:

- Integration with external credit bureau services.
- Secure document authenticity verification.
- Persistent vector database integration.
- Advanced audit and traceability reporting.
- Expanded integration and end-to-end test coverage.
- Role-based reviewer access.
- Improved monitoring and application logging.

## 15. Human Oversight and Disclaimer

This application is designed to assist loan officers by automating preliminary document review and risk identification.

It must not independently approve, reject, or sanction loan applications.

All lending decisions must be made by authorized loan officers after independent verification of applicant information, supporting documents, credit history, and repayment capacity.

---

**Project:** Loan Application Risk Assistant  
**Assignment:** L2 – Agentic AI Use Case  
**Purpose:** AI-assisted loan document processing and preliminary risk assessment  
**Decision Authority:** Authorized Loan Officer
