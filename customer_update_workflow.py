# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re

from typing import TypedDict

from customer_service import update_customer

from identity_service import (
    get_verified_customer,
    clear_verification
)

from identity_workflow import (
    IdentityWorkflowState,
    initialize_identity_state,
    start_identity_verification,
    process_identity_workflow
)

from speech_utils import normalize_phone_number

from customer_workflow import (
    normalize_customer_name,
    validate_customer_name
)


# ===================================
# 2. DEFINE UPDATE WORKFLOW STATE
# ===================================

class CustomerUpdateState(TypedDict):

    active_workflow: str
    current_step: str

    customer_id: str | None

    field_to_update: str | None
    new_value: str | None

    awaiting_confirmation: bool

    identity_workflow: IdentityWorkflowState

    update_success: bool
    response: str


# ===================================
# 3. INITIALIZE WORKFLOW STATE
# ===================================

def initialize_update_state():

    return {

        "active_workflow": "",

        "current_step": "",

        "customer_id": None,

        "field_to_update": None,

        "new_value": None,

        "awaiting_confirmation": False,

        "identity_workflow":
            initialize_identity_state(),

        "update_success": False,

        "response": ""

    }


# ===================================
# 4. NORMALIZE CUSTOMER COMMAND
# ===================================

def normalize_command(message):

    message = message.lower().strip()

    message = message.replace("’", "'")

    message = re.sub(
        r"[,!.?]+",
        " ",
        message
    )

    return " ".join(message.split())


# ===================================
# 5. IDENTIFY FIELD TO UPDATE
# ===================================

def detect_update_field(message):

    message = normalize_command(message)

    fields = []

    if re.search(
        r"\b(?:phone|mobile|telephone)\b",
        message
    ):

        fields.append("phone")

    if re.search(r"\bname\b", message):

        fields.append("name")

    if re.search(
        r"\b(?:email|e-mail)\b",
        message
    ):

        fields.append("email")

    # Only allow one field per update.

    if len(fields) == 1:

        return fields[0]

    return None


# ===================================
# 6. ASK FOR NEW INFORMATION
# ===================================

def ask_for_new_value(state):

    field = state["field_to_update"]

    state["new_value"] = None

    state["awaiting_confirmation"] = False

    if field == "email":

        state = initialize_update_state()

        state["response"] = (
            "Email address changes require additional "
            "verification and are not currently supported. "
            "Is there anything else I can help you with?"
        )

        return state

    if field == "name":

        state["current_step"] = "collect_value"

        state["response"] = (
            "What is your new full name?"
        )

    elif field == "phone":

        state["current_step"] = "collect_value"

        state["response"] = (
            "What is your new phone number?"
        )

    else:

        state["current_step"] = "select_field"

        state["response"] = (
            "Would you like to update your name "
            "or phone number?"
        )

    return state


# ===================================
# 7. START CUSTOMER UPDATE
# ===================================

def start_customer_update(message, session_id):

    state = initialize_update_state()

    state["active_workflow"] = "customer_update"

    state["field_to_update"] = detect_update_field(
        message
    )

    # -----------------------------------
    # CHECK EXISTING VERIFIED IDENTITY
    # -----------------------------------

    customer = get_verified_customer(session_id)

    if customer:

        state["customer_id"] = (
            customer["customer_id"]
        )

        return ask_for_new_value(state)

    # -----------------------------------
    # START IDENTITY VERIFICATION
    # -----------------------------------

    identity_state = start_identity_verification(
        session_id
    )

    state["identity_workflow"] = identity_state

    state["current_step"] = "verify_identity"

    state["response"] = identity_state["response"]

    return state


# ===================================
# 8. VERIFY CUSTOMER IDENTITY
# ===================================

def verify_customer_identity(
    state,
    message,
    session_id
):

    identity_state = process_identity_workflow(

        state["identity_workflow"],

        message,

        session_id

    )

    state["identity_workflow"] = identity_state

    # Check actual verified session rather than
    # trusting the workflow's verified flag alone.

    customer = get_verified_customer(session_id)

    if customer:

        state["customer_id"] = (
            customer["customer_id"]
        )

        state["identity_workflow"] = (
            initialize_identity_state()
        )

        return ask_for_new_value(state)

    # Verification is still in progress.

    if identity_state["active_workflow"]:

        state["response"] = (
            identity_state["response"]
        )

        return state

    # Verification failed, expired or was cancelled.

    state = initialize_update_state()

    state["response"] = (
        identity_state["response"]
    )

    return state


# ===================================
# 9. SELECT FIELD TO UPDATE
# ===================================

def select_update_field(state, message):

    field = detect_update_field(message)

    if field is None:

        state["response"] = (
            "Please select one field: "
            "name or phone number."
        )

        return state

    state["field_to_update"] = field

    return ask_for_new_value(state)


# ===================================
# 10. COLLECT NEW INFORMATION
# ===================================

def collect_new_value(state, message):

    field = state["field_to_update"]

    # -----------------------------------
    # VALIDATE NEW NAME
    # -----------------------------------

    if field == "name":

        value = normalize_customer_name(message)

        if not validate_customer_name(value):

            state["response"] = (
                "Please provide a valid full name."
            )

            return state

    # -----------------------------------
    # VALIDATE NEW PHONE NUMBER
    # -----------------------------------

    elif field == "phone":

        value = normalize_phone_number(message)

        if not value:

            state["response"] = (
                "I could not understand your phone "
                "number. Please repeat it, "
                "one digit at a time."
            )

            return state

    else:

        return ask_for_new_value(state)

    # -----------------------------------
    # STORE PROPOSED CHANGE
    # -----------------------------------

    state["new_value"] = value

    state["current_step"] = "confirm_update"

    state["awaiting_confirmation"] = True

    # Display values in a format that our
    # existing TTS formatting supports.

    label = (
        "Phone number"
        if field == "phone"
        else "Name"
    )

    state["response"] = (

        f"Please confirm your new information. "

        f"{label}: {value}. "

        "Do you confirm this change?"

    )

    return state


