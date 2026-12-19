
import json
import unittest

from src.agents.loan_agent import validate_application, assess_risk
from src.agents.document_agent import (
    identify_document_type,
    extract_document_fields,
    identify_missing_fields,
    compare_with_application,
    reconcile_bank_statement,
    parse_month,
    parse_statement_dates,
    months_between,
    are_months_consecutive,
)


class TestLoanApplicationValidation(unittest.TestCase):

    def setUp(self):
        self.application = {
            "applicant_name": "Applicant A",
            "age": 30,
            "employment_type": "Salaried",
            "monthly_income": 65000,
            "existing_monthly_emi": 15000,
            "loan_amount_requested": 800000,
            "credit_score": 750,
        }

    def test_valid_applicant_meets_age_requirement(self):
        result = validate_application(self.application)

        self.assertEqual(
            result["age_eligibility"],
            "Meets minimum age requirement"
        )

    def test_applicant_below_minimum_age(self):
        application = self.application.copy()
        application["age"] = 20

        result = validate_application(application)

        self.assertEqual(
            result["age_eligibility"],
            "Does not meet minimum age requirement"
        )

    def test_emi_to_income_ratio(self):
        result = validate_application(self.application)

        self.assertEqual(
            result["emi_to_income_ratio_percentage"],
            23.08
        )

    def test_missing_application_field(self):
        application = self.application.copy()
        application["credit_score"] = None

        result = validate_application(application)

        self.assertIn(
            "credit_score",
            result["missing_application_fields"]
        )

    def test_missing_mandatory_documents(self):
        result = validate_application(
            self.application,
            {"document_results": []}
        )

        self.assertIn(
            "Identity proof",
            result["missing_document_categories"]
        )

        self.assertIn(
            "Address proof",
            result["missing_document_categories"]
        )

    def test_insufficient_document_periods(self):
        document_assessment = {
            "document_results": [],
            "salary_slip_periods_found": ["November 2026"],
            "salary_slip_period_count": 1,
            "salary_slip_requirement_status":
                "Requires additional documents or period review",
            "bank_statement_periods_found": ["November 2026"],
            "bank_statement_period_count": 1,
            "bank_statement_requirement_status":
                "Requires additional documents or period review",
        }

        result = validate_application(
            self.application,
            document_assessment
        )

        self.assertIn(
            "Latest three months salary slips",
            result["insufficient_document_periods"]
        )

        self.assertIn(
            "Latest six months bank statements",
            result["insufficient_document_periods"]
        )


class TestDocumentAgent(unittest.TestCase):

    def test_identify_identity_document(self):
        text = "Government Identity Proof Aadhaar"

        result = identify_document_type(text)

        self.assertEqual(result, "Identity Proof")

    def test_identify_salary_slip(self):
        text = "Employee Salary Slip November 2026"

        result = identify_document_type(text)

        self.assertEqual(result, "Salary Slip")

    def test_extract_identity_document_fields(self):
        text = """
        Name: Applicant A
        Document Type: Aadhaar
        ID Number: XXXX-XXXX-1234
        Date of Birth: 15 January 1996
        """

        result = extract_document_fields(
            text,
            "Identity Proof"
        )

        self.assertEqual(
            result["document_holder_name"],
            "Applicant A"
        )

        self.assertEqual(
            result["document_type"],
            "Aadhaar"
        )

    def test_detect_missing_identity_fields(self):
        fields = {
            "document_holder_name": "Applicant A",
            "document_type": "Aadhaar",
        }

        result = identify_missing_fields(
            "Identity Proof",
            fields
        )

        self.assertIn("id_number", result)

    def test_detect_applicant_name_mismatch(self):
        extracted_fields = {
            "document_holder_name": "Applicant A"
        }

        application = {
            "applicant_name": "Triveni"
        }

        result = compare_with_application(
            extracted_fields,
            application,
            "Identity Proof"
        )

        self.assertTrue(
            any("name does not match" in item.lower()
                for item in result)
        )

    def test_matching_applicant_name(self):
        extracted_fields = {
            "document_holder_name": "Applicant A"
        }

        application = {
            "applicant_name": "  applicant a  "
        }

        result = compare_with_application(
            extracted_fields,
            application,
            "Identity Proof"
        )

        self.assertEqual(result, [])

    def test_bank_statement_reconciliation(self):
        fields = {
            "opening_balance": 25000,
            "closing_balance": 63000,
            "transactions": [
                {"credit": 65000, "debit": 0},
                {"credit": 0, "debit": 27000},
            ],
        }

        result = reconcile_bank_statement(fields)

        self.assertEqual(result["status"], "Reconciled")
        self.assertEqual(result["difference"], 0)

    def test_bank_statement_balance_discrepancy(self):
        fields = {
            "opening_balance": 25000,
            "closing_balance": 64000,
            "transactions": [
                {"credit": 65000, "debit": 0},
                {"credit": 0, "debit": 27000},
            ],
        }

        result = reconcile_bank_statement(fields)

        self.assertEqual(
            result["status"],
            "Balance discrepancy detected"
        )

        self.assertEqual(result["difference"], 1000)


