# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re

from typing import TypedDict

# Import customer registration service.

from customer_service import create_customer

# Import database initialization.

from customer_database import (
    initialize_customer_database
)

# Import speech normalization functions.

from speech_utils import (
    normalize_email,
    normalize_phone_number
)


# ===================================
# 2. DEFINE CUSTOMER WORKFLOW STATE
# ===================================

class CustomerWorkflowState(TypedDict):

    active_workflow: str

    current_step: str

    customer_name: str | None

    customer_email: str | None

    customer_phone: str | None

    awaiting_confirmation: bool

    response: str

    registration_success: bool

    customer_id: str | None


# ===================================
# 3. INITIALIZE WORKFLOW STATE
# ===================================

def initialize_customer_state():

    return CustomerWorkflowState(

        active_workflow="",

        current_step="idle",

        customer_name=None,

        customer_email=None,

        customer_phone=None,

        awaiting_confirmation=False,

        response="",

        registration_success=False,

        customer_id=None

    )


# ===================================
# 4. DEFINE CONTROL COMMANDS
# ===================================

CONFIRMATION_WORDS = {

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


CANCELLATION_WORDS = {

    "cancel",

    "stop",

    "cancel registration",

    "stop registration",

    "never mind",

    "nevermind",

    "i want to cancel",

    "forget it"

}


SKIP_WORDS = {

    "skip",

    "no",

    "none",

    "not now",

    "no phone number",

    "i don't have one",

    "i don't have a phone number",

    "i prefer not to provide it"

}


REJECTION_WORDS = {

    "no",

    "incorrect",

    "not correct",

    "that's wrong",

    "no thanks",

    "change information"

}


# ===================================
# 5. NORMALIZE CONTROL COMMANDS
# ===================================

def normalize_command(message):

    cleaned = message.lower().strip()

    cleaned = cleaned.replace("’", "'")

    # Replace punctuation with spaces.

    cleaned = re.sub(r"[,!.?]+", " ", cleaned)

    # Normalize multiple spaces.

    cleaned = re.sub(r"\s+", " ", cleaned)

    return cleaned.strip()


# ===================================
# 6. START CUSTOMER REGISTRATION
# ===================================

def start_registration():

    # Create a fresh workflow state.

    state = initialize_customer_state()

    # Activate customer registration.

    state["active_workflow"] = (
        "customer_registration"
    )

    # Start by collecting the name.

    state["current_step"] = "collect_name"

    state["response"] = (

        "Certainly! I can help you register "
        "as a new customer. "

        "May I have your full name?"

    )

    return state


# ===================================
# 7. CANCEL CUSTOMER REGISTRATION
# ===================================

def cancel_registration():

    # Clear all collected information.

    state = initialize_customer_state()

    state["response"] = (

        "Your registration has been cancelled. "

        "No customer account was created. "

        "Is there anything else I can help you with?"

    )

    return state


# ===================================
# 8. NORMALIZE CUSTOMER NAME
# ===================================

def normalize_customer_name(message):

    # Remove unnecessary spaces.

    name = message.strip()

    # Remove introductory phrases.

    name = re.sub(

        r"^(?:my name is|"
        r"i am|"
        r"i'm|"
        r"this is|"
        r"it is)\s+",

        "",

        name,

        flags=re.IGNORECASE

    )

    # Remove sentence-ending punctuation.

    name = name.strip(".,!? ")

    # Normalize multiple spaces.

    name = re.sub(r"\s+", " ", name)

    return name


# ===================================
# 9. VALIDATE CUSTOMER NAME
# ===================================

def validate_customer_name(name):

    if not name:

        return False

    if len(name) < 2 or len(name) > 100:

        return False

    # Require at least one alphabetic character.

    if not any(char.isalpha() for char in name):

        return False

    # Allow letters, spaces, hyphens,
    # periods and apostrophes.

    allowed_characters = " -.'’"

    if not all(

        char.isalpha()
        or char in allowed_characters

        for char in name

    ):

        return False

    # Reject obvious control commands.

    if normalize_command(name) in (

        CONFIRMATION_WORDS
        | CANCELLATION_WORDS
        | SKIP_WORDS

    ):

        return False

    return True


# ===================================
# 10. COLLECT CUSTOMER NAME
# ===================================

def collect_name(state, message):

    name = normalize_customer_name(message)

    # Validate collected information.

    if not validate_customer_name(name):

        state["response"] = (

            "I couldn't recognize your name. "

            "Could you please provide your "
            "full name again?"

        )

        return state

    # Store customer name.

    state["customer_name"] = name

    # Move to the next step.

    state["current_step"] = "collect_email"

    state["response"] = (

        f"Thank you, {name}. "

        "What is your email address?"

    )

    return state


# ===================================
# 11. COLLECT CUSTOMER EMAIL
# ===================================

def collect_email(state, message):

    # Convert spoken email into
    # a standard email address.

    email = normalize_email(message)

    # Check whether normalization succeeded.

    if email is None:

        state["response"] = (

            "I couldn't recognize a valid "
            "email address. "

            "Could you please repeat it?"

        )

        return state

    # Store normalized email.

    state["customer_email"] = email

    # Move to phone number collection.

    state["current_step"] = "collect_phone"

    state["response"] = (

        "Thank you. "

        "What is your phone number? "

        "You can also say skip if you "
        "prefer not to provide one."

    )

    return state


# ===================================
# 12. GENERATE CONFIRMATION MESSAGE
# ===================================

def generate_confirmation_message(state):

    name = state["customer_name"]

    email = state["customer_email"]

    phone = state["customer_phone"]

    if phone is None:

        phone = "Not provided"

    return (

        "Please confirm your registration details. "

        f"Name: {name}. "

        f"Email: {email}. "

        f"Phone number: {phone}. "

        "Would you like me to create "
        "your customer account?"

    )


# ===================================
# 13. COLLECT CUSTOMER PHONE NUMBER
# ===================================

def collect_phone(state, message):

    command = normalize_command(message)

    # -----------------------------------
    # HANDLE OPTIONAL PHONE NUMBER
    # -----------------------------------

    if command in SKIP_WORDS:

        state["customer_phone"] = None

    else:

        # Normalize spoken phone number.

        phone = normalize_phone_number(message)

        if phone is None:

            state["response"] = (

                "I couldn't recognize your "
                "phone number. "

                "Could you please repeat it, "

                "or say skip?"

            )

            return state

        # Store normalized phone number.

        state["customer_phone"] = phone


    # -----------------------------------
    # MOVE TO CONFIRMATION STEP
    # -----------------------------------

    state["current_step"] = (
        "confirm_registration"
    )

    state["awaiting_confirmation"] = True

    state["response"] = (
        generate_confirmation_message(state)
    )

    return state


# ===================================
# 14. EXECUTE CUSTOMER REGISTRATION
# ===================================

def execute_registration(state):

    # Ensure the workflow is at the correct
    # stage before executing a database write.

    if (
        state["active_workflow"]
        != "customer_registration"

        or state["current_step"]
        != "execute_registration"

        or state["awaiting_confirmation"]
    ):

        state["response"] = (

            "Registration cannot proceed "
            "without confirmation."

        )

        return state


    # -----------------------------------
    # VALIDATE REQUIRED INFORMATION
    # -----------------------------------

    if (
        not state["customer_name"]

        or not state["customer_email"]
    ):

        state = initialize_customer_state()

        state["response"] = (

            "Some required information is missing. "

            "Please restart your registration."

        )

        return state


    # -----------------------------------
    # CALL CUSTOMER SERVICE
    # -----------------------------------

    result = create_customer(

        name=state["customer_name"],

        email=state["customer_email"],

        phone=state["customer_phone"]

    )


    # -----------------------------------
    # HANDLE SUCCESSFUL REGISTRATION
    # -----------------------------------

    if result["success"]:

        customer = result["customer"]

        customer_id = customer["customer_id"]

        name = customer["name"]

        # Clear temporary registration data.

        completed_state = (
            initialize_customer_state()
        )

        completed_state["registration_success"] = True

        completed_state["customer_id"] = customer_id

        completed_state["response"] = (

            f"Thank you, {name}. "

            "Your customer account has been "
            "created successfully. "

            f"Your customer ID is {customer_id}. "

            "Is there anything else I can "
            "help you with?"

        )

        return completed_state


    # -----------------------------------
    # HANDLE UNSUCCESSFUL REGISTRATION
    # -----------------------------------

    error_message = result["message"]

    print("[REGISTRATION ERROR]", error_message)

    # Allow the customer to provide
    # a different email if it already exists.

    if "already exist" in error_message.lower():

        state["customer_email"] = None

        state["current_step"] = "collect_email"

        state["awaiting_confirmation"] = False

        state["response"] = (

            "Registration could not be completed "
            "with that email address. "

            "Please provide another email address "
            "or say cancel."

        )

        return state

    # Reset workflow after other failures.

    failed_state = initialize_customer_state()

    failed_state["response"] = (

        "I'm sorry, I couldn't complete "
        "your registration at this time. "

        "Please try again later."

    )

    return failed_state


# ===================================
# 15. HANDLE CUSTOMER CONFIRMATION
# ===================================

def confirm_registration(state, message):

    command = normalize_command(message)


    # -----------------------------------
    # HANDLE POSITIVE CONFIRMATION
    # -----------------------------------

    if command in CONFIRMATION_WORDS:

        state["awaiting_confirmation"] = False

        state["current_step"] = (
            "execute_registration"
        )

        # Execute the database operation.

        return execute_registration(state)


    # -----------------------------------
    # HANDLE REJECTED INFORMATION
    # -----------------------------------

    if command in REJECTION_WORDS:

        # Restart information collection.

        new_state = start_registration()

        new_state["response"] = (

            "No problem. "

            "Let's collect your information again. "

            "May I have your full name?"

        )

        return new_state


    # -----------------------------------
    # HANDLE AMBIGUOUS CONFIRMATION
    # -----------------------------------

    state["response"] = (

        "Please say yes to confirm your "
        "registration, "

        "no to change your information, "

        "or cancel to stop registration."

    )

    return state


# ===================================
# 16. DEFINE WORKFLOW HANDLERS
# ===================================

WORKFLOW_HANDLERS = {

    "collect_name": collect_name,

    "collect_email": collect_email,

    "collect_phone": collect_phone,

    "confirm_registration": confirm_registration

}


# ===================================
# 17. PROCESS CUSTOMER WORKFLOW MESSAGE
# ===================================

def process_customer_workflow(state, message):

    # Copy the state so the original state
    # is not directly modified.

    state = state.copy()

    message = message.strip()

    command = normalize_command(message)


    # -----------------------------------
    # HANDLE CANCELLATION AT ANY STEP
    # -----------------------------------

    if command in CANCELLATION_WORDS:

        return cancel_registration()


    # -----------------------------------
    # CHECK ACTIVE WORKFLOW
    # -----------------------------------

    if state["active_workflow"] != (

        "customer_registration"

    ):

        state["response"] = (

            "There is no active customer "
            "registration."

        )

        return state


    # -----------------------------------
    # REJECT EMPTY CUSTOMER MESSAGES
    # -----------------------------------

    if not message:

        state["response"] = (

            "I didn't receive your response. "

            "Could you please repeat it?"

        )

        return state


    # -----------------------------------
    # DETERMINE CURRENT WORKFLOW STEP
    # -----------------------------------

    current_step = state["current_step"]

    handler = WORKFLOW_HANDLERS.get(current_step)


    # -----------------------------------
    # EXECUTE CORRESPONDING HANDLER
    # -----------------------------------

    if handler is not None:

        return handler(state, message)


    # -----------------------------------
    # HANDLE UNKNOWN WORKFLOW STATE
    # -----------------------------------

    state = initialize_customer_state()

    state["response"] = (

        "An unexpected workflow error occurred. "

        "Please restart your registration."

    )

    return state


# ===================================
# 18. DISPLAY WORKFLOW STATE
# ===================================

def display_workflow_state(state):

    # Avoid printing email and phone
    # information in debug logs.

    print("\n[WORKFLOW STATE]")

    print(
        "Active workflow:",
        state["active_workflow"]
    )

    print(
        "Current step:",
        state["current_step"]
    )

    print(
        "Name collected:",
        bool(state["customer_name"])
    )

    print(
        "Email collected:",
        bool(state["customer_email"])
    )

    print(
        "Phone collected:",
        bool(state["customer_phone"])
    )

    print(
        "Awaiting confirmation:",
        state["awaiting_confirmation"]
    )

    print(
        "Registration success:",
        state["registration_success"]
    )

    print("-" * 50)


# ===================================
# 19. INDEPENDENT WORKFLOW TESTING
# ===================================

if __name__ == "__main__":

    # Ensure the customer table exists.

    initialize_customer_database()

    print("=" * 60)

    print("CUSTOMER REGISTRATION WORKFLOW")

    print("=" * 60)

    print("Use fictional customer information.")

    print("Type 'register' to start registration.")

    print("Type 'cancel' to cancel registration.")

    print("Type 'exit' to stop the program.")


    # Initialize conversation state.

    state = initialize_customer_state()


    # -----------------------------------
    # START CONVERSATION LOOP
    # -----------------------------------

    while True:

        message = input("\nCustomer: ").strip()

        command = normalize_command(message)

        if command == "exit":

            print("Customer workflow stopped.")

            break


        # Start a new registration workflow.

        if (
            command == "register"

            and not state["active_workflow"]
        ):

            state = start_registration()


        # Continue existing registration.

        elif state["active_workflow"]:

            state = process_customer_workflow(

                state,

                message

            )


        else:

            print(

                "Agent: Type 'register' to "
                "begin registration."

            )

            continue


        # Display agent response.

        print("\nAgent:", state["response"])


        # Display workflow state.

        display_workflow_state(state)