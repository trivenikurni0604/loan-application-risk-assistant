
import re
import calendar
from pathlib import Path
from datetime import datetime, date

from src.utils.document_processor import extract_text_from_pdf


# --------------------------------------------------
# 1. Common Helpers
# --------------------------------------------------

def normalize_name(value):
    """Normalize names for comparison."""

    if not value:
        return None

    return re.sub(
        r"\s+",
        " ",
        str(value).strip().casefold()
    )


def parse_month(value):
    """Convert a month label such as November 2026 into a date."""

    if not value:
        return None

    value = str(value).strip()

    formats = [
        "%B %Y",
        "%b %Y",
        "%m/%Y",
        "%m-%Y"
    ]

    for fmt in formats:
        try:
            parsed = datetime.strptime(value, fmt)
            return date(parsed.year, parsed.month, 1)
        except ValueError:
            continue

    return None


def parse_statement_dates(value):
    """
    Extract start and end dates from a statement period.

    Supports formats such as:
    01 November 2026 – 30 November 2026
    01-Nov-2026 - 30-Nov-2026
    """

    if not value:
        return None, None

    value = str(value).strip()
    value = value.replace("–", "-").replace("—", "-")

    parts = re.split(r"\s+-\s+", value, maxsplit=1)

    if len(parts) != 2:
        return None, None

    date_formats = [
        "%d %B %Y",
        "%d %b %Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d/%m/%Y",
        "%Y-%m-%d"
    ]

    parsed_dates = []

    for part in parts:
        parsed = None

        for fmt in date_formats:
            try:
                parsed = datetime.strptime(
                    part.strip(), fmt
                ).date()
                break
            except ValueError:
                continue

        if parsed is None:
            return None, None

        parsed_dates.append(parsed)

    if parsed_dates[0] > parsed_dates[1]:
        return None, None

    return parsed_dates[0], parsed_dates[1]


def months_between(start_date, end_date):
    """Return all calendar months touched by a date range."""

    months = []

    year = start_date.year
    month = start_date.month

    while (year, month) <= (
        end_date.year,
        end_date.month
    ):

        months.append(date(year, month, 1))

        if month == 12:
            year += 1
            month = 1
        else:
            month += 1

    return months


def are_months_consecutive(months):
    """Check whether month values form a consecutive sequence."""

    if not months:
        return False

    ordered = sorted(set(months))

    if len(ordered) != len(months):
        return False

    for previous, current in zip(
        ordered,
        ordered[1:]
    ):

        expected_year = previous.year
        expected_month = previous.month + 1

        if expected_month == 13:
            expected_month = 1
            expected_year += 1

        if (
            current.year != expected_year
            or current.month != expected_month
        ):
            return False

    return True


# --------------------------------------------------
# 2. Identify Document Type
# --------------------------------------------------

def identify_document_type(text: str) -> str:

    normalized_text = text.lower()

    if "employment certificate" in normalized_text:
        return "Employment Certificate"

    if "salary slip" in normalized_text or "payslip" in normalized_text:
        return "Salary Slip"

    if (
        "bank statement" in normalized_text
        or "account statement" in normalized_text
    ):
        return "Bank Statement"

    if (
        "address proof" in normalized_text
        or "utility bill" in normalized_text
    ):
        return "Address Proof"

    if any(term in normalized_text for term in [
        "aadhaar",
        "aadhar",
        "passport",
        "voter id",
        "government identity proof",
        "identity proof"
    ]):
        return "Identity Proof"

    return "Unknown Document"


# --------------------------------------------------
# 3. Extract Document Fields
# --------------------------------------------------

