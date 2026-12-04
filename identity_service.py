# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import secrets
import hmac
import hashlib
import time

from threading import Lock
from uuid import uuid4

from customer_service import (
    get_customer,
    get_customer_by_email
)


# ===================================
# 2. DEFINE SECURITY CONFIGURATION
# ===================================

# OTP remains valid for five minutes.

OTP_EXPIRY_SECONDS = 300

# Maximum incorrect OTP attempts.

MAX_ATTEMPTS = 3

# Minimum time between OTP requests.

RESEND_COOLDOWN = 60

# Maximum OTP requests per email per hour.

MAX_REQUESTS_PER_HOUR = 5

# Verified identity remains valid for 15 minutes.

VERIFICATION_EXPIRY_SECONDS = 900


# ===================================
# 3. TEMPORARY VERIFICATION STORAGE
# ===================================

# Store pending verification requests in memory.

otp_store = {}

# Track requests to prevent excessive OTP generation.

request_history = {}

# Store verified customer sessions.

verified_sessions = {}

# Protect shared data from concurrent API requests.

storage_lock = Lock()

# Secret key used to protect stored OTP values.

OTP_SECRET = secrets.token_bytes(32)


# ===================================
# 4. GENERATE SIX-DIGIT OTP
# ===================================

def generate_otp():

    # Formatting preserves leading zeros.

    return f"{secrets.randbelow(1000000):06d}"


# ===================================
# 5. HASH OTP
# ===================================

def hash_otp(otp):

    return hmac.new(

        OTP_SECRET,

        otp.encode("utf-8"),

        hashlib.sha256

    ).hexdigest()


# ===================================
# 6. SIMULATE OTP DELIVERY
# ===================================

def deliver_otp(email, otp):

    # DEVELOPMENT ONLY.
    # Replace this with actual email delivery
    # before using real customer information.

    print("\n" + "=" * 45)

    print("[DEMO VERIFICATION EMAIL]")

    print("Recipient:", email)

    print("Verification code:", otp)

    print("=" * 45 + "\n")


# ===================================
# 7. CLEAN EXPIRED VERIFICATION DATA
# ===================================

def cleanup_expired_data(now):

    # Called while holding storage_lock.

    expired_requests = [

        challenge_id

        for challenge_id, record in otp_store.items()

        if now >= record["expires_at"]

    ]

    for challenge_id in expired_requests:

        del otp_store[challenge_id]


    expired_sessions = [

        session_id

        for session_id, record in verified_sessions.items()

        if now >= record["expires_at"]

    ]

    for session_id in expired_sessions:

        del verified_sessions[session_id]


    for email in list(request_history):

        request_history[email] = [

            timestamp

            for timestamp in request_history[email]

            if now - timestamp < 3600

        ]

        if not request_history[email]:

            del request_history[email]


# ===================================
# 8. REQUEST CUSTOMER VERIFICATION
# ===================================

def request_verification(email, session_id):

    email = email.strip().lower()

    if not email or not session_id:

        return {

            "success": False,

            "message": "Invalid verification request."

        }

    now = time.monotonic()

    customer = get_customer_by_email(email)

    # Generate a challenge for both existing and
    # unknown emails to avoid directly revealing
    # whether an account exists.

    with storage_lock:

        cleanup_expired_data(now)

        history = request_history.get(email, [])

        # Check request cooldown.

        if history and now - history[-1] < RESEND_COOLDOWN:

            return {

                "success": False,

                "message": (
                    "Please wait before requesting "
                    "another verification code."
                )

            }

        # Check hourly request limit.

        if len(history) >= MAX_REQUESTS_PER_HOUR:

            return {

                "success": False,

                "message": (
                    "Too many verification requests. "
                    "Please try again later."
                )

            }

        request_history.setdefault(email, []).append(now)

        # Remove previous challenges for this session.

        old_challenges = [

            challenge_id

            for challenge_id, record in otp_store.items()

            if record["session_id"] == session_id

        ]

        for challenge_id in old_challenges:

            del otp_store[challenge_id]

        # Remove any previous verified identity.

        verified_sessions.pop(session_id, None)

        otp = generate_otp()

        challenge_id = uuid4().hex

        otp_store[challenge_id] = {

            "session_id": session_id,

            "customer_id": (
                customer["customer_id"]
                if customer else None
            ),

            "email": email,

            "otp_hash": hash_otp(otp),

            "expires_at": now + OTP_EXPIRY_SECONDS,

            "attempts": 0

        }

    # Deliver the OTP only to registered customers.

    if customer:

        deliver_otp(email, otp)

    # Never include the OTP in the API response.

    return {

        "success": True,

        "challenge_id": challenge_id,

        "message": (
            "If this email is registered, "
            "a verification code has been sent. "
            "Please provide your six-digit code."
        )

    }