class TestPeriodValidation(unittest.TestCase):

    def test_parse_month(self):
        result = parse_month("November 2026")

        self.assertIsNotNone(result)
        self.assertEqual(result.month, 11)
        self.assertEqual(result.year, 2026)

    def test_parse_statement_dates(self):
        start, end = parse_statement_dates(
            "01 November 2026 - 30 November 2026"
        )

        self.assertEqual(start.day, 1)
        self.assertEqual(end.day, 30)
        self.assertEqual(start.month, 11)

    def test_months_between(self):
        start, end = parse_statement_dates(
            "01 November 2026 - 31 January 2027"
        )

        result = months_between(start, end)

        self.assertEqual(len(result), 3)

    def test_consecutive_months(self):
        months = [
            parse_month("September 2026"),
            parse_month("October 2026"),
            parse_month("November 2026"),
        ]

        self.assertTrue(are_months_consecutive(months))

    def test_non_consecutive_months(self):
        months = [
            parse_month("September 2026"),
            parse_month("November 2026"),
        ]

        self.assertFalse(are_months_consecutive(months))


class TestRiskAssessmentReport(unittest.TestCase):

    def test_document_discrepancy_appears_in_final_report(self):

        application = {
            "applicant_name": "Triveni",
            "age": 30,
            "employment_type": "Salaried",
            "monthly_income": 65000,
            "existing_monthly_emi": 15000,
            "loan_amount_requested": 800000,
            "credit_score": 750,
        }

        document_assessment = {
            "total_documents_submitted": 1,
            "successful_extractions": 1,
            "failed_extractions": 0,
            "document_types_found": ["Identity Proof"],
            "documents_requiring_review": ["identity_proof.pdf"],
            "document_results": [
                {
                    "file_name": "identity_proof.pdf",
                    "document_type": "Identity Proof",
                    "extraction_status": "Success",
                    "extracted_fields": {
                        "document_holder_name": "Applicant A"
                    },
                    "missing_fields": [],
                    "discrepancies": [
                        "Applicant name does not match the submitted document."
                    ],
                    "verification_status": "Discrepancy detected",
                    "authenticity_status": "Not independently verified",
                }
            ],
            "cross_document_checks": {
                "overall_status": "No discrepancies detected in completed checks",
                "checks": [],
                "discrepancies": [],
            },
        }

        state = {
            "application": application,
            "document_assessment": document_assessment,
            "policy_context": "Sample loan eligibility policy",
        }

        result = assess_risk(state)

        report = result["risk_assessment"]

        json_start = report.find("{")
        factual_report, _ = json.JSONDecoder().raw_decode(
            report[json_start:]
        )

        self.assertEqual(
            factual_report["CROSS-DOCUMENT CONSISTENCY CHECKS"]
            ["Overall Status"],
            "Discrepancies detected"
        )

        self.assertTrue(
            any(
                "Applicant name does not match" in item
                for item in factual_report["RISK INDICATORS"]
            )
        )

        self.assertTrue(
            any(
                "discrepancies" in item.lower()
                for item in factual_report[
                    "PRELIMINARY RECOMMENDATIONS"
                ]
            )
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
