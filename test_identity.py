# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import unittest

from unittest.mock import patch
from uuid import uuid4

import identity_service

from identity_service import (
    request_verification,
    verify_otp,
    get_verified_customer,
    clear_verification
)

from speech_utils import normalize_otp

from customer_database import (
    initialize_customer_database,
    insert_sample_customers
)


# ===================================
# 2. DEFINE TEST CLASS
# ===================================

class TestIdentityVerification(unittest.TestCase):

    # ===================================
    # 3. PREPARE TEST ENVIRONMENT
    # ===================================

    def setUp(self):

        initialize_customer_database()

        insert_sample_customers()

        self.email = "john@example.com"

        self.session_id = uuid4().hex

        self.otp = None

        # Capture OTP without sending an actual email.

        self.delivery = patch(

            "identity_service.deliver_otp",

            side_effect=self.capture_otp

        )

        self.delivery.start()

        self.addCleanup(self.delivery.stop)

        # Reset request history for independent tests.

        with identity_service.storage_lock:

            identity_service.request_history.clear()


    def capture_otp(self, email, otp):

        self.otp = otp


    def tearDown(self):

        clear_verification(self.session_id)


    def create_challenge(self):

        result = request_verification(
            self.email,
            self.session_id
        )

        self.assertTrue(result["success"])

        self.assertIsNotNone(self.otp)

        return result["challenge_id"]


    def get_wrong_otp(self):

        if self.otp != "000000":

            return "000000"

        return "111111"


    # ===================================
    # TEST 1: SUCCESSFUL VERIFICATION
    # ===================================

    def test_successful_verification(self):

        challenge_id = self.create_challenge()

        result = verify_otp(
            challenge_id,
            self.otp,
            self.session_id
        )

        self.assertTrue(result["success"])

        customer = get_verified_customer(
            self.session_id
        )

        self.assertIsNotNone(customer)

        self.assertEqual(
            customer["email"],
            self.email
        )


    # ===================================
    # TEST 2: UNVERIFIED ACCOUNT ACCESS
    # ===================================

    def test_unverified_access(self):

        customer = get_verified_customer(
            self.session_id
        )

        self.assertIsNone(customer)


    # ===================================
    # TEST 3: INCORRECT OTP
    # ===================================

    def test_incorrect_otp(self):

        challenge_id = self.create_challenge()

        result = verify_otp(
            challenge_id,
            self.get_wrong_otp(),
            self.session_id
        )

        self.assertFalse(result["success"])

        self.assertTrue(result["retry_allowed"])

        self.assertEqual(
            result["remaining_attempts"],
            2
        )


    # ===================================
    # TEST 4: MAXIMUM OTP ATTEMPTS
    # ===================================

    def test_maximum_attempts(self):

        challenge_id = self.create_challenge()

        for _ in range(3):

            result = verify_otp(
                challenge_id,
                self.get_wrong_otp(),
                self.session_id
            )

        self.assertFalse(result["success"])

        self.assertFalse(result["retry_allowed"])


    # ===================================
    # TEST 5: SESSION ISOLATION
    # ===================================

    def test_session_isolation(self):

        challenge_id = self.create_challenge()

        result = verify_otp(
            challenge_id,
            self.otp,
            "different-session"
        )

        self.assertFalse(result["success"])

        self.assertIsNone(
            get_verified_customer(
                "different-session"
            )
        )


    # ===================================
    # TEST 6: OTP REUSE PREVENTION
    # ===================================

    def test_otp_reuse(self):

        challenge_id = self.create_challenge()

        first = verify_otp(
            challenge_id,
            self.otp,
            self.session_id
        )

        self.assertTrue(first["success"])

        second = verify_otp(
            challenge_id,
            self.otp,
            self.session_id
        )

        self.assertFalse(second["success"])


    # ===================================
    # TEST 7: CLEAR VERIFIED SESSION
    # ===================================

    def test_clear_session(self):

        challenge_id = self.create_challenge()

        verify_otp(
            challenge_id,
            self.otp,
            self.session_id
        )

        clear_verification(
            self.session_id
        )

        self.assertIsNone(
            get_verified_customer(
                self.session_id
            )
        )


    # ===================================
    # TEST 8: SPOKEN OTP NORMALIZATION
    # ===================================

    def test_spoken_otp(self):

        result = normalize_otp(
            "four two seven one nine three"
        )

        self.assertEqual(
            result,
            "427193"
        )


    # ===================================
    # TEST 9: LEADING ZERO
    # ===================================

    def test_leading_zero(self):

        result = normalize_otp(
            "zero one two three four five"
        )

        self.assertEqual(
            result,
            "012345"
        )


    # ===================================
    # TEST 10: INVALID OTP FORMAT
    # ===================================

    def test_invalid_otp(self):

        self.assertIsNone(
            normalize_otp("hello")
        )


    # ===================================
    # TEST 11: EXPIRED OTP
    # ===================================

    def test_expired_otp(self):

        challenge_id = self.create_challenge()

        with identity_service.storage_lock:

            identity_service.otp_store[
                challenge_id
            ]["expires_at"] = 0

        result = verify_otp(
            challenge_id,
            self.otp,
            self.session_id
        )

        self.assertFalse(result["success"])

        self.assertFalse(result["retry_allowed"])


    # ===================================
    # TEST 12: REQUEST COOLDOWN
    # ===================================

    def test_request_cooldown(self):

        self.create_challenge()

        result = request_verification(
            self.email,
            self.session_id
        )

        self.assertFalse(result["success"])


    # ===================================
    # TEST 13: UNKNOWN CUSTOMER
    # ===================================

    def test_unknown_email(self):

        result = request_verification(
            f"{uuid4().hex}@example.com",
            self.session_id
        )

        self.assertTrue(result["success"])

        self.assertIsNone(self.otp)

        self.assertIsNone(
            get_verified_customer(
                self.session_id
            )
        )


    # ===================================
    # TEST 14: EXPIRED VERIFIED SESSION
    # ===================================

    def test_expired_session(self):

        challenge_id = self.create_challenge()

        verify_otp(
            challenge_id,
            self.otp,
            self.session_id
        )

        with identity_service.storage_lock:

            identity_service.verified_sessions[
                self.session_id
            ]["expires_at"] = 0

        self.assertIsNone(
            get_verified_customer(
                self.session_id
            )
        )


# ===================================
# 4. RUN AUTOMATED TESTS
# ===================================

if __name__ == "__main__":

    unittest.main(verbosity=2)