# ===================================
# 9. VERIFY CUSTOMER OTP
# ===================================

def verify_otp(challenge_id, otp, session_id):

    now = time.monotonic()

    otp = str(otp).strip()

    with storage_lock:

        record = otp_store.get(challenge_id)

        # Challenge must belong to this session.

        if not record or record["session_id"] != session_id:

            return {

                "success": False,

                "retry_allowed": False,

                "message": "No valid verification request."

            }

        # Check expiration.

        if now >= record["expires_at"]:

            del otp_store[challenge_id]

            return {

                "success": False,

                "retry_allowed": False,

                "message": (
                    "Your verification code has expired. "
                    "Please request a new code."
                )

            }

        record["attempts"] += 1

        # Securely compare OTP hashes.

        correct_otp = hmac.compare_digest(

            record["otp_hash"],

            hash_otp(otp)

        )

        # Unknown emails cannot become verified.

        if correct_otp and record["customer_id"]:

            customer_id = record["customer_id"]

            verified_sessions[session_id] = {

                "customer_id": customer_id,

                "email": record["email"],

                "expires_at": (
                    now + VERIFICATION_EXPIRY_SECONDS
                )

            }

            # OTP can only be used once.

            del otp_store[challenge_id]

            return {

                "success": True,

                "retry_allowed": False,

                "message": (
                    "Identity verified successfully."
                )

            }

        remaining_attempts = (

            MAX_ATTEMPTS - record["attempts"]

        )

        if remaining_attempts <= 0:

            del otp_store[challenge_id]

            return {

                "success": False,

                "retry_allowed": False,

                "message": (
                    "Verification failed after three attempts. "
                    "Please request a new verification code."
                )

            }

        return {

            "success": False,

            "retry_allowed": True,

            "remaining_attempts": remaining_attempts,

            "message": (
                "Incorrect verification code. "
                f"You have {remaining_attempts} "
                "attempts remaining."
            )

        }


# ===================================
# 10. RETRIEVE VERIFIED CUSTOMER
# ===================================

def get_verified_customer(session_id):

    now = time.monotonic()

    with storage_lock:

        cleanup_expired_data(now)

        record = verified_sessions.get(session_id)

        if not record:

            return None

        customer_id = record["customer_id"]

        verified_email = record["email"]

    customer = get_customer(customer_id)

    # Require verification again if the registered
    # email address has changed.

    if not customer:

        clear_verification(session_id)

        return None

    if customer["email"].lower() != verified_email:

        clear_verification(session_id)

        return None

    return customer


# ===================================
# 11. CLEAR CUSTOMER VERIFICATION
# ===================================

def clear_verification(session_id):

    with storage_lock:

        verified_sessions.pop(session_id, None)

        challenges = [

            challenge_id

            for challenge_id, record in otp_store.items()

            if record["session_id"] == session_id

        ]

        for challenge_id in challenges:

            del otp_store[challenge_id]


# ===================================
# 12. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    from customer_database import (
        initialize_customer_database
    )

    initialize_customer_database()

    print("\nCUSTOMER IDENTITY VERIFICATION TEST")

    print("=" * 45)

    session_id = "identity-test-001"

    email = input(
        "Enter registered email: "
    ).strip()

    result = request_verification(

        email,

        session_id

    )

    print(result["message"])

    if result["success"]:

        challenge_id = result["challenge_id"]

        while True:

            otp = input(
                "Enter verification code: "
            ).strip()

            verification = verify_otp(

                challenge_id,

                otp,

                session_id

            )

            print(verification["message"])

            if verification["success"]:

                customer = get_verified_customer(
                    session_id
                )

                if customer:

                    print("\nVERIFIED CUSTOMER")

                    print("Name:", customer["name"])

                    print(
                        "Customer ID:",
                        customer["customer_id"]
                    )

                    print("Email:", customer["email"])

                break

            if not verification["retry_allowed"]:

                break

    clear_verification(session_id)