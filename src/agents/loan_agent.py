
import json
from pathlib import Path
from typing import TypedDict, Any

from langgraph.graph import StateGraph, START, END

from src.retrieval.search import search_loan_policy
from src.agents.document_agent import process_application_documents


# --------------------------------------------------
# 1. Configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]
APPLICATION_DIR = BASE_DIR / "data" / "applications"

REQUIRED_SALARY_SLIP_PERIODS = 3
REQUIRED_BANK_STATEMENT_PERIODS = 6


# --------------------------------------------------
# 2. Define LangGraph State
# --------------------------------------------------

class LoanAssessmentState(TypedDict):
    application: dict[str, Any]
    document_paths: list[str]
    policy_context: str
    document_assessment: dict[str, Any]
    risk_assessment: str


# --------------------------------------------------
# 3. Deterministic Application Validation
# --------------------------------------------------

def validate_application(
    application: dict,
    document_assessment: dict | None = None
):
    print("\n[Python] Validating application information...")

    document_assessment = document_assessment or {}

    # Check required application fields
    required_fields = [
        "applicant_name",
        "age",
        "employment_type",
        "monthly_income",
        "existing_monthly_emi",
        "loan_amount_requested",
        "credit_score"
    ]

    missing_fields = [
        field
        for field in required_fields
        if application.get(field) is None
        or application.get(field) == ""
    ]

    # Check minimum age requirement
    age = application.get("age")
    age_eligibility = "Unable to assess"

    try:
        if age is not None:
            age_value = float(age)

            if age_value >= 21:
                age_eligibility = "Meets minimum age requirement"
            else:
                age_eligibility = "Does not meet minimum age requirement"

    except (ValueError, TypeError):
        age_eligibility = "Invalid age information"

    # Identify mandatory document categories
    employment_type = str(
        application.get("employment_type", "")
    ).strip().lower()

    mandatory_documents = {
        "Identity proof",
        "Address proof",
        "Employment details"
    }

    if employment_type == "salaried":
        mandatory_documents.update({
            "Latest three months salary slips",
            "Latest six months bank statements"
        })

    document_type_mapping = {
        "Identity Proof": "Identity proof",
        "Address Proof": "Address proof",
        "Employment Certificate": "Employment details",
        "Salary Slip": "Latest three months salary slips",
        "Bank Statement": "Latest six months bank statements"
    }

    document_results = document_assessment.get(
        "document_results", []
    )

    successfully_extracted_types = set()

    for result in document_results:
        if result.get("extraction_status") != "Success":
            continue

        document_type = result.get("document_type")
        required_name = document_type_mapping.get(document_type)

        if required_name:
            successfully_extracted_types.add(required_name)

    submitted_documents = (
        mandatory_documents & successfully_extracted_types
    )

    missing_document_categories = sorted(
        mandatory_documents - submitted_documents
    )

    # Read period coverage from Document Agent
    salary_slip_periods = document_assessment.get(
        "salary_slip_periods_found", []
    )

    bank_statement_periods = document_assessment.get(
        "bank_statement_periods_found", []
    )

    salary_period_count = document_assessment.get(
        "salary_slip_period_count", len(salary_slip_periods)
    )

    bank_period_count = document_assessment.get(
        "bank_statement_period_count", len(bank_statement_periods)
    )

    salary_status = document_assessment.get(
        "salary_slip_requirement_status",
        "Unable to determine period coverage"
    )

    bank_status = document_assessment.get(
        "bank_statement_requirement_status",
        "Unable to determine period coverage"
    )

    salary_consecutive = document_assessment.get(
        "salary_slip_consecutive_periods"
    )

    bank_consecutive = document_assessment.get(
        "bank_statement_consecutive_months"
    )

    bank_unparsed_periods = document_assessment.get(
        "bank_statement_unparsed_periods", []
    )

    insufficient_document_periods = []

    if employment_type == "salaried":

        if (
            salary_period_count < REQUIRED_SALARY_SLIP_PERIODS
            or salary_status != "Sufficient distinct periods detected"
        ):
            insufficient_document_periods.append(
                "Latest three months salary slips"
            )

        if (
            bank_period_count < REQUIRED_BANK_STATEMENT_PERIODS
            or bank_status != "Sufficient distinct periods detected"
        ):
            insufficient_document_periods.append(
                "Latest six months bank statements"
            )

    # Calculate existing EMI-to-income ratio
    monthly_income = application.get("monthly_income")
    existing_emi = application.get("existing_monthly_emi")

    emi_ratio = None
    calculation_status = "Unavailable"

    try:
        if monthly_income is not None and existing_emi is not None:

            income = float(monthly_income)
            emi = float(existing_emi)

            if income > 0 and emi >= 0:
                emi_ratio = round((emi / income) * 100, 2)
                calculation_status = "Calculated"
            else:
                calculation_status = "Invalid income or EMI value"

    except (ValueError, TypeError):
        calculation_status = (
            "Unable to calculate due to invalid numerical values"
        )

    validation_results = {
        "missing_application_fields": missing_fields,
        "age_eligibility": age_eligibility,
        "mandatory_documents": sorted(mandatory_documents),
        "submitted_mandatory_documents": sorted(submitted_documents),
        "missing_document_categories": missing_document_categories,
        "insufficient_document_periods": insufficient_document_periods,
        "salary_slip_periods_detected": salary_slip_periods,
        "salary_slip_period_count": salary_period_count,
        "salary_slip_consecutive_periods": salary_consecutive,
        "salary_slip_requirement_status": salary_status,
        "bank_statement_periods_detected": bank_statement_periods,
        "bank_statement_period_count": bank_period_count,
        "bank_statement_consecutive_months": bank_consecutive,
        "bank_statement_unparsed_periods": bank_unparsed_periods,
        "bank_statement_requirement_status": bank_status,
        "emi_to_income_ratio_percentage": emi_ratio,
        "emi_calculation_status": calculation_status,
        "verification_status": {
            "employment": "Pending independent verification",
            "income": "Pending independent verification",
            "credit_history": "Pending independent verification",
            "existing_emi": "Pending independent verification",
            "document_authenticity": "Not independently authenticated"
        }
    }

    return validation_results


