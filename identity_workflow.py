# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from typing import TypedDict

from identity_service import (
    request_verification,
    verify_otp,
    get_verified_customer,
    clear_verification
)

from speech_utils import (
    normalize_email,
    normalize_otp
)

from customer_service import validate_email


# ===================================
# 2. DEFINE WORKFLOW STATE
# ===================================

class IdentityWorkflowState(TypedDict):

    active_workflow: str

    current_step: str

    email: str | None

    challenge_id: str | None

    verified: bool

    customer_id: str | None

    response: str


# ===================================
# 3. INITIALIZE WORKFLOW STATE
# ===================================

def initialize_identity_state():

    return {

        "active_workflow": "",

        "current_step": "",

        "email": None,

        "challenge_id": None,

        "verified": False,

        "customer_id": None,

        "response": ""

    }


# ===================================
# 4. GENERATE ACCOUNT RESPONSE
# ===================================

def account_response(customer):

    # Display account information only
    # after successful verification.

    return (

        f"Welcome, {customer['name']}. "

        f"Your customer ID is "
        f"{customer['customer_id']}. "

        "Your account information has been "
        "retrieved successfully. "

        "Is there anything else I can help you with?"

    )


# ===================================
# 5. COMPLETE ACCOUNT LOOKUP
# ===================================

def complete_account_lookup(customer):

    state = initialize_identity_state()

    state["verified"] = True

    state["customer_id"] = customer["customer_id"]

    state["response"] = account_response(customer)

    return state


# ===================================
# 6. START IDENTITY VERIFICATION
# ===================================

def start_identity_verification(session_id):

    # Check if the customer is already verified
    # within the current conversation.

    customer = get_verified_customer(session_id)

    if customer:

        return complete_account_lookup(customer)

    # Start a new verification workflow.

    state = initialize_identity_state()

    state["active_workflow"] = "customer_lookup"

    state["current_step"] = "collect_email"

    state["response"] = (

        "Certainly! I can help you find your account. "

        "For your security, I need to verify "
        "your identity first. "

        "May I have your registered email address?"

    )

    return state


# ===================================
# 7. COLLECT REGISTERED EMAIL
# ===================================

def collect_email(state, message, session_id):

    # Preserve typed email addresses.

    message = message.strip()

    if "@" in message and " " not in message:

        email = message.lower()

    else:

        # Convert spoken email into standard format.

        email = normalize_email(message)

    # Validate the email address.

    if not email or not validate_email(email):

        state["response"] = (

            "I could not understand your email address. "

            "Please provide it again."

        )

        return state

    # Request a verification code.

    result = request_verification(
        email,
        session_id
    )

    if not result["success"]:

        state["response"] = result["message"]

        return state

    # Store verification information.

    state["email"] = email

    state["challenge_id"] = result["challenge_id"]

    state["current_step"] = "collect_otp"

    state["response"] = result["message"]

    return state


# ===================================
# 8. COLLECT AND VERIFY OTP
# ===================================

def collect_otp(state, message, session_id):

    # Convert spoken digits into a six-digit code.

    otp = normalize_otp(message)

    if otp is None:

        state["response"] = (

            "Please provide your six-digit verification "
            "code, one digit at a time."

        )

        return state

    # Validate the verification code.

    result = verify_otp(

        state["challenge_id"],

        otp,

        session_id

    )

    # Successful identity verification.

    if result["success"]:

        customer = get_verified_customer(session_id)

        if customer:

            return complete_account_lookup(customer)

        clear_verification(session_id)

        state = initialize_identity_state()

        state["response"] = (

            "Verification could not be completed. "

            "Please try again."

        )

        return state

    # Incorrect code but retry attempts remain.

    if result["retry_allowed"]:

        state["response"] = result["message"]

        return state

    # OTP expired or maximum attempts reached.

    state = initialize_identity_state()

    state["response"] = result["message"]

    return state


# ===================================
# 9. RESEND VERIFICATION CODE
# ===================================

def resend_verification_code(state, session_id):

    if not state.get("email"):

        state["current_step"] = "collect_email"

        state["response"] = (

            "Please provide your registered "
            "email address."

        )

        return state

    result = request_verification(

        state["email"],

        session_id

    )

    if result["success"]:

        state["challenge_id"] = result["challenge_id"]

    state["response"] = result["message"]

    return state


# ===================================
# 10. CANCEL VERIFICATION
# ===================================

def cancel_identity_verification(session_id):

    # Remove pending OTP and verified session.

    clear_verification(session_id)

    state = initialize_identity_state()

    state["response"] = (

        "Identity verification has been cancelled. "

        "Is there anything else I can help you with?"

    )

    return state


# ===================================
# 11. PROCESS IDENTITY WORKFLOW
# ===================================

def process_identity_workflow(
    state,
    message,
    session_id
):

    state = state.copy()

    # Normalize conversational commands.

    command = message.lower().strip()

    command = command.rstrip(".,!?")

    command = " ".join(command.split())

    # -----------------------------------
    # HANDLE CANCELLATION
    # -----------------------------------

    cancel_commands = {

        "cancel",

        "stop",

        "cancel verification",

        "stop verification",

        "never mind"

    }

    if command in cancel_commands:

        return cancel_identity_verification(
            session_id
        )

    # -----------------------------------
    # HANDLE OTP RESEND
    # -----------------------------------

    resend_commands = {

        "resend",

        "resend code",

        "resend the code",

        "send again",

        "send a new code",

        "send the code again"

    }

    if (

        command in resend_commands

        and state["current_step"] == "collect_otp"

    ):

        return resend_verification_code(

            state,

            session_id

        )

    # -----------------------------------
    # ROUTE CURRENT WORKFLOW STEP
    # -----------------------------------

    if state["current_step"] == "collect_email":

        return collect_email(

            state,

            message,

            session_id

        )

    if state["current_step"] == "collect_otp":

        return collect_otp(

            state,

            message,

            session_id

        )

    return start_identity_verification(session_id)


# ===================================
# 12. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    from customer_database import (
        initialize_customer_database
    )

    initialize_customer_database()

    session_id = "identity-workflow-test"

    state = initialize_identity_state()

    print("=" * 50)

    print("CUSTOMER IDENTITY VERIFICATION")

    print("=" * 50)

    print("Type 'lookup' to begin.")

    print("Type 'exit' to close the program.")

    try:

        while True:

            message = input(
                "\nCustomer: "
            ).strip()

            if message.lower() == "exit":

                break

            # Continue active verification.

            if state["active_workflow"]:

                state = process_identity_workflow(

                    state,

                    message,

                    session_id

                )

            # Start account lookup.

            elif message.lower() in {

                "lookup",

                "account",

                "verify"

            }:

                state = start_identity_verification(

                    session_id

                )

            else:

                print(

                    "Agent: Type lookup to find your account."

                )

                continue

            # Display workflow response.

            print("\nAgent:", state["response"])

            print(

                "[WORKFLOW]",

                state["active_workflow"]

            )

            print(

                "[STEP]",

                state["current_step"]

            )

            print(

                "[VERIFIED]",

                state["verified"]

            )

    finally:

        clear_verification(session_id)

        print("\n[IDENTITY] Session closed.")