# ===================================
# 11. EXECUTE CONFIRMED UPDATE
# ===================================

def execute_customer_update(state, session_id):

    # -----------------------------------
    # RECHECK VERIFIED CUSTOMER
    # -----------------------------------

    customer = get_verified_customer(session_id)

    if (

        not customer

        or customer["customer_id"]
        != state["customer_id"]

    ):

        state = initialize_update_state()

        state["response"] = (

            "Your identity verification is no longer "
            "valid. No changes were made. "

            "Please start the update again."

        )

        return state

    # -----------------------------------
    # CHECK UPDATE STATE
    # -----------------------------------

    field = state["field_to_update"]

    value = state["new_value"]

    if (

        state["active_workflow"] != "customer_update"

        or state["current_step"] != "confirm_update"

        or not state["awaiting_confirmation"]

        or field not in {"name", "phone"}

        or not value

    ):

        state = initialize_update_state()

        state["response"] = (
            "The update request is invalid. "
            "No changes were made."
        )

        return state

    # -----------------------------------
    # UPDATE AUTHORIZED CUSTOMER RECORD
    # -----------------------------------

    customer_id = customer["customer_id"]

    if field == "name":

        result = update_customer(

            customer_id,

            name=value

        )

    else:

        result = update_customer(

            customer_id,

            phone=value

        )

    # -----------------------------------
    # HANDLE UPDATE RESULT
    # -----------------------------------

    state = initialize_update_state()

    if result["success"]:

        state["update_success"] = True

        state["customer_id"] = customer_id

        label = (
            "phone number"
            if field == "phone"
            else "name"
        )

        state["response"] = (

            f"Your {label} has been updated "
            "successfully. "

            "Is there anything else I can help you with?"

        )

    else:

        state["response"] = (

            "I could not update your information. "

            "Please try again later."

        )

    return state


# ===================================
# 12. HANDLE CUSTOMER CONFIRMATION
# ===================================

def confirm_customer_update(
    state,
    message,
    session_id
):

    command = normalize_command(message)

    confirmation_commands = {

        "yes",
        "confirm",
        "yes confirm",
        "yes please",
        "correct",
        "that's correct",
        "go ahead",
        "proceed",
        "i confirm"

    }

    rejection_commands = {

        "no",
        "incorrect",
        "that's wrong",
        "not correct",
        "no thanks",
        "change it"

    }

    # Execute only after explicit confirmation.

    if command in confirmation_commands:

        return execute_customer_update(

            state,

            session_id

        )

    # Allow customer to correct information.

    if command in rejection_commands:

        return ask_for_new_value(state)

    state["response"] = (

        "Please say yes to confirm, "

        "no to change the information, "

        "or cancel to stop the update."

    )

    return state


# ===================================
# 13. CANCEL CUSTOMER UPDATE
# ===================================

def cancel_customer_update(state, session_id):

    # Clear unfinished verification requests.

    if state["current_step"] == "verify_identity":

        clear_verification(session_id)

    state = initialize_update_state()

    state["response"] = (

        "Your update request has been cancelled. "

        "No changes were made. "

        "Is there anything else I can help you with?"

    )

    return state


# ===================================
# 14. PROCESS UPDATE WORKFLOW
# ===================================

def process_customer_update(
    state,
    message,
    session_id
):

    state = state.copy()

    command = normalize_command(message)

    # -----------------------------------
    # HANDLE CANCELLATION
    # -----------------------------------

    cancellation_commands = {

        "cancel",
        "stop",
        "cancel update",
        "stop update",
        "cancel verification",
        "never mind"

    }

    if command in cancellation_commands:

        return cancel_customer_update(

            state,

            session_id

        )

    # -----------------------------------
    # ROUTE CURRENT WORKFLOW STEP
    # -----------------------------------

    step = state["current_step"]

    if step == "verify_identity":

        return verify_customer_identity(

            state,

            message,

            session_id

        )

    if step == "select_field":

        return select_update_field(
            state,
            message
        )

    if step == "collect_value":

        return collect_new_value(
            state,
            message
        )

    if step == "confirm_update":

        return confirm_customer_update(

            state,

            message,

            session_id

        )

    return start_customer_update(

        message,

        session_id

    )


# ===================================
# 15. INDEPENDENT WORKFLOW TEST
# ===================================

if __name__ == "__main__":

    from uuid import uuid4

    from customer_database import (
        initialize_customer_database
    )

    initialize_customer_database()

    session_id = str(uuid4())

    state = initialize_update_state()

    print("=" * 50)

    print("CUSTOMER PROFILE UPDATE TEST")

    print("=" * 50)

    print("Available operations:")

    print("1. Update name")

    print("2. Update phone number")

    print("Type 'exit' to close.")

    try:

        while True:

            message = input(
                "\nCustomer: "
            ).strip()

            if message.lower() == "exit":

                break

            if not message:

                continue

            if state["active_workflow"]:

                state = process_customer_update(

                    state,

                    message,

                    session_id

                )

            else:

                state = start_customer_update(

                    message,

                    session_id

                )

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

                "[FIELD]",

                state["field_to_update"]

            )

            print(

                "[UPDATE SUCCESS]",

                state["update_success"]

            )

    finally:

        clear_verification(session_id)

        print("\n[SESSION] Closed.")