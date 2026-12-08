# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import unittest

from unittest.mock import patch

from telephony_service import (
    get_telephony_health,
    get_active_calls,
    get_registered_contacts,
    originate_call
)


# ===================================
# 2. TELEPHONY UNIT TESTS
# ===================================

class TestTelephony(unittest.TestCase):

    # Test successful server connectivity.

    @patch("telephony_service.execute_asterisk_command")
    def test_health_online(self, command):

        command.return_value = "Asterisk 20"

        result = get_telephony_health()

        self.assertTrue(result["online"])


    # Test infrastructure failure.

    @patch("telephony_service.execute_asterisk_command")
    def test_health_offline(self, command):

        command.side_effect = RuntimeError(
            "Server unavailable"
        )

        result = get_telephony_health()

        self.assertFalse(result["online"])


    # Test active call parsing.

    @patch("telephony_service.execute_asterisk_command")
    def test_active_calls(self, command):

        command.return_value = (
            "1 active channel\n"
            "1 active call\n"
            "5 calls processed"
        )

        result = get_active_calls()

        self.assertEqual(result["active_calls"], 1)

        self.assertEqual(result["processed_calls"], 5)


    # Test SIP registration parsing.

    @patch("telephony_service.execute_asterisk_command")
    def test_registered_contacts(self, command):

        command.return_value = (
            "Contact: 1001/sip:1001@192.168.252.1"
        )

        result = get_registered_contacts()

        self.assertIn(
            "1001",
            result["registered_extensions"]
        )


    # Test missing authorization.

    def test_confirmation_required(self):

        with self.assertRaises(ValueError):

            originate_call(
                "1001",
                confirmed=False
            )


    # Test unauthorized destination.

    def test_unauthorized_extension(self):

        with self.assertRaises(ValueError):

            originate_call(
                "9999",
                confirmed=True
            )


    # Test successful outbound request.

    @patch("telephony_service.execute_asterisk_command")
    @patch("telephony_service.get_registered_contacts")
    @patch("telephony_service.get_active_calls")
    def test_successful_outbound(
        self,
        active,
        contacts,
        command
    ):

        active.return_value = {
            "active_calls": 0
        }

        contacts.return_value = {
            "registered_extensions": ["1001"]
        }

        command.return_value = ""

        result = originate_call(
            "1001",
            confirmed=True
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["status"],
            "origination_requested"
        )

        command.assert_called_once_with(
            "channel originate PJSIP/1001 "
            "extension 6000@ai-outbound"
        )


    # Reject calls while another call is active.

    @patch("telephony_service.get_active_calls")
    def test_active_call_rejection(self, active):

        active.return_value = {
            "active_calls": 1
        }

        with self.assertRaises(ValueError):

            originate_call(
                "1001",
                confirmed=True
            )


    # Reject calls to unregistered telephone.

    @patch("telephony_service.get_registered_contacts")
    @patch("telephony_service.get_active_calls")
    def test_unregistered_phone(
        self,
        active,
        contacts
    ):

        active.return_value = {
            "active_calls": 0
        }

        contacts.return_value = {
            "registered_extensions": []
        }

        with self.assertRaises(ValueError):

            originate_call(
                "1001",
                confirmed=True
            )


# ===================================
# 3. RUN TESTS
# ===================================

if __name__ == "__main__":

    unittest.main(verbosity=2)