# --------------------------------------------------
# 4. Retrieve Loan Policy
# --------------------------------------------------

def retrieve_policy(state: LoanAssessmentState):

    print("\n[Agent 1] Retrieving loan policy...")

    documents = search_loan_policy(
        "Loan eligibility, documentation requirements, "
        "income stability, credit history and financial obligations",
        k=4
    )

    context = "\n\n".join(
        doc["content"] for doc in documents
    )

    return {
        "policy_context": context
    }


# --------------------------------------------------
# 5. Process Applicant Documents
# --------------------------------------------------

def process_documents(state: LoanAssessmentState):

    print("\n[Agent 2] Processing applicant documents...")

    application = state["application"]
    document_paths = state.get("document_paths", [])

    if not document_paths:

        print("[Document Agent] No document files supplied.")

        document_assessment = {
            "applicant_name": application.get("applicant_name"),
            "total_documents_submitted": 0,
            "successful_extractions": 0,
            "failed_extractions": 0,
            "document_types_found": [],
            "missing_document_types": [
                "Employment Certificate",
                "Salary Slip",
                "Bank Statement",
                "Identity Proof",
                "Address Proof"
            ],
            "documents_requiring_review": [],
            "salary_slip_periods_found": [],
            "salary_slip_period_count": 0,
            "salary_slip_requirement_status": (
                "No salary slips supplied"
            ),
            "bank_statement_periods_found": [],
            "bank_statement_period_count": 0,
            "bank_statement_requirement_status": (
                "No bank statements supplied"
            ),
            "bank_statement_unparsed_periods": [],
            "cross_document_checks": {
                "overall_status": "Not performed",
                "checks": [],
                "discrepancies": []
            },
            "document_results": [],
            "authenticity_status": (
                "No documents supplied for processing."
            )
        }

    else:

        document_assessment = process_application_documents(
            application,
            document_paths
        )

    print("\n========== DOCUMENT PROCESSING RESULTS ==========")

    print(
        json.dumps(
            document_assessment,
            indent=2,
            default=str
        )
    )

    return {
        "document_assessment": document_assessment
    }


# --------------------------------------------------
# 6. Assess Loan Application
# --------------------------------------------------

