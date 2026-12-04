# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import unittest

from unittest.mock import patch

from customer_update_workflow import (
    start_customer_update,
    process_customer_update
)


# ===================================
# 2. DEFINE SAMPLE CUSTOMER
# ===================================

SAMPLE_CUSTOMER = {

    "customer_id": "CUS-101",

    "name": "John",

    "email": "john@example.com",

    "phone": "2025550142"

}

SESSION_ID = "update-test-001"


# ===================================
# 3. DEFINE TEST CLASS
# ===================================

class TestCustomerUpdate(unittest.TestCase):

    def setUp(self):

        # Simulate a verified customer.

        self.identity = patch(

            "customer_update_workflow.get_verified_customer",

            return_value=SAMPLE_CUSTOMER.copy()

        )

        self.identity_mock = self.identity.start()

        self.addCleanup(self.identity.stop)

        # Simulate successful database updates.

        self.database = patch(

            "customer_update_workflow.update_customer",

            return_value={"success": True}

        )

        self.database_mock = self.database.start()

        self.addCleanup(self.database.stop)


    # ===================================
    # TEST 1: START VERIFIED UPDATE
    # ===================================

    def test_start_verified_update(self):

        state = start_customer_update(

            "I want to update my phone number",

            SESSION_ID

        )

        self.assertEqual(

            state["current_step"],

            "collect_value"

        )

        self.assertEqual(

            state["field_to_update"],

            "phone"

        )


    # ===================================
    # TEST 2: SUCCESSFUL PHONE UPDATE
    # ===================================

    def test_phone_update(self):

        state = start_customer_update(

            "Update my phone number",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "2025550123",

            SESSION_ID

        )

        # Database must not be modified yet.

        self.database_mock.assert_not_called()

        state = process_customer_update(

            state,

            "Yes, confirm",

            SESSION_ID

        )

        self.assertTrue(state["update_success"])

        self.database_mock.assert_called_once_with(

            "CUS-101",

            phone="2025550123"

        )


    # ===================================
    # TEST 3: SUCCESSFUL NAME UPDATE
    # ===================================

    def test_name_update(self):

        state = start_customer_update(

            "Update my name",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "John Smith",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "yes",

            SESSION_ID

        )

        self.assertTrue(state["update_success"])

        self.database_mock.assert_called_once_with(

            "CUS-101",

            name="John Smith"

        )


    # ===================================
    # TEST 4: INVALID PHONE NUMBER
    # ===================================

    def test_invalid_phone(self):

        state = start_customer_update(

            "Update my phone number",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "123",

            SESSION_ID

        )

        self.assertEqual(

            state["current_step"],

            "collect_value"

        )

        self.database_mock.assert_not_called()


    # ===================================
    # TEST 5: CANCEL UPDATE
    # ===================================

    def test_cancel_update(self):

        state = start_customer_update(

            "Update my phone number",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "2025550123",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "cancel",

            SESSION_ID

        )

        self.assertFalse(state["update_success"])

        self.assertEqual(

            state["active_workflow"],

            ""

        )

        self.database_mock.assert_not_called()


    # ===================================
    # TEST 6: REJECT CONFIRMATION
    # ===================================

    def test_reject_confirmation(self):

        state = start_customer_update(

            "Update my phone number",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "2025550123",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "no",

            SESSION_ID

        )

        self.assertEqual(

            state["current_step"],

            "collect_value"

        )

        self.database_mock.assert_not_called()


    # ===================================
    # TEST 7: EXPIRED VERIFICATION
    # ===================================

    def test_expired_verification(self):

        state = start_customer_update(

            "Update my phone number",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "2025550123",

            SESSION_ID

        )

        # Identity expires before confirmation.

        self.identity_mock.return_value = None

        state = process_customer_update(

            state,

            "yes",

            SESSION_ID

        )

        self.assertFalse(state["update_success"])

        self.database_mock.assert_not_called()


    # ===================================
    # TEST 8: CUSTOMER ID MISMATCH
    # ===================================

    def test_customer_mismatch(self):

        state = start_customer_update(

            "Update my phone number",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "2025550123",

            SESSION_ID

        )

        # Simulate a different verified customer.

        self.identity_mock.return_value = {

            "customer_id": "CUS-102"

        }

        state = process_customer_update(

            state,

            "yes",

            SESSION_ID

        )

        self.assertFalse(state["update_success"])

        self.database_mock.assert_not_called()


    # ===================================
    # TEST 9: EMAIL UPDATE RESTRICTION
    # ===================================

    def test_email_update(self):

        state = start_customer_update(

            "Update my email address",

            SESSION_ID

        )

        self.assertFalse(state["update_success"])

        self.database_mock.assert_not_called()


    # ===================================
    # TEST 10: AMBIGUOUS CONFIRMATION
    # ===================================

    def test_ambiguous_confirmation(self):

        state = start_customer_update(

            "Update my phone number",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "2025550123",

            SESSION_ID

        )

        state = process_customer_update(

            state,

            "maybe",

            SESSION_ID

        )

        self.assertTrue(

            state["awaiting_confirmation"]

        )

        self.database_mock.assert_not_called()


# ===================================
# 4. RUN AUTOMATED TESTS
# ===================================

if __name__ == "__main__":

    unittest.main(verbosity=2)