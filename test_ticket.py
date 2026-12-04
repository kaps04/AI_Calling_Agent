# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import unittest
import tempfile
import sqlite3

from pathlib import Path
from unittest.mock import patch
from contextlib import closing

from ticket_database import create_tickets_table

from ticket_service import (
    create_ticket,
    get_ticket,
    get_customer_tickets,
    classify_issue,
    determine_priority
)

from ticket_workflow import (
    start_ticket_workflow,
    process_ticket_workflow
)


# ===================================
# 2. DEFINE SAMPLE CUSTOMERS
# ===================================

CUSTOMER_A = {
    "customer_id": "CUS-101",
    "name": "John",
    "email": "john@example.com"
}

CUSTOMER_B = {
    "customer_id": "CUS-102",
    "name": "Sarah",
    "email": "sarah@example.com"
}

SESSION_ID = "ticket-test-session"

DESCRIPTION = (
    "My laptop arrived with a damaged screen."
)


# ===================================
# 3. DEFINE TEST CLASS
# ===================================

class TestSupportTicket(unittest.TestCase):

    # -----------------------------------
    # PREPARE TEST ENVIRONMENT
    # -----------------------------------

    def setUp(self):

        # Create an isolated temporary database.

        self.temp_directory = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temp_directory.cleanup
        )

        self.db_path = (
            Path(self.temp_directory.name)
            / "test_business.db"
        )

        # Create sample customer records.

        with closing(self.get_connection()) as connection:

            connection.execute("""

                CREATE TABLE customers (

                    customer_id TEXT PRIMARY KEY,

                    name TEXT NOT NULL,

                    email TEXT NOT NULL

                )

            """)

            for customer in [CUSTOMER_A, CUSTOMER_B]:

                connection.execute("""

                    INSERT INTO customers
                    (customer_id, name, email)

                    VALUES (?, ?, ?)

                """, (

                    customer["customer_id"],

                    customer["name"],

                    customer["email"]

                ))

            connection.commit()

        # Redirect ticket database connections
        # to the temporary test database.

        self.database_patch = patch(

            "ticket_database.get_connection",

            side_effect=self.get_connection

        )

        self.database_patch.start()

        self.addCleanup(
            self.database_patch.stop
        )

        self.service_patch = patch(

            "ticket_service.get_connection",

            side_effect=self.get_connection

        )

        self.service_patch.start()

        self.addCleanup(
            self.service_patch.stop
        )

        create_tickets_table()

        # Simulate a verified customer.

        self.verified_customer = CUSTOMER_A.copy()

        self.identity_patch = patch(

            "ticket_service.get_verified_customer",

            side_effect=self.get_verified_identity

        )

        self.identity_patch.start()

        self.addCleanup(
            self.identity_patch.stop
        )

        self.workflow_identity_patch = patch(

            "ticket_workflow.get_verified_customer",

            side_effect=self.get_verified_identity

        )

        self.workflow_identity_patch.start()

        self.addCleanup(
            self.workflow_identity_patch.stop
        )


    # ===================================
    # 4. TEST HELPER FUNCTIONS
    # ===================================

    def get_connection(self):

        connection = sqlite3.connect(
            str(self.db_path)
        )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        return connection


    def get_verified_identity(self, session_id):

        if session_id != SESSION_ID:

            return None

        return self.verified_customer


    def count_tickets(self):

        with closing(self.get_connection()) as connection:

            result = connection.execute(

                "SELECT COUNT(*) FROM support_tickets"

            ).fetchone()

        return result[0]


    def create_sample_ticket(self):

        result = create_ticket(

            SESSION_ID,

            DESCRIPTION,

            confirmed=True

        )

        self.assertTrue(result["success"])

        return result["ticket_id"]


    # ===================================
    # TEST 1: CREATE SUPPORT TICKET
    # ===================================

    def test_create_ticket(self):

        ticket_id = self.create_sample_ticket()

        self.assertTrue(
            ticket_id.startswith("TKT-")
        )

        self.assertEqual(
            self.count_tickets(), 1
        )


    # ===================================
    # TEST 2: CONFIRMATION REQUIRED
    # ===================================

    def test_confirmation_required(self):

        result = create_ticket(

            SESSION_ID,

            DESCRIPTION,

            confirmed=False

        )

        self.assertFalse(result["success"])

        self.assertEqual(
            self.count_tickets(), 0
        )


    # ===================================
    # TEST 3: VERIFICATION REQUIRED
    # ===================================

    def test_verification_required(self):

        self.verified_customer = None

        result = create_ticket(

            SESSION_ID,

            DESCRIPTION,

            confirmed=True

        )

        self.assertFalse(result["success"])

        self.assertEqual(
            self.count_tickets(), 0
        )


    # ===================================
    # TEST 4: INVALID DESCRIPTION
    # ===================================

    def test_invalid_description(self):

        result = create_ticket(

            SESSION_ID,

            "Help",

            confirmed=True

        )

        self.assertFalse(result["success"])

        self.assertEqual(
            self.count_tickets(), 0
        )


    # ===================================
    # TEST 5: RETRIEVE TICKET
    # ===================================

    def test_retrieve_ticket(self):

        ticket_id = self.create_sample_ticket()

        ticket = get_ticket(

            SESSION_ID,

            ticket_id

        )

        self.assertIsNotNone(ticket)

        self.assertEqual(
            ticket["customer_id"],
            "CUS-101"
        )

        self.assertEqual(
            ticket["status"],
            "open"
        )


    # ===================================
    # TEST 6: CUSTOMER OWNERSHIP
    # ===================================

    def test_ticket_ownership(self):

        ticket_id = self.create_sample_ticket()

        # Switch to a different verified customer.

        self.verified_customer = CUSTOMER_B.copy()

        ticket = get_ticket(

            SESSION_ID,

            ticket_id

        )

        # Customer B must not access Customer A's ticket.

        self.assertIsNone(ticket)


    # ===================================
    # TEST 7: LIST CUSTOMER TICKETS
    # ===================================

    def test_list_tickets(self):

        self.create_sample_ticket()

        self.create_sample_ticket()

        tickets = get_customer_tickets(
            SESSION_ID
        )

        self.assertEqual(len(tickets), 2)

        self.verified_customer = CUSTOMER_B.copy()

        tickets = get_customer_tickets(
            SESSION_ID
        )

        self.assertEqual(len(tickets), 0)


    # ===================================
    # TEST 8: ISSUE CLASSIFICATION
    # ===================================

    def test_issue_classification(self):

        category = classify_issue(
            DESCRIPTION
        )

        self.assertEqual(
            category,
            "damaged_product"
        )


    # ===================================
    # TEST 9: PRIORITY CLASSIFICATION
    # ===================================

    def test_priority_classification(self):

        priority = determine_priority(
            DESCRIPTION
        )

        self.assertEqual(
            priority,
            "high"
        )


    # ===================================
    # TEST 10: WORKFLOW CONFIRMATION
    # ===================================

    def test_workflow_confirmation(self):

        state = start_ticket_workflow(

            "Create a support ticket",

            SESSION_ID

        )

        self.assertEqual(

            state["current_step"],

            "collect_description"

        )

        state = process_ticket_workflow(

            state,

            DESCRIPTION,

            SESSION_ID

        )

        self.assertEqual(

            state["current_step"],

            "confirm_ticket"

        )

        # No ticket should exist before confirmation.

        self.assertEqual(
            self.count_tickets(), 0
        )

        state = process_ticket_workflow(

            state,

            "Yes, confirm",

            SESSION_ID

        )

        self.assertTrue(
            state["ticket_success"]
        )

        self.assertEqual(
            self.count_tickets(), 1
        )


    # ===================================
    # TEST 11: CANCEL TICKET WORKFLOW
    # ===================================

    def test_cancel_ticket(self):

        state = start_ticket_workflow(

            "Create a support ticket",

            SESSION_ID

        )

        state = process_ticket_workflow(

            state,

            DESCRIPTION,

            SESSION_ID

        )

        state = process_ticket_workflow(

            state,

            "cancel",

            SESSION_ID

        )

        self.assertFalse(
            state["ticket_success"]
        )

        self.assertEqual(
            state["active_workflow"], ""
        )

        self.assertEqual(
            self.count_tickets(), 0
        )


    # ===================================
    # TEST 12: EXPIRED VERIFICATION
    # ===================================

    def test_expired_verification(self):

        state = start_ticket_workflow(

            "Create a support ticket",

            SESSION_ID

        )

        state = process_ticket_workflow(

            state,

            DESCRIPTION,

            SESSION_ID

        )

        # Simulate identity verification expiration.

        self.verified_customer = None

        state = process_ticket_workflow(

            state,

            "yes",

            SESSION_ID

        )

        self.assertFalse(
            state["ticket_success"]
        )

        self.assertEqual(
            self.count_tickets(), 0
        )


    # ===================================
    # TEST 13: REJECT CONFIRMATION
    # ===================================

    def test_reject_confirmation(self):

        state = start_ticket_workflow(

            "Create a support ticket",

            SESSION_ID

        )

        state = process_ticket_workflow(

            state,

            DESCRIPTION,

            SESSION_ID

        )

        state = process_ticket_workflow(

            state,

            "no",

            SESSION_ID

        )

        self.assertEqual(

            state["current_step"],

            "collect_description"

        )

        self.assertEqual(
            self.count_tickets(), 0
        )


    # ===================================
    # TEST 14: RETRIEVE LATEST TICKET
    # ===================================

    def test_latest_ticket(self):

        ticket_id = self.create_sample_ticket()

        state = start_ticket_workflow(

            "Check my ticket status",

            SESSION_ID

        )

        state = process_ticket_workflow(

            state,

            "latest ticket",

            SESSION_ID

        )

        self.assertTrue(
            state["ticket_success"]
        )

        self.assertEqual(

            state["ticket_id"],

            ticket_id

        )


# ===================================
# 5. RUN AUTOMATED TESTS
# ===================================

if __name__ == "__main__":

    unittest.main(verbosity=2)