def assess_risk(state: LoanAssessmentState):

    print("\n[Agent 3] Assessing loan application...")

    application = state["application"]

    document_assessment = state.get(
        "document_assessment", {}
    )

    policy_context = state.get("policy_context", "")

    # 1. Run deterministic validation
    validation_results = validate_application(
        application,
        document_assessment
    )

    print("\n========== PYTHON VALIDATION RESULTS ==========")

    print(json.dumps(validation_results, indent=2, default=str))

    # 2. Applicant information
    applicant_information = {
        "Applicant Name": application.get("applicant_name"),
        "Age": application.get("age"),
        "Employment Type": application.get("employment_type"),
        "Monthly Income": application.get("monthly_income"),
        "Existing Monthly EMI": application.get(
            "existing_monthly_emi"
        ),
        "Loan Amount Requested": application.get(
            "loan_amount_requested"
        ),
        "Credit Score": application.get("credit_score")
    }

    # 3. Collect document-level and cross-document discrepancies
    cross_document_checks = document_assessment.get(
        "cross_document_checks",
        {
            "overall_status": "Not performed",
            "checks": [],
            "discrepancies": []
        }
    )

    document_results = document_assessment.get(
        "document_results", []
    )

    all_discrepancies = []

    # Individual document discrepancies
    for result in document_results:

        file_name = result.get("file_name", "Unknown file")

        for discrepancy in result.get("discrepancies", []) or []:
            all_discrepancies.append(
                f"{file_name}: {discrepancy}"
            )

    # Cross-document discrepancies
    for discrepancy in cross_document_checks.get(
        "discrepancies", []
    ) or []:

        all_discrepancies.append(
            f"Cross-document check: {discrepancy}"
        )

    # Remove duplicate entries
    all_discrepancies = list(dict.fromkeys(all_discrepancies))

    # Determine overall consistency status
    overall_status = cross_document_checks.get(
        "overall_status",
        "Not performed"
    )

    if all_discrepancies:
        overall_status = "Discrepancies detected"

    elif not document_results:
        overall_status = "Not performed"

    cross_document_check_rows = list(
        cross_document_checks.get("checks", []) or []
    )

    document_level_discrepancies = [
        item for item in all_discrepancies
        if not item.startswith("Cross-document check:")
    ]

    if document_level_discrepancies:

        cross_document_check_rows.append({
            "check": "Applicant information versus individual documents",
            "status": "Discrepancy detected",
            "details": document_level_discrepancies
        })

    # 4. Collect bank reconciliation results
    bank_reconciliation_results = []

    for result in document_results:

        reconciliation = result.get("bank_reconciliation")

        if reconciliation:

            bank_reconciliation_results.append({
                "file_name": result.get("file_name"),
                **reconciliation
            })

    # 5. Build factual assessment report
    factual_report = {

        "APPLICATION SUMMARY":
            "Preliminary assessment based on applicant-provided "
            "information and submitted document extraction results.",

        "ELIGIBILITY CHECK": {
            "Age Eligibility":
                validation_results["age_eligibility"]
        },

        "DOCUMENT PROCESSING SUMMARY": {

            "Total Documents Submitted":
                document_assessment.get(
                    "total_documents_submitted", 0
                ),

            "Successful Extractions":
                document_assessment.get(
                    "successful_extractions", 0
                ),

            "Failed Extractions":
                document_assessment.get(
                    "failed_extractions", 0
                ),

            "Document Types Found":
                document_assessment.get(
                    "document_types_found", []
                ),

            "Documents Requiring Review":
                document_assessment.get(
                    "documents_requiring_review", []
                ),

            "Authenticity Status":
                document_assessment.get(
                    "authenticity_status",
                    "Not independently authenticated."
                )
        },

        "DOCUMENTATION CHECK": {

            "Submitted Mandatory Document Categories":
                validation_results["submitted_mandatory_documents"],

            "Missing Document Categories":
                validation_results["missing_document_categories"],

            "Insufficient Document Periods":
                validation_results["insufficient_document_periods"],

            "Salary Slip Periods":
                validation_results["salary_slip_periods_detected"],

            "Salary Slip Period Count":
                validation_results["salary_slip_period_count"],

            "Salary Slip Consecutive Periods":
                validation_results["salary_slip_consecutive_periods"],

            "Salary Slip Requirement":
                validation_results["salary_slip_requirement_status"],

            "Bank Statement Periods":
                validation_results["bank_statement_periods_detected"],

            "Bank Statement Period Count":
                validation_results["bank_statement_period_count"],

            "Bank Statement Consecutive Months":
                validation_results["bank_statement_consecutive_months"],

            "Bank Statement Unparsed Periods":
                validation_results["bank_statement_unparsed_periods"],

            "Bank Statement Requirement":
                validation_results["bank_statement_requirement_status"]
        },

        "CROSS-DOCUMENT CONSISTENCY CHECKS": {

            "Overall Status": overall_status,

            "Checks": cross_document_check_rows,

            "Discrepancies": all_discrepancies
        },

        "BANK STATEMENT RECONCILIATION":
            bank_reconciliation_results,

        "APPLICANT-PROVIDED INFORMATION":
            applicant_information,

        "EXTRACTED DOCUMENT RESULTS":
            document_results,

        "RETRIEVED POLICY CONTEXT":
            policy_context,

        "INDEPENDENTLY VERIFIED INFORMATION":
            "No independent verification evidence supplied.",

        "MISSING APPLICATION FIELDS":
            validation_results["missing_application_fields"],

        "PENDING VERIFICATION":
            validation_results["verification_status"],

        "FINANCIAL RISK ANALYSIS": {

            "Monthly Income":
                application.get("monthly_income"),

            "Existing Monthly EMI":
                application.get("existing_monthly_emi"),

            "EMI-to-Income Ratio (%)":
                validation_results["emi_to_income_ratio_percentage"],

            "EMI Calculation Status":
                validation_results["emi_calculation_status"],

            "Credit Score":
                application.get("credit_score"),

            "Loan Amount Requested":
                application.get("loan_amount_requested"),

            "Credit History Review":
                "Pending independent review"
        }
    }

    # 6. Generate evidence-based risk indicators
    risk_indicators = []

    missing_categories = validation_results[
        "missing_document_categories"
    ]

    insufficient_periods = validation_results[
        "insufficient_document_periods"
    ]

    for document in missing_categories:

        risk_indicators.append(
            f"Missing mandatory document category: {document}."
        )

    for document in insufficient_periods:

        risk_indicators.append(
            f"Insufficient document period coverage: {document}."
        )

    failed_extractions = document_assessment.get(
        "failed_extractions", 0
    )

    if failed_extractions > 0:

        risk_indicators.append(
            f"{failed_extractions} document(s) could not be "
            "successfully extracted and require review."
        )

    # Individual document findings
    for result in document_results:

        file_name = result.get("file_name", "Unknown file")

        for discrepancy in result.get("discrepancies", []) or []:

            risk_indicators.append(
                f"Document discrepancy in {file_name}: {discrepancy}"
            )

        verification_status = result.get("verification_status")

        if verification_status not in (
            None,
            "Content checks passed; authenticity unverified"
        ):

            risk_indicators.append(
                f"Document requires review: {file_name}. "
                f"Status: {verification_status}"
            )

    # Cross-document findings
    for discrepancy in cross_document_checks.get(
        "discrepancies", []
    ) or []:

        risk_indicators.append(
            f"Cross-document discrepancy: {discrepancy}"
        )

    # Bank reconciliation exceptions
    for reconciliation in bank_reconciliation_results:

        if reconciliation.get("status") != "Reconciled":

            risk_indicators.append(
                "Bank statement reconciliation requires review: "
                f"{reconciliation.get('file_name')}. "
                f"Status: {reconciliation.get('status')}."
            )

    # Unparsed bank statement periods
    for period in validation_results[
        "bank_statement_unparsed_periods"
    ]:

        risk_indicators.append(
            f"Bank statement period could not be interpreted: {period}."
        )

    if not risk_indicators:

        risk_indicators.append(
            "No confirmed risk indicators identified from the "
            "available application and document information. "
            "Independent verification is still pending."
        )

    # 7. Generate preliminary recommendations
    recommendations = []

    if missing_categories:

        recommendations.append(
            "Obtain the missing mandatory document categories: "
            + ", ".join(missing_categories)
            + "."
        )

    if insufficient_periods:

        recommendations.append(
            "Request additional documents to satisfy the required "
            "period coverage: "
            + ", ".join(insufficient_periods)
            + "."
        )

    if failed_extractions > 0:

        recommendations.append(
            "Review documents that could not be extracted successfully "
            "and request clearer copies where necessary."
        )

    if document_assessment.get("documents_requiring_review"):

        recommendations.append(
            "Manually review documents flagged by the Document Agent."
        )

    if all_discrepancies:

        recommendations.append(
            "Investigate the document-level and cross-document "
            "discrepancies before proceeding with the assessment."
        )

    if any(
        item.get("status") != "Reconciled"
        for item in bank_reconciliation_results
    ):

        recommendations.append(
            "Review bank statements with reconciliation exceptions."
        )

    recommendations.append(
        "Complete independent verification of employment, income, "
        "credit history, existing financial obligations and "
        "document authenticity."
    )

    recommendations.append(
        "Review credit history and repayment capacity in accordance "
        "with the loan policy. The policy does not specify a numerical "
        "EMI-to-income acceptance threshold."
    )

    recommendations.append(
        "The authorized loan officer must review the complete "
        "assessment before making the final lending decision."
    )

    # 8. Add structured fields for dashboard extraction
    factual_report["RISK INDICATORS"] = risk_indicators

    factual_report["PRELIMINARY RECOMMENDATIONS"] = recommendations

    # 9. Construct final assessment report
    final_report = f"""
========== LOAN APPLICATION ASSESSMENT ==========

{json.dumps(factual_report, indent=2, default=str)}

========== RISK INDICATORS ==========

{chr(10).join("- " + item for item in risk_indicators)}

========== PRELIMINARY RECOMMENDATION ==========

{chr(10).join("- " + item for item in recommendations)}

IMPORTANT:
This is a preliminary risk assessment only.
Document extraction does not establish document authenticity.
The final lending decision must remain with an
authorized loan officer.

=================================================
"""

    return {
        "risk_assessment": final_report
    }