def extract_document_fields(
    text: str,
    document_type: str
) -> dict:

    def extract(pattern):

        match = re.search(
            pattern,
            text,
            re.IGNORECASE | re.MULTILINE
        )

        return match.group(1).strip() if match else None

    def extract_amount(pattern):

        value = extract(pattern)

        return (
            int(value.replace(",", ""))
            if value else None
        )

    if document_type == "Employment Certificate":

        return {
            "employee_name": extract(
                r"Employee Name\s*:\s*(.+)"
            ),
            "company": extract(
                r"Company\s*:\s*(.+)"
            ),
            "employment_type": extract(
                r"Employment Type\s*:\s*(.+)"
            ),
            "designation": extract(
                r"Designation\s*:\s*(.+)"
            ),
            "date_of_joining": extract(
                r"Date of Joining\s*:\s*(.+)"
            ),
            "monthly_salary": extract_amount(
                r"Monthly Salary\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            )
        }

    elif document_type == "Salary Slip":

        return {
            "employee_name": extract(
                r"Employee Name\s*:\s*(.+)"
            ),
            "employee_id": extract(
                r"Employee ID\s*:\s*(.+)"
            ),
            "designation": extract(
                r"Designation\s*:\s*(.+)"
            ),
            "basic_salary": extract_amount(
                r"Basic Salary\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            ),
            "hra": extract_amount(
                r"HRA\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            ),
            "other_allowances": extract_amount(
                r"Other Allowances\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            ),
            "gross_salary": extract_amount(
                r"Gross Salary\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            ),
            "deductions": extract_amount(
                r"Deductions\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            ),
            "net_salary": extract_amount(
                r"Net Salary\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            ),
            "pay_period": extract(
                r"Pay Period\s*:\s*(.+)"
            )
        }

    elif document_type == "Bank Statement":

        fields = {
            "account_holder": extract(
                r"Account Holder\s*:\s*(.+)"
            ),
            "account_number": extract(
                r"Account Number\s*:\s*(.+)"
            ),
            "statement_period": extract(
                r"Statement Period\s*:\s*(.+)"
            ),
            "opening_balance": extract_amount(
                r"Opening Balance\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            ),
            "closing_balance": extract_amount(
                r"Closing Balance\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)"
            )
        }

        transaction_pattern = (
            r"(\d{2}-[A-Za-z]{3}-\d{4})\s+"
            r"(.+?)\s+"
            r"([\d,]+)\s+"
            r"([\d,]+)\s+"
            r"([\d,]+)"
        )

        transactions = []

        for match in re.finditer(
            transaction_pattern,
            text,
            re.IGNORECASE
        ):

            transaction_date, description, credit, debit, balance = (
                match.groups()
            )

            transactions.append({
                "date": transaction_date,
                "description": description.strip(),
                "credit": int(credit.replace(",", "")),
                "debit": int(debit.replace(",", "")),
                "balance": int(balance.replace(",", ""))
            })

        fields["transactions"] = transactions

        fields["total_salary_credits"] = sum(
            transaction["credit"]
            for transaction in transactions
            if "salary" in transaction["description"].lower()
        )

        fields["total_emi_debits"] = sum(
            transaction["debit"]
            for transaction in transactions
            if "emi" in transaction["description"].lower()
        )

        return fields

    elif document_type == "Identity Proof":

        return {
            "document_holder_name": extract(
                r"(?:Applicant\s+)?Name\s*:\s*(.+)"
            ),
            "document_type": extract(
                r"Document Type\s*:\s*(.+)"
            ),
            "id_number": extract(
                r"(?:ID Number|Aadhaar Number|Passport Number|"
                r"Document Number)\s*:\s*(.+)"
            ),
            "date_of_birth": extract(
                r"Date of Birth\s*:\s*(.+)"
            )
        }

    elif document_type == "Address Proof":

        return {
            "document_holder_name": extract(
                r"(?:Applicant\s+)?Name\s*:\s*(.+)"
            ),
            "document_type": extract(
                r"Document Type\s*:\s*(.+)"
            ),
            "address": extract(
                r"Address\s*:\s*(.+)"
            ),
            "bill_date": extract(
                r"Bill Date\s*:\s*(.+)"
            )
        }

    return {}


# --------------------------------------------------
# 4. Identify Missing Fields
# --------------------------------------------------

def identify_missing_fields(
    document_type: str,
    extracted_fields: dict
) -> list:

    required_fields = {

        "Employment Certificate": [
            "employee_name",
            "company",
            "employment_type",
            "monthly_salary"
        ],

        "Salary Slip": [
            "employee_name",
            "employee_id",
            "gross_salary",
            "net_salary",
            "pay_period"
        ],

        "Bank Statement": [
            "account_holder",
            "statement_period",
            "opening_balance",
            "closing_balance",
            "transactions"
        ],

        "Identity Proof": [
            "document_holder_name",
            "document_type",
            "id_number"
        ],

        "Address Proof": [
            "document_holder_name",
            "document_type",
            "address",
            "bill_date"
        ]
    }

    expected_fields = required_fields.get(document_type, [])

    return [
        field
        for field in expected_fields
        if (
            extracted_fields.get(field) is None
            or extracted_fields.get(field) == ""
            or (
                field == "transactions"
                and not extracted_fields.get(field)
            )
        )
    ]


# --------------------------------------------------
# 5. Compare With Loan Application
# --------------------------------------------------

def compare_with_application(
    extracted_fields: dict,
    application: dict,
    document_type: str
) -> list:

    discrepancies = []

    applicant_name = application.get("applicant_name")

    document_name = (
        extracted_fields.get("employee_name")
        or extracted_fields.get("account_holder")
        or extracted_fields.get("document_holder_name")
    )

    if applicant_name and document_name:

        if normalize_name(applicant_name) != normalize_name(document_name):

            discrepancies.append(
                "Applicant name does not match the submitted document."
            )

    applicant_income = application.get("monthly_income")

    if document_type == "Employment Certificate":
        document_salary = extracted_fields.get("monthly_salary")

    elif document_type == "Salary Slip":
        document_salary = extracted_fields.get("gross_salary")

    else:
        document_salary = None

    if applicant_income is not None and document_salary is not None:

        try:
            if float(applicant_income) != float(document_salary):
                discrepancies.append(
                    "Applicant monthly income does not match the document salary."
                )
        except (ValueError, TypeError):
            discrepancies.append(
                "Income comparison could not be completed due to invalid values."
            )

    return discrepancies


# --------------------------------------------------
# 6. Bank Statement Reconciliation
# --------------------------------------------------

def reconcile_bank_statement(fields: dict) -> dict:

    opening = fields.get("opening_balance")
    closing = fields.get("closing_balance")
    transactions = fields.get("transactions", [])

    if opening is None or closing is None or not transactions:

        return {
            "status": "Unable to assess",
            "calculated_closing_balance": None,
            "reported_closing_balance": closing,
            "difference": None
        }

    total_credits = sum(
        item["credit"] for item in transactions
    )

    total_debits = sum(
        item["debit"] for item in transactions
    )

    calculated_closing = opening + total_credits - total_debits

    difference = closing - calculated_closing

    return {
        "status": (
            "Reconciled"
            if difference == 0
            else "Balance discrepancy detected"
        ),
        "opening_balance": opening,
        "total_credits": total_credits,
        "total_debits": total_debits,
        "calculated_closing_balance": calculated_closing,
        "reported_closing_balance": closing,
        "difference": difference
    }


# --------------------------------------------------
# 7. Verify Individual Document
# --------------------------------------------------

def verify_document(
    file_path: str,
    application: dict
) -> dict:

    print("\n[Document Agent] Processing:", Path(file_path).name)

    try:

        extraction_result = extract_text_from_pdf(file_path)

        extracted_text = extraction_result.get(
            "extracted_text", ""
        )

        if not extracted_text.strip():

            return {
                "file_name": extraction_result.get("file_name"),
                "document_type": "Unknown Document",
                "total_pages": extraction_result.get("total_pages"),
                "extraction_status": extraction_result.get(
                    "extraction_status"
                ),
                "extracted_fields": {},
                "missing_fields": [],
                "discrepancies": [],
                "verification_status": "Manual review required",
                "authenticity_status": "Not independently verified"
            }

        document_type = identify_document_type(extracted_text)

        extracted_fields = extract_document_fields(
            extracted_text,
            document_type
        )

        missing_fields = identify_missing_fields(
            document_type,
            extracted_fields
        )

        discrepancies = compare_with_application(
            extracted_fields,
            application,
            document_type
        )

        reconciliation = None

        if document_type == "Bank Statement":

            reconciliation = reconcile_bank_statement(
                extracted_fields
            )

            if reconciliation["status"] == "Balance discrepancy detected":

                discrepancies.append(
                    "Bank statement opening balance, transactions "
                    "and closing balance do not reconcile."
                )

        if document_type == "Unknown Document":
            verification_status = "Manual review required"

        elif discrepancies:
            verification_status = "Discrepancy detected"

        elif missing_fields:
            verification_status = "Incomplete document information"

        else:
            verification_status = (
                "Content checks passed; authenticity unverified"
            )

        result = {
            "file_name": extraction_result.get("file_name"),
            "document_type": document_type,
            "total_pages": extraction_result.get("total_pages"),
            "extraction_status": extraction_result.get(
                "extraction_status"
            ),
            "extracted_fields": extracted_fields,
            "missing_fields": missing_fields,
            "discrepancies": discrepancies,
            "verification_status": verification_status,
            "authenticity_status": "Not independently verified"
        }

        if reconciliation is not None:
            result["bank_reconciliation"] = reconciliation

        return result

    except Exception as error:

        return {
            "file_name": Path(file_path).name,
            "document_type": "Unknown Document",
            "total_pages": None,
            "extraction_status": "Failed",
            "extracted_fields": {},
            "missing_fields": [],
            "discrepancies": [],
            "verification_status": "Manual review required",
            "authenticity_status": "Not independently verified",
            "error": str(error)
        }


# --------------------------------------------------
# 8. Cross-Document Validation
# --------------------------------------------------

def validate_cross_document_consistency(
    document_results: list,
    application: dict
) -> dict:

    discrepancies = []
    checks = []

    successful_documents = [
        result for result in document_results
        if result.get("extraction_status") == "Success"
    ]

    # 1. Compare names across all available documents

    name_entries = []

    for result in successful_documents:

        fields = result.get("extracted_fields", {})

        name = (
            fields.get("employee_name")
            or fields.get("account_holder")
            or fields.get("document_holder_name")
        )

        if name:
            name_entries.append({
                "file_name": result.get("file_name"),
                "name": name
            })

    normalized_names = {
        normalize_name(item["name"])
        for item in name_entries
    }

    if len(normalized_names) > 1:

        discrepancies.append(
            "Applicant names are inconsistent across submitted documents."
        )

        checks.append({
            "check": "Cross-document name consistency",
            "status": "Discrepancy detected",
            "details": name_entries
        })

    elif name_entries:

        checks.append({
            "check": "Cross-document name consistency",
            "status": "Consistent",
            "details": name_entries
        })

    else:

        checks.append({
            "check": "Cross-document name consistency",
            "status": "Unable to assess",
            "details": []
        })

    # 2. Compare employment certificate salary and salary slip gross salary

    employment_salaries = []
    salary_slip_salaries = []

    for result in successful_documents:

        fields = result.get("extracted_fields", {})

        if result.get("document_type") == "Employment Certificate":

            salary = fields.get("monthly_salary")

            if salary is not None:
                employment_salaries.append(float(salary))

        elif result.get("document_type") == "Salary Slip":

            salary = fields.get("gross_salary")

            if salary is not None:
                salary_slip_salaries.append(float(salary))

    if employment_salaries and salary_slip_salaries:

        if any(
            salary != employment_salaries[0]
            for salary in employment_salaries
        ) or any(
            salary != salary_slip_salaries[0]
            for salary in salary_slip_salaries
        ) or employment_salaries[0] != salary_slip_salaries[0]:

            discrepancies.append(
                "Employment certificate salary and salary slip "
                "gross salary are inconsistent."
            )

            salary_status = "Discrepancy detected"

        else:
            salary_status = "Consistent"

        checks.append({
            "check": "Employment salary versus salary slip gross salary",
            "status": salary_status,
            "employment_certificate_salaries": employment_salaries,
            "salary_slip_gross_salaries": salary_slip_salaries
        })

    else:

        checks.append({
            "check": "Employment salary versus salary slip gross salary",
            "status": "Insufficient documents for comparison"
        })

    # 3. Compare applicant-provided income with extracted salary

    applicant_income = application.get("monthly_income")

    extracted_salaries = (
        employment_salaries + salary_slip_salaries
    )

    if applicant_income is not None and extracted_salaries:

        try:

            applicant_income_value = float(applicant_income)

            if any(
                salary != applicant_income_value
                for salary in extracted_salaries
            ):

                discrepancies.append(
                    "Applicant-provided monthly income does not "
                    "match one or more extracted gross salary values."
                )

                income_status = "Discrepancy detected"

            else:
                income_status = "Consistent"

        except (ValueError, TypeError):

            income_status = "Unable to assess"

        checks.append({
            "check": "Applicant-provided income versus extracted salary",
            "status": income_status,
            "applicant_monthly_income": applicant_income,
            "extracted_gross_salaries": extracted_salaries
        })

    else:

        checks.append({
            "check": "Applicant-provided income versus extracted salary",
            "status": "Insufficient information for comparison"
        })

    # 4. Compare bank salary credits with salary slip net salary

    salary_net_values = []

    for result in successful_documents:

        if result.get("document_type") == "Salary Slip":

            net_salary = result.get(
                "extracted_fields", {}
            ).get("net_salary")

            if net_salary is not None:
                salary_net_values.append(float(net_salary))

    bank_salary_credits = []

    for result in successful_documents:

        if result.get("document_type") == "Bank Statement":

            credit = result.get(
                "extracted_fields", {}
            ).get("total_salary_credits")

            if credit is not None:
                bank_salary_credits.append(float(credit))

    if salary_net_values and bank_salary_credits:

        if any(
            credit not in salary_net_values
            for credit in bank_salary_credits
        ):

            salary_credit_status = (
                "Difference detected; manual review required"
            )

            discrepancies.append(
                "Bank statement salary credits do not match "
                "the available salary slip net salary values."
            )

        else:
            salary_credit_status = "Consistent"

        checks.append({
            "check": "Bank salary credits versus salary slip net salary",
            "status": salary_credit_status,
            "salary_slip_net_values": salary_net_values,
            "bank_salary_credits": bank_salary_credits
        })

    else:

        checks.append({
            "check": "Bank salary credits versus salary slip net salary",
            "status": "Insufficient information for comparison"
        })

    return {
        "overall_status": (
            "Discrepancies detected"
            if discrepancies
            else "No discrepancies detected in completed checks"
        ),
        "checks": checks,
        "discrepancies": discrepancies
    }


# --------------------------------------------------
# 9. Process Salary Slip Period Coverage
# --------------------------------------------------

def analyze_salary_slip_periods(document_results: list) -> dict:

    periods = []

    for result in document_results:

        if (
            result.get("extraction_status") != "Success"
            or result.get("document_type") != "Salary Slip"
        ):
            continue

        period = result.get(
            "extracted_fields", {}
        ).get("pay_period")

        parsed = parse_month(period)

        if parsed:
            periods.append(parsed)

    unique_periods = sorted(set(periods))

    sufficient = (
        len(unique_periods) >= 3
        and are_months_consecutive(unique_periods)
    )

    return {
        "periods_found": [
            period.strftime("%B %Y")
            for period in unique_periods
        ],
        "period_count": len(unique_periods),
        "consecutive_periods": (
            are_months_consecutive(unique_periods)
            if unique_periods else False
        ),
        "requirement_status": (
            "Three or more consecutive pay periods detected"
            if sufficient
            else "Requires additional documents or period review"
        )
    }


# --------------------------------------------------
# 10. Process Bank Statement Coverage
# --------------------------------------------------

def analyze_bank_statement_periods(document_results: list) -> dict:

    covered_months = set()
    unparsed_periods = []

    for result in document_results:

        if (
            result.get("extraction_status") != "Success"
            or result.get("document_type") != "Bank Statement"
        ):
            continue

        period = result.get(
            "extracted_fields", {}
        ).get("statement_period")

        start_date, end_date = parse_statement_dates(period)

        if start_date is None or end_date is None:

            unparsed_periods.append(period)
            continue

        for month in months_between(start_date, end_date):
            covered_months.add(month)

    ordered_months = sorted(covered_months)

    sufficient = (
        len(ordered_months) >= 6
        and are_months_consecutive(ordered_months)
        and not unparsed_periods
    )

    return {
        "periods_found": [
            month.strftime("%B %Y")
            for month in ordered_months
        ],
        "covered_month_count": len(ordered_months),
        "consecutive_months": (
            are_months_consecutive(ordered_months)
            if ordered_months else False
        ),
        "unparsed_periods": unparsed_periods,
        "requirement_status": (
            "Six or more consecutive calendar months covered"
            if sufficient
            else "Requires additional documents or period review"
        )
    }


# --------------------------------------------------
# 11. Main Document Verification Agent
# --------------------------------------------------

def process_application_documents(
    application: dict,
    document_paths: list
) -> dict:

    document_results = []

    for file_path in document_paths:

        result = verify_document(
            file_path,
            application
        )

        document_results.append(result)

    successful_extractions = sum(
        1 for result in document_results
        if result.get("extraction_status") == "Success"
    )

    document_types_found = list(dict.fromkeys(
        result["document_type"]
        for result in document_results
        if result["document_type"] != "Unknown Document"
    ))

    required_document_types = [
        "Employment Certificate",
        "Salary Slip",
        "Bank Statement",
        "Identity Proof",
        "Address Proof"
    ]

    missing_document_types = [
        document_type
        for document_type in required_document_types
        if document_type not in document_types_found
    ]

    documents_requiring_review = [
        result["file_name"]
        for result in document_results
        if result.get("verification_status") !=
        "Content checks passed; authenticity unverified"
    ]

    # Analyze salary slip coverage

    salary_analysis = analyze_salary_slip_periods(
        document_results
    )

    # Analyze bank statement coverage

    bank_analysis = analyze_bank_statement_periods(
        document_results
    )

    # Run cross-document checks

    cross_document_checks = validate_cross_document_consistency(
        document_results,
        application
    )

    return {
        "applicant_name": application.get("applicant_name"),

        "total_documents_submitted": len(document_paths),

        "successful_extractions": successful_extractions,

        "failed_extractions": (
            len(document_paths) - successful_extractions
        ),

        "document_types_found": document_types_found,

        "missing_document_types": missing_document_types,

        "documents_requiring_review": documents_requiring_review,

        "salary_slip_periods_found":
            salary_analysis["periods_found"],

        "salary_slip_period_count":
            salary_analysis["period_count"],

        "salary_slip_consecutive_periods":
            salary_analysis["consecutive_periods"],

        "salary_slip_requirement_status":
            salary_analysis["requirement_status"],

        "bank_statement_periods_found":
            bank_analysis["periods_found"],

        "bank_statement_period_count":
            bank_analysis["covered_month_count"],

        "bank_statement_consecutive_months":
            bank_analysis["consecutive_months"],

        "bank_statement_unparsed_periods":
            bank_analysis["unparsed_periods"],

        "bank_statement_requirement_status":
            bank_analysis["requirement_status"],

        "cross_document_checks": cross_document_checks,

        "document_results": document_results,

        "authenticity_status": (
            "Documents have not been independently authenticated."
        )
    }


# --------------------------------------------------
# 12. Test Complete Application Document Processing
# --------------------------------------------------

if __name__ == "__main__":

    BASE_DIR = Path(__file__).resolve().parents[2]

    APPLICATION_DIR = BASE_DIR / "data" / "applications"

    sample_application = {
        "applicant_name": "Applicant A",
        "monthly_income": 65000
    }

    document_paths = [
        str(APPLICATION_DIR / "employment_certificate.pdf"),
        str(APPLICATION_DIR / "salary_slip.pdf"),
        str(APPLICATION_DIR / "bank_statement.pdf"),
        str(APPLICATION_DIR / "identity_proof.pdf"),
        str(APPLICATION_DIR / "address_proof.pdf")
    ]

    result = process_application_documents(
        sample_application,
        document_paths
    )

    print("\n========== CONSOLIDATED DOCUMENT REPORT ==========")

    print("\nApplicant:", result["applicant_name"])

    print(
        "\nTotal documents submitted:",
        result["total_documents_submitted"]
    )

    print(
        "\nSuccessful extractions:",
        result["successful_extractions"]
    )

    print(
        "\nFailed extractions:",
        result["failed_extractions"]
    )

    print(
        "\nDocument types found:",
        result["document_types_found"]
    )

    print(
        "\nMissing document types:",
        result["missing_document_types"]
    )

    print(
        "\nDocuments requiring review:",
        result["documents_requiring_review"]
    )

    print(
        "\nSalary slip analysis:",
        result["salary_slip_requirement_status"]
    )

    print(
        "\nSalary slip periods:",
        result["salary_slip_periods_found"]
    )

    print(
        "\nBank statement analysis:",
        result["bank_statement_requirement_status"]
    )

    print(
        "\nBank statement months:",
        result["bank_statement_periods_found"]
    )

    print(
        "\nCross-document checks:",
        result["cross_document_checks"]
    )

    print(
        "\nAuthenticity:",
        result["authenticity_status"]
    )

    print("\n========== INDIVIDUAL DOCUMENT RESULTS ==========")

    for document in result["document_results"]:

        print("\nFile:", document["file_name"])
        print("Type:", document["document_type"])
        print("Extraction:", document["extraction_status"])
        print("Status:", document["verification_status"])
        print("Missing fields:", document["missing_fields"])
        print("Discrepancies:", document["discrepancies"])

        if document.get("bank_reconciliation"):
            print(
                "Bank reconciliation:",
                document["bank_reconciliation"]
            )

        if document.get("error"):
            print("Error:", document["error"])

    print("\n=================================================")
