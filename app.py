import json
import re
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from src.agents.loan_agent import evaluate_loan_application

from src.utils.review_history import (
    save_assessment,
    get_all_assessments,
    update_review,
    save_loan_officer_decision,
    get_loan_officer_decisions,
)


# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Loan Application Risk Assistant",
    page_icon="🏦",
    layout="wide",
)

st.title("🏦 Loan Application Risk Assistant")

st.caption(
    "Loan document processing and preliminary risk assessment portal"
)

st.info(
    "This system provides recommendations only. "
    "Final lending decisions remain with authorized loan officers."
)


# ==================================================
# 2. REPORT PARSING HELPERS
# ==================================================

def parse_assessment_report(report):

    if isinstance(report, dict):
        return report

    if not isinstance(report, str):
        return None

    json_start = report.find("{")

    if json_start == -1:
        return None

    try:
        parsed, _ = json.JSONDecoder().raw_decode(
            report[json_start:]
        )
        return parsed

    except json.JSONDecodeError:
        return None


def extract_bullet_section(report, heading):

    if not isinstance(report, str):
        return []

    pattern = (
        rf"^\s*{re.escape(heading)}\s*$"
        rf"(.*?)(?=^\s*=+\s*$|\Z)"
    )

    match = re.search(
        pattern,
        report,
        flags=re.IGNORECASE | re.DOTALL | re.MULTILINE,
    )

    if not match:
        return []

    items = []

    for line in match.group(1).splitlines():

        line = line.strip()

        if line.startswith("- "):
            items.append(line[2:].strip())

    return items


def get_report_list(data, key, report, fallback_heading=None):

    items = data.get(key, [])

    if isinstance(items, list) and items:
        return items

    if fallback_heading:
        return extract_bullet_section(
            report,
            fallback_heading
        )

    return items if isinstance(items, list) else []


def display_list(items, empty_message="No items reported."):

    if not items:
        st.caption(empty_message)
        return

    for item in items:

        if isinstance(item, dict):
            st.write(item)

        else:
            st.write(f"• {item}")


def format_currency(value):

    try:
        return f"₹{float(value):,.0f}"

    except (TypeError, ValueError):
        return "N/A"


def format_percentage(value):

    try:
        return f"{float(value):.2f}%"

    except (TypeError, ValueError):
        return "N/A"


# ==================================================
# 3. STRUCTURED ASSESSMENT DISPLAY
# ==================================================

