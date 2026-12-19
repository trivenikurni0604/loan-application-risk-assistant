
import sqlite3
import json
import uuid

from datetime import datetime
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_DIR = BASE_DIR / "logs"
DATABASE_PATH = DATABASE_DIR / "loan_reviews.db"


def get_connection():
    """Create a connection to the review history database."""
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DATABASE_PATH)


def initialize_database():
    """Create assessment and loan-officer decision tables."""

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS review_history (
                assessment_id TEXT PRIMARY KEY,
                applicant_name TEXT NOT NULL,
                assessment_date TEXT NOT NULL,
                application_data TEXT NOT NULL,
                assessment_report TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'Pending',
                reviewer_comments TEXT DEFAULT ''
            )
        """)

        # Separate table for final loan-officer decisions.
        # Existing assessment records are preserved.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS loan_officer_decisions (
                decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                assessment_id TEXT NOT NULL,
                officer_name TEXT NOT NULL,
                decision_status TEXT NOT NULL,
                decision_date TEXT NOT NULL,
                decision_comments TEXT NOT NULL,
                approved_amount REAL,
                interest_rate REAL,
                tenure_months INTEGER,
                verification_attested INTEGER NOT NULL DEFAULT 0,
                justification TEXT DEFAULT '',
                FOREIGN KEY (assessment_id)
                    REFERENCES review_history (assessment_id)
            )
        """)

        connection.commit()


def save_assessment(application, assessment_report):
    """Save a completed assessment and return its unique ID."""

    initialize_database()

    assessment_id = str(uuid.uuid4())

    assessment_date = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO review_history (
                assessment_id,
                applicant_name,
                assessment_date,
                application_data,
                assessment_report,
                review_status,
                reviewer_comments
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                assessment_id,
                application.get("applicant_name", "Unknown"),
                assessment_date,
                json.dumps(application),
                assessment_report,
                "Pending",
                "",
            ),
        )

        connection.commit()

    return assessment_id


def get_all_assessments():
    """Retrieve previously saved assessments."""

    initialize_database()

    with get_connection() as connection:

        connection.row_factory = sqlite3.Row

        records = connection.execute(
            """
            SELECT *
            FROM review_history
            ORDER BY assessment_date DESC
            """
        ).fetchall()

    return [dict(record) for record in records]


def update_review(assessment_id, review_status, reviewer_comments):
    """Update reviewer status and comments."""

    allowed_statuses = [
        "Pending",
        "In Review",
        "Reviewed",
    ]

    if review_status not in allowed_statuses:
        raise ValueError("Invalid review status.")

    with get_connection() as connection:

        connection.execute(
            """
            UPDATE review_history
            SET review_status = ?,
                reviewer_comments = ?
            WHERE assessment_id = ?
            """,
            (
                review_status,
                reviewer_comments,
                assessment_id,
            ),
        )

        connection.commit()


def save_loan_officer_decision(
    assessment_id,
    officer_name,
    decision_status,
    decision_comments,
    approved_amount=None,
    interest_rate=None,
    tenure_months=None,
    verification_attested=False,
    justification="",
):
    """Save a loan-officer decision while preserving decision history."""

    allowed_decisions = [
        "Approved",
        "Rejected",
        "More Information Required",
    ]

    if decision_status not in allowed_decisions:
        raise ValueError("Invalid loan-officer decision.")

    if not officer_name or not officer_name.strip():
        raise ValueError("Loan officer name is required.")

    if not decision_comments or not decision_comments.strip():
        raise ValueError("Decision comments are required.")

    if (
        decision_status in ("Approved", "Rejected")
        and not verification_attested
    ):
        raise ValueError(
            "Independent verification must be confirmed "
            "before approval or rejection."
        )

    if decision_status == "Approved":

        if approved_amount is None or float(approved_amount) <= 0:
            raise ValueError(
                "Approved loan amount must be greater than zero."
            )

        if interest_rate is None or float(interest_rate) < 0:
            raise ValueError("A valid interest rate is required.")

        if tenure_months is None or int(tenure_months) <= 0:
            raise ValueError(
                "Loan tenure must be greater than zero."
            )

    initialize_database()

    decision_date = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    with get_connection() as connection:

        exists = connection.execute(
            """
            SELECT 1
            FROM review_history
            WHERE assessment_id = ?
            """,
            (assessment_id,),
        ).fetchone()

        if not exists:
            raise ValueError("Assessment record was not found.")

        connection.execute(
            """
            INSERT INTO loan_officer_decisions (
                assessment_id,
                officer_name,
                decision_status,
                decision_date,
                decision_comments,
                approved_amount,
                interest_rate,
                tenure_months,
                verification_attested,
                justification
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                assessment_id,
                officer_name.strip(),
                decision_status,
                decision_date,
                decision_comments.strip(),
                approved_amount,
                interest_rate,
                tenure_months,
                int(bool(verification_attested)),
                justification.strip(),
            ),
        )

        connection.commit()

    return decision_date


def get_loan_officer_decisions(assessment_id):
    """Retrieve decision history for one assessment."""

    initialize_database()

    with get_connection() as connection:

        connection.row_factory = sqlite3.Row

        rows = connection.execute(
            """
            SELECT *
            FROM loan_officer_decisions
            WHERE assessment_id = ?
            ORDER BY decision_id DESC
            """,
            (assessment_id,),
        ).fetchall()

    return [dict(row) for row in rows]


if __name__ == "__main__":

    initialize_database()

    print("Review history database initialized successfully.")
    print("Database location:", DATABASE_PATH)