# --------------------------------------------------
# 7. Build LangGraph Workflow
# --------------------------------------------------

workflow = StateGraph(LoanAssessmentState)

workflow.add_node("retrieve_policy", retrieve_policy)
workflow.add_node("process_documents", process_documents)
workflow.add_node("assess_risk", assess_risk)

workflow.add_edge(START, "retrieve_policy")
workflow.add_edge("retrieve_policy", "process_documents")
workflow.add_edge("process_documents", "assess_risk")
workflow.add_edge("assess_risk", END)

loan_graph = workflow.compile()


# --------------------------------------------------
# 8. Execute Loan Assessment
# --------------------------------------------------

def evaluate_loan_application(
    application: dict,
    document_paths: list[str] | None = None
):

    if document_paths is None:
        document_paths = application.get("document_paths", [])

    initial_state = {
        "application": application,
        "document_paths": document_paths,
        "policy_context": "",
        "document_assessment": {},
        "risk_assessment": ""
    }

    result = loan_graph.invoke(initial_state)

    return result["risk_assessment"]


# --------------------------------------------------
# 9. Sample Application for Testing
# --------------------------------------------------

if __name__ == "__main__":

    sample_application = {
        "applicant_name": "Applicant A",
        "age": 30,
        "employment_type": "Salaried",
        "monthly_income": 65000,
        "existing_monthly_emi": 15000,
        "loan_amount_requested": 800000,
        "credit_score": 750
    }

    sample_document_paths = [
        str(APPLICATION_DIR / "employment_certificate.pdf"),
        str(APPLICATION_DIR / "salary_slip.pdf"),
        str(APPLICATION_DIR / "bank_statement.pdf"),
        str(APPLICATION_DIR / "identity_proof.pdf"),
        str(APPLICATION_DIR / "address_proof.pdf")
    ]

    print("\n========== LOAN RISK ASSESSMENT ==========")

    assessment = evaluate_loan_application(
        sample_application,
        sample_document_paths
    )

    print("\n========== ASSESSMENT REPORT ==========\n")

    print(assessment)

    print("\n========== END OF ASSESSMENT ==========")