def render_assessment_report(report):

    data = parse_assessment_report(report)

    if not data:

        st.warning(
            "Structured report parsing was unavailable. "
            "Displaying the original report instead."
        )

        st.text(report)
        return

    applicant = data.get(
        "APPLICANT-PROVIDED INFORMATION", {}
    )

    document_summary = data.get(
        "DOCUMENT PROCESSING SUMMARY", {}
    )

    documentation = data.get(
        "DOCUMENTATION CHECK", {}
    )

    financial = data.get(
        "FINANCIAL RISK ANALYSIS", {}
    )

    consistency = data.get(
        "CROSS-DOCUMENT CONSISTENCY CHECKS", {}
    )

    extracted_documents = data.get(
        "EXTRACTED DOCUMENT RESULTS", []
    )

    # APPLICANT OVERVIEW

    st.subheader("Applicant Overview")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Applicant",
            applicant.get("Applicant Name", "Not available"),
        )

        st.metric(
            "Age",
            applicant.get("Age", "N/A"),
        )

    with col2:

        st.metric(
            "Monthly Income",
            format_currency(
                applicant.get("Monthly Income")
            ),
        )

        st.metric(
            "Existing Monthly EMI",
            format_currency(
                applicant.get("Existing Monthly EMI")
            ),
        )

    with col3:

        st.metric(
            "Loan Amount Requested",
            format_currency(
                applicant.get("Loan Amount Requested")
            ),
        )

        st.metric(
            "Credit Score Provided",
            applicant.get("Credit Score", "N/A"),
        )

    # DOCUMENT PROCESSING

    st.divider()
    st.subheader("Document Processing")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Documents Submitted",
        document_summary.get("Total Documents Submitted", 0),
    )

    col2.metric(
        "Successful Extractions",
        document_summary.get("Successful Extractions", 0),
    )

    col3.metric(
        "Failed Extractions",
        document_summary.get("Failed Extractions", 0),
    )

    if extracted_documents:

        document_rows = []

        for document in extracted_documents:

            document_rows.append({
                "File": document.get("file_name", "N/A"),
                "Document Type": document.get("document_type", "N/A"),
                "Extraction": document.get("extraction_status", "N/A"),
                "Verification": document.get(
                    "verification_status", "N/A"
                ),
                "Authenticity": document.get(
                    "authenticity_status", "N/A"
                ),
            })

        st.dataframe(
            pd.DataFrame(document_rows),
            use_container_width=True,
            hide_index=True,
        )

        document_discrepancies = []

        for document in extracted_documents:

            for discrepancy in document.get("discrepancies", []):

                document_discrepancies.append({
                    "File": document.get("file_name", "N/A"),
                    "Document Type": document.get(
                        "document_type", "N/A"
                    ),
                    "Discrepancy": discrepancy,
                })

        if document_discrepancies:

            st.markdown("**Document-Level Discrepancies**")

            st.warning(
                f"{len(document_discrepancies)} "
                "document-level discrepancy/discrepancies detected."
            )

            st.dataframe(
                pd.DataFrame(document_discrepancies),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.caption(
                "No document-level discrepancies reported."
            )

    else:

        st.caption("No extracted document details available.")

    # DOCUMENTATION REQUIREMENTS

    st.divider()
    st.subheader("Documentation Requirements")

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("**Submitted document categories**")

        display_list(
            documentation.get(
                "Submitted Mandatory Document Categories", []
            )
        )

        st.markdown("**Missing document categories**")

        missing = documentation.get(
            "Missing Document Categories", []
        )

        if missing:

            st.warning(
                f"{len(missing)} mandatory document "
                "category/categories missing."
            )

        display_list(missing)

    with col2:

        st.markdown("**Insufficient document periods**")

        insufficient = documentation.get(
            "Insufficient Document Periods", []
        )

        if insufficient:

            st.warning(
                "Additional document periods are required."
            )

        display_list(insufficient)

        st.markdown("**Period coverage details**")

        st.write(
            "Salary slip periods:",
            documentation.get("Salary Slip Periods", []),
        )

        st.write(
            "Bank statement periods:",
            documentation.get("Bank Statement Periods", []),
        )

    # CROSS-DOCUMENT VALIDATION

    st.divider()
    st.subheader("Cross-Document Consistency")

    overall_status = consistency.get(
        "Overall Status", "Not available"
    )

    st.write("Overall status:", overall_status)

    checks = consistency.get("Checks", [])

    if checks:

        check_rows = []

        for check in checks:

            details = check.get("details", [])

            check_rows.append({
                "Validation": check.get("check", "N/A"),
                "Status": check.get("status", "N/A"),
                "Details": json.dumps(details, default=str)
                if details else "",
            })

        st.dataframe(
            pd.DataFrame(check_rows),
            use_container_width=True,
            hide_index=True,
        )

    discrepancies = consistency.get("Discrepancies", [])

    st.markdown("**Discrepancies detected**")

    if discrepancies:

        st.warning(
            "One or more discrepancies require review."
        )

        display_list(discrepancies)

    else:

        st.success(
            "No discrepancies reported in completed checks."
        )

    # BANK RECONCILIATION

    st.divider()
    st.subheader("Bank Statement Reconciliation")

    reconciliation = data.get(
        "BANK STATEMENT RECONCILIATION", []
    )

    if reconciliation:

        st.dataframe(
            pd.DataFrame(reconciliation),
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.caption(
            "No bank statement reconciliation results available."
        )

    # FINANCIAL RISK ANALYSIS

    st.divider()
    st.subheader("Financial Risk Analysis")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Monthly Income",
        format_currency(
            financial.get("Monthly Income")
        ),
    )

    col2.metric(
        "Existing EMI",
        format_currency(
            financial.get("Existing Monthly EMI")
        ),
    )

    col3.metric(
        "EMI-to-Income Ratio",
        format_percentage(
            financial.get("EMI-to-Income Ratio (%)")
        ),
    )

    st.write(
        "Credit history review:",
        financial.get("Credit History Review", "Pending"),
    )

    # RISK INDICATORS

    st.divider()
    st.subheader("Risk Indicators")

    risk_indicators = get_report_list(
        data,
        "RISK INDICATORS",
        report,
        fallback_heading="RISK INDICATORS",
    )

    if risk_indicators:

        st.warning(
            f"{len(risk_indicators)} risk indicator(s) identified."
        )

        display_list(risk_indicators)

    else:

        st.caption("No risk indicators reported.")

    # PRELIMINARY RECOMMENDATIONS

    st.divider()
    st.subheader("Preliminary Recommendations")

    recommendations = get_report_list(
        data,
        "PRELIMINARY RECOMMENDATIONS",
        report,
        fallback_heading="PRELIMINARY RECOMMENDATIONS",
    )

    if not recommendations:

        recommendations = get_report_list(
            data,
            "PRELIMINARY RECOMMENDATIONS",
            report,
            fallback_heading="PRELIMINARY RECOMMENDATION",
        )

    display_list(recommendations)

    # PENDING VERIFICATION

    st.divider()
    st.subheader("Pending Independent Verification")

    pending = data.get("PENDING VERIFICATION", {})

    if pending:

        pending_rows = [
            {
                "Verification Item": key.replace(
                    "_", " "
                ).title(),
                "Status": value,
            }
            for key, value in pending.items()
        ]

        st.dataframe(
            pd.DataFrame(pending_rows),
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.caption(
            "No pending verification details available."
        )

    st.info(
        "This is a preliminary assessment. "
        "Document extraction does not establish authenticity. "
        "Credit history, employment, income and other details "
        "require independent verification. "
        "The authorized loan officer must make the final "
        "lending decision."
    )

    with st.expander("View Original Assessment Report"):

        st.text(report)


# ==================================================
# 4. NAVIGATION
# ==================================================

page = st.sidebar.radio(
    "Navigation",
    [
        "New Assessment",
        "Review History",
        "Technical Logs",
    ],
)


# ==================================================
# 5. NEW ASSESSMENT
# ==================================================

if page == "New Assessment":

    st.header("New Loan Application")

    st.subheader("Applicant Information")

    col1, col2 = st.columns(2)

    with col1:

        applicant_name = st.text_input(
            "Applicant Name",
            value="",
        )

        age = st.number_input(
            "Age",
            min_value=18,
            max_value=100,
            value=30,
        )

        employment_type = st.selectbox(
            "Employment Type",
            ["Salaried", "Self-employed"],
        )

        monthly_income = st.number_input(
            "Monthly Income (₹)",
            min_value=0,
            value=65000,
            step=1000,
        )

    with col2:

        existing_monthly_emi = st.number_input(
            "Existing Monthly EMI (₹)",
            min_value=0,
            value=15000,
            step=1000,
        )

        loan_amount_requested = st.number_input(
            "Loan Amount Requested (₹)",
            min_value=0,
            value=800000,
            step=10000,
        )

        credit_score = st.number_input(
            "Credit Score (Applicant Provided)",
            min_value=0,
            max_value=1000,
            value=750,
        )

    st.divider()

    st.subheader("Applicant Documents")

    uploaded_files = st.file_uploader(
        "Upload PDF documents",
        type=["pdf"],
        accept_multiple_files=True,
    )

    if uploaded_files:

        st.write("Documents selected:")

        for uploaded_file in uploaded_files:

            st.write(f"📄 {uploaded_file.name}")

    st.divider()

    if st.button(
        "Run Loan Assessment",
        type="primary",
        use_container_width=True,
    ):

        if not applicant_name.strip():

            st.error("Please enter the applicant name.")

        elif not uploaded_files:

            st.error("Please upload applicant documents.")

        else:

            application = {
                "applicant_name": applicant_name.strip(),
                "age": int(age),
                "employment_type": employment_type,
                "monthly_income": float(monthly_income),
                "existing_monthly_emi": float(
                    existing_monthly_emi
                ),
                "loan_amount_requested": float(
                    loan_amount_requested
                ),
                "credit_score": int(credit_score),
            }

            try:

                with st.spinner(
                    "Processing documents and assessing application..."
                ):

                    with tempfile.TemporaryDirectory() as temp_dir:

                        document_paths = []

                        for uploaded_file in uploaded_files:

                            safe_name = Path(
                                uploaded_file.name
                            ).name

                            file_path = Path(temp_dir) / safe_name

                            file_path.write_bytes(
                                uploaded_file.getvalue()
                            )

                            document_paths.append(
                                str(file_path)
                            )

                        assessment = evaluate_loan_application(
                            application,
                            document_paths,
                        )

                assessment_id = save_assessment(
                    application,
                    assessment,
                )

                st.session_state["assessment_result"] = assessment
                st.session_state["assessment_application"] = application
                st.session_state["assessment_id"] = assessment_id

                st.success(
                    "Assessment completed and saved successfully."
                )

                st.write("Assessment ID:", assessment_id)

                render_assessment_report(assessment)

                st.download_button(
                    "Download Assessment Report",
                    data=assessment,
                    file_name=f"assessment_{assessment_id}.txt",
                    mime="text/plain",
                )

            except Exception as error:

                st.error(f"Assessment failed: {error}")


# ==================================================
# 6. REVIEW HISTORY
# ==================================================

elif page == "Review History":

    st.header("Review History")

    records = get_all_assessments()

    if not records:

        st.info("No previous assessments are available.")

    else:

        st.metric(
            "Total Assessments",
            len(records),
        )

        st.divider()

        st.subheader("Saved Applications")

        for record in records:

            assessment_id = record["assessment_id"]

            with st.expander(
                f"{record['applicant_name']} | "
                f"{record['assessment_date']} | "
                f"{record['review_status']}"
            ):

                st.write(
                    "**Assessment ID:**",
                    assessment_id,
                )

                st.write(
                    "**Applicant:**",
                    record["applicant_name"],
                )

                st.write(
                    "**Assessment Date:**",
                    record["assessment_date"],
                )

                st.write(
                    "**Review Status:**",
                    record["review_status"],
                )

                st.subheader("Assessment Details")

                render_assessment_report(
                    record["assessment_report"]
                )

                st.divider()

                # REVIEWER WORKFLOW

                st.subheader("Reviewer Update")

                status_options = [
                    "Pending",
                    "In Review",
                    "Reviewed",
                ]

                current_status = record["review_status"]

                selected_status = st.selectbox(
                    "Review Status",
                    status_options,
                    index=status_options.index(current_status),
                    key=f"status_{assessment_id}",
                )

                comments = st.text_area(
                    "Reviewer Comments",
                    value=record["reviewer_comments"] or "",
                    key=f"comments_{assessment_id}",
                )

                if st.button(
                    "Save Review",
                    key=f"save_{assessment_id}",
                ):

                    try:

                        update_review(
                            assessment_id,
                            selected_status,
                            comments,
                        )

                        st.success(
                            "Reviewer update saved successfully."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Unable to save review: {error}"
                        )

                st.divider()

                # LOAN OFFICER DECISION WORKFLOW

                st.subheader("Final Loan Officer Decision")

                if record["review_status"] != "Reviewed":

                    st.warning(
                        "The assessment must reach Reviewed status "
                        "before recording a final loan-officer decision."
                    )

                else:

                    st.info(
                        "The following section is reserved for "
                        "authorized loan officers. The final decision "
                        "must be based on independently verified evidence."
                    )

                    with st.form(
                        key=f"decision_form_{assessment_id}"
                    ):

                        officer_name = st.text_input(
                            "Loan Officer Name",
                            key=f"officer_{assessment_id}",
                        )

                        decision_status = st.selectbox(
                            "Loan Officer Decision",
                            [
                                "More Information Required",
                                "Approved",
                                "Rejected",
                            ],
                            key=f"decision_{assessment_id}",
                        )

                        decision_comments = st.text_area(
                            "Decision Comments",
                            key=f"decision_comments_{assessment_id}",
                        )

                        justification = st.text_area(
                            "Justification / Exception Details",
                            help=(
                                "Explain any decision made despite "
                                "outstanding checks or exceptions."
                            ),
                            key=f"justification_{assessment_id}",
                        )

                        approved_amount = None
                        interest_rate = None
                        tenure_months = None

                        if decision_status == "Approved":

                            st.markdown(
                                "**Approved Loan Terms**"
                            )

                            approved_amount = st.number_input(
                                "Approved Loan Amount (₹)",
                                min_value=1,
                                value=100000,
                                step=10000,
                                key=f"amount_{assessment_id}",
                            )

                            interest_rate = st.number_input(
                                "Annual Interest Rate (%)",
                                min_value=0.0,
                                max_value=100.0,
                                value=10.0,
                                step=0.25,
                                key=f"rate_{assessment_id}",
                            )

                            tenure_months = st.number_input(
                                "Loan Tenure (Months)",
                                min_value=1,
                                max_value=360,
                                value=60,
                                key=f"tenure_{assessment_id}",
                            )

                        verification_attested = st.checkbox(
                            "I confirm that required independent "
                            "verification has been completed and "
                            "supporting evidence has been reviewed.",
                            key=f"verified_{assessment_id}",
                        )

                        submitted = st.form_submit_button(
                            "Save Loan Officer Decision",
                            type="primary",
                        )

                        if submitted:

                            try:

                                save_loan_officer_decision(
                                    assessment_id=assessment_id,
                                    officer_name=officer_name,
                                    decision_status=decision_status,
                                    decision_comments=decision_comments,
                                    approved_amount=approved_amount,
                                    interest_rate=interest_rate,
                                    tenure_months=tenure_months,
                                    verification_attested=verification_attested,
                                    justification=justification,
                                )

                                st.success(
                                    "Loan officer decision saved successfully."
                                )

                                st.rerun()

                            except Exception as error:

                                st.error(
                                    f"Unable to save decision: {error}"
                                )

                # DECISION HISTORY

                st.divider()

                st.subheader("Previous Loan Officer Decisions")

                decisions = get_loan_officer_decisions(
                    assessment_id
                )

                if decisions:

                    for decision in decisions:

                        st.markdown(
                            f"**Decision: {decision['decision_status']}**"
                        )

                        st.write(
                            "Loan Officer:",
                            decision["officer_name"],
                        )

                        st.write(
                            "Decision Date:",
                            decision["decision_date"],
                        )

                        st.write(
                            "Comments:",
                            decision["decision_comments"],
                        )

                        if decision["decision_status"] == "Approved":

                            st.write(
                                "Approved Amount:",
                                format_currency(
                                    decision["approved_amount"]
                                ),
                            )

                            st.write(
                                "Interest Rate:",
                                f"{decision['interest_rate']}%",
                            )

                            st.write(
                                "Tenure:",
                                f"{decision['tenure_months']} months",
                            )

                        if decision["justification"]:

                            st.write(
                                "Justification:",
                                decision["justification"],
                            )

                        st.write(
                            "Independent Verification Attested:",
                            "Yes" if decision["verification_attested"] else "No",
                        )

                        st.divider()

                else:

                    st.caption(
                        "No loan-officer decision has been recorded."
                    )


# ==================================================
# 7. TECHNICAL LOGS
# ==================================================

elif page == "Technical Logs":

    st.header("Technical Information")

    st.caption(
        "Developer-facing information. "
        "These details are separate from the reviewer dashboard."
    )

    st.info(
        "Agent execution messages and Python print statements "
        "are currently available in the VS Code terminal."
    )

    if "assessment_id" in st.session_state:

        st.write(
            "Latest Assessment ID:",
            st.session_state["assessment_id"],
        )

    if "assessment_result" in st.session_state:

        with st.expander("Latest Assessment Debug Output"):

            st.text(
                st.session_state["assessment_result"]
            )

    else:

        st.info("No assessment is available in this session.")


# ==================================================
# 8. FOOTER
# ==================================================

st.divider()

st.caption(
    "Loan Application Risk Assistant | "
    "Preliminary assessment only | "
    "Final decision by authorized loan officer"
)