# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re
import sqlite3

from typing import TypedDict

from ticket_service import (
    create_ticket,
    get_ticket,
    get_customer_tickets,
    classify_issue,
    determine_priority
)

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


# ===================================
# 2. DEFINE WORKFLOW STATE
# ===================================

class TicketWorkflowState(TypedDict):

    active_workflow: str
    current_step: str

    operation: str

    customer_id: str | None

    ticket_id: str | None

    description: str | None

    category: str | None

    priority: str | None

    awaiting_confirmation: bool

    identity_workflow: IdentityWorkflowState

    ticket_success: bool

    response: str


# ===================================
# 3. INITIALIZE TICKET STATE
# ===================================

def initialize_ticket_state():

    return {

        "active_workflow": "",

        "current_step": "",

        "operation": "",

        "customer_id": None,

        "ticket_id": None,

        "description": None,

        "category": None,

        "priority": None,

        "awaiting_confirmation": False,

        "identity_workflow":
            initialize_identity_state(),

        "ticket_success": False,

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
# 5. DETECT TICKET OPERATION
# ===================================

def detect_ticket_operation(message):

    message = normalize_command(message)
    
    # List all customer tickets.

    list_patterns = [

        r"\bmy support tickets\b",

        r"\bmy tickets\b",

        r"\blist tickets\b",

        r"\ball tickets\b"

        r"\b(?:my )?latest ticket\b",

        r"\bmost recent ticket\b",

    ]

    if any(
        re.search(pattern, message)
        for pattern in list_patterns
    ):

        return "list"


    # Retrieve ticket status.

    status_patterns = [

        r"\bticket status\b",

        r"\bstatus of my ticket\b",

        r"\bstatus of my support ticket\b",

        r"\bcheck my ticket\b",

        r"\btrack my ticket\b",

        r"\bcheck support ticket\b",

        r"\btkt-[a-f0-9]{12}\b"

    ]

    if any(
        re.search(pattern, message)
        for pattern in status_patterns
    ):

        return "lookup"


    # Default operation is ticket creation.

    return "create"


# ===================================
# 6. NORMALIZE TICKET ID
# ===================================

def normalize_ticket_id(message):

    # Accept standard ticket IDs such as
    # TKT-A12B34C56D78.

    match = re.search(

        r"\bTKT[\s-]*([A-F0-9]{12})\b",

        message,

        flags=re.IGNORECASE

    )

    if match:

        return "TKT-" + match.group(1).upper()

    # Accept the twelve-character suffix.

    cleaned = message.strip().upper()

    if re.fullmatch(
        r"[A-F0-9]{12}",
        cleaned
    ):

        return "TKT-" + cleaned

    return None


# ===================================
# 7. CHECK CUSTOMER AUTHORIZATION
# ===================================

def is_customer_authorized(state, session_id):

    customer = get_verified_customer(session_id)

    if not customer:

        return False

    return (
        customer["customer_id"]
        == state["customer_id"]
    )


# ===================================
# 8. COMPLETE TICKET WORKFLOW
# ===================================

def finish_workflow(
    response,
    success=False,
    ticket_id=None
):

    state = initialize_ticket_state()

    state["response"] = response

    state["ticket_success"] = success

    state["ticket_id"] = ticket_id

    return state


# ===================================
# 9. START TICKET WORKFLOW
# ===================================

def start_ticket_workflow(message, session_id):

    state = initialize_ticket_state()

    state["active_workflow"] = "support_ticket"

    state["operation"] = detect_ticket_operation(
        message
    )

    state["ticket_id"] = normalize_ticket_id(
        message
    )

    # -----------------------------------
    # CHECK EXISTING VERIFIED SESSION
    # -----------------------------------

    customer = get_verified_customer(session_id)

    if customer:

        state["customer_id"] = (
            customer["customer_id"]
        )

        return begin_ticket_operation(
            state,
            session_id
        )

    # -----------------------------------
    # REQUEST IDENTITY VERIFICATION
    # -----------------------------------

    identity_state = start_identity_verification(
        session_id
    )

    state["identity_workflow"] = identity_state

    state["current_step"] = "verify_identity"

    state["response"] = (

        "Certainly, I can help with your support request. "

        "For your security, I need to verify "
        "your identity first. "

        "May I have your registered email address?"

    )

    return state


# ===================================
# 10. VERIFY CUSTOMER IDENTITY
# ===================================

def verify_ticket_customer(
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

    customer = get_verified_customer(session_id)

    # Successful verification.

    if customer:

        state["customer_id"] = (
            customer["customer_id"]
        )

        state["identity_workflow"] = (
            initialize_identity_state()
        )

        return begin_ticket_operation(

            state,

            session_id

        )

    # Verification still in progress.

    if identity_state["active_workflow"]:

        state["response"] = (
            identity_state["response"]
        )

        return state

    # Verification failed or was cancelled.

    return finish_workflow(
        identity_state["response"]
    )


# ===================================
# 11. BEGIN REQUESTED OPERATION
# ===================================

def begin_ticket_operation(state, session_id):

    if not is_customer_authorized(
        state,
        session_id
    ):

        return finish_workflow(

            "Customer verification is required. "
            "Please start your request again."

        )

    operation = state["operation"]

    # -----------------------------------
    # CREATE SUPPORT TICKET
    # -----------------------------------

    if operation == "create":

        state["current_step"] = (
            "collect_description"
        )

        state["response"] = (

            "Please describe the problem "
            "you are experiencing."

        )

        return state

    # -----------------------------------
    # RETRIEVE SUPPORT TICKET
    # -----------------------------------

    if operation == "lookup":

        if state["ticket_id"]:

            return retrieve_ticket_status(

                state,

                session_id

            )

        state["current_step"] = (
            "collect_ticket_id"
        )

        state["response"] = (

            "Please provide your support ticket ID. "

            "You can also say latest ticket "
            "to check your most recent ticket."

        )

        return state

    # -----------------------------------
    # LIST CUSTOMER TICKETS
    # -----------------------------------

    if operation == "list":

        return list_customer_tickets(

            state,

            session_id

        )

    return finish_workflow(

        "I could not identify your support request."

    )


# ===================================
# 12. COLLECT ISSUE DESCRIPTION
# ===================================

def collect_issue_description(state, message):

    description = message.strip()

    if len(description) < 10:

        state["response"] = (

            "Could you please describe "
            "the problem in more detail?"

        )

        return state

    if len(description) > 2000:

        state["response"] = (

            "Your description is too long. "

            "Please provide a shorter summary."

        )

        return state

    # Automatically categorize the issue.

    category = classify_issue(description)

    priority = determine_priority(description)

    state["description"] = description

    state["category"] = category

    state["priority"] = priority

    state["current_step"] = (
        "confirm_ticket"
    )

    state["awaiting_confirmation"] = True

    readable_category = category.replace(
        "_", " "
    )

    state["response"] = (

        "Let me confirm your support request. "

        f"Issue: {description}. "

        f"Category: {readable_category}. "

        f"Priority: {priority}. "

        "Would you like me to create "
        "a support ticket for this issue?"

    )

    return state


# ===================================
# 13. EXECUTE TICKET CREATION
# ===================================

def execute_ticket_creation(
    state,
    session_id
):

    # Recheck identity before writing
    # anything to the database.

    if not is_customer_authorized(
        state,
        session_id
    ):

        return finish_workflow(

            "Your verification is no longer valid. "

            "No ticket was created. "

            "Please start the request again."

        )

    # Ensure that confirmation is pending.

    if (

        state["active_workflow"] != "support_ticket"

        or state["current_step"] != "confirm_ticket"

        or not state["awaiting_confirmation"]

        or not state["description"]

    ):

        return finish_workflow(

            "Invalid ticket request. "
            "No ticket was created."

        )

    # Create the actual database record.

    result = create_ticket(

        session_id=session_id,

        description=state["description"],

        confirmed=True

    )

    if not result["success"]:

        return finish_workflow(

            result["message"]

        )

    ticket_id = result["ticket_id"]

    response = (

        "Your support ticket has been "
        "created successfully. "

        f"Your ticket ID is {ticket_id}. "

        f"The current status is {result['status']}. "

        "Is there anything else I can help you with?"

    )

    return finish_workflow(

        response,

        success=True,

        ticket_id=ticket_id

    )


# ===================================
# 14. HANDLE TICKET CONFIRMATION
# ===================================

def confirm_ticket_creation(
    state,
    message,
    session_id
):

    command = normalize_command(message)

    confirmation_commands = {

        "yes",

        "yes confirm",

        "confirm",

        "yes please",

        "correct",

        "that's correct",

        "go ahead",

        "create ticket",

        "create the ticket"

    }

    rejection_commands = {

        "no",

        "incorrect",

        "that's wrong",

        "change it"

    }

    # Create ticket only after confirmation.

    if command in confirmation_commands:

        return execute_ticket_creation(

            state,

            session_id

        )

    # Allow correction of issue description.

    if command in rejection_commands:

        state["current_step"] = (
            "collect_description"
        )

        state["awaiting_confirmation"] = False

        state["description"] = None

        state["category"] = None

        state["priority"] = None

        state["response"] = (

            "Please describe your issue again."

        )

        return state

    # Ambiguous confirmation.

    state["response"] = (

        "Please say yes to create the ticket, "

        "no to change the description, "

        "or cancel to stop."

    )

    return state


# ===================================
# 15. FORMAT TICKET INFORMATION
# ===================================

def format_ticket_information(ticket):

    status = ticket["status"].replace(
        "_", " "
    )

    return (

        f"Ticket ID: {ticket['ticket_id']}. "

        f"Subject: {ticket['subject']}. "

        f"Status: {status}. "

        f"Priority: {ticket['priority']}."

    )


# ===================================
# 16. RETRIEVE TICKET STATUS
# ===================================

def retrieve_ticket_status(
    state,
    session_id
):

    if not is_customer_authorized(
        state,
        session_id
    ):

        return finish_workflow(

            "Your identity verification has expired. "

            "Please verify again."

        )

    try:

        ticket = get_ticket(

            session_id,

            state["ticket_id"]

        )

    except sqlite3.Error:

        return finish_workflow(

            "I could not retrieve your ticket. "

            "Please try again later."

        )

    if not ticket:

        state["current_step"] = (
            "collect_ticket_id"
        )

        state["ticket_id"] = None

        state["response"] = (

            "I could not find that ticket "
            "in your account. "

            "Please provide another ticket ID."

        )

        return state

    response = (

        format_ticket_information(ticket)

        + " Is there anything else "
        "I can help you with?"

    )

    return finish_workflow(

        response,

        success=True,

        ticket_id=ticket["ticket_id"]

    )


# ===================================
# 17. COLLECT TICKET ID
# ===================================

def collect_ticket_id(
    state,
    message,
    session_id
):

    command = normalize_command(message)

    # Voice-friendly lookup.

    latest_commands = {

        "latest ticket",

        "my latest ticket",

        "most recent ticket",

        "last ticket"

    }

    if command in latest_commands:

        if not is_customer_authorized(
            state,
            session_id
        ):

            return finish_workflow(

                "Please verify your identity again."

            )

        try:

            tickets = get_customer_tickets(
                session_id
            )

        except sqlite3.Error:

            return finish_workflow(

                "Unable to retrieve your tickets."

            )

        if tickets is None:

            return finish_workflow(

                "Customer verification is required."

            )

        if not tickets:

            return finish_workflow(

                "You do not have any support tickets."

            )

        # Tickets are ordered newest first.

        state["ticket_id"] = tickets[0]["ticket_id"]

        return retrieve_ticket_status(

            state,

            session_id

        )

    # Normalize a manually provided ticket ID.

    ticket_id = normalize_ticket_id(message)

    if not ticket_id:

        state["response"] = (

            "I could not understand the ticket ID. "

            "Please enter the ticket ID or "
            "say latest ticket."

        )

        return state

    state["ticket_id"] = ticket_id

    return retrieve_ticket_status(

        state,

        session_id

    )


# ===================================
# 18. LIST CUSTOMER TICKETS
# ===================================

def list_customer_tickets(
    state,
    session_id
):

    if not is_customer_authorized(
        state,
        session_id
    ):

        return finish_workflow(

            "Customer verification is required."

        )

    try:

        tickets = get_customer_tickets(
            session_id
        )

    except sqlite3.Error:

        return finish_workflow(

            "Unable to retrieve your support tickets."

        )

    if tickets is None:

        return finish_workflow(

            "Please verify your identity again."

        )

    if not tickets:

        return finish_workflow(

            "You do not have any support tickets. "

            "Is there anything else "
            "I can help you with?",

            success=True

        )

    # Keep spoken responses reasonably short.

    recent_tickets = tickets[:3]

    response_parts = [

        f"You have {len(tickets)} support tickets. "

        f"Here are your {len(recent_tickets)} "
        "most recent tickets."

    ]

    for index, ticket in enumerate(
        recent_tickets,
        start=1
    ):

        response_parts.append(

            f"Ticket {index}. "

            + format_ticket_information(ticket)

        )

    response_parts.append(

        "Is there anything else "
        "I can help you with?"

    )

    return finish_workflow(

        " ".join(response_parts),

        success=True

    )


# ===================================
# 19. CANCEL TICKET WORKFLOW
# ===================================

def cancel_ticket_workflow(
    state,
    session_id
):

    # Clear unfinished verification requests.

    if state["current_step"] == "verify_identity":

        clear_verification(session_id)

    return finish_workflow(

        "Your support request has been cancelled. "

        "No new ticket was created. "

        "Is there anything else "
        "I can help you with?"

    )


# ===================================
# 20. PROCESS TICKET WORKFLOW
# ===================================

def process_ticket_workflow(
    state,
    message,
    session_id
):

    state = state.copy()

    command = normalize_command(message)

    cancellation_commands = {

        "cancel",

        "stop",

        "cancel ticket",

        "cancel request",

        "cancel verification",

        "never mind"

    }

    # -----------------------------------
    # HANDLE CANCELLATION
    # -----------------------------------

    if command in cancellation_commands:

        return cancel_ticket_workflow(

            state,

            session_id

        )

    step = state["current_step"]

    # -----------------------------------
    # VERIFY CUSTOMER
    # -----------------------------------

    if step == "verify_identity":

        return verify_ticket_customer(

            state,

            message,

            session_id

        )

    # Require valid verification for all
    # remaining customer-specific operations.

    if not is_customer_authorized(
        state,
        session_id
    ):

        return finish_workflow(

            "Your identity verification has expired. "

            "Please start your request again."

        )

    # -----------------------------------
    # ROUTE WORKFLOW STEPS
    # -----------------------------------

    if step == "collect_description":

        return collect_issue_description(

            state,

            message

        )

    if step == "confirm_ticket":

        return confirm_ticket_creation(

            state,

            message,

            session_id

        )

    if step == "collect_ticket_id":

        return collect_ticket_id(

            state,

            message,

            session_id

        )

    return start_ticket_workflow(

        message,

        session_id

    )


# ===================================
# 21. INDEPENDENT WORKFLOW TEST
# ===================================

if __name__ == "__main__":

    from uuid import uuid4

    from ticket_database import (
        initialize_ticket_database
    )

    initialize_ticket_database()

    session_id = str(uuid4())

    state = initialize_ticket_state()

    print("=" * 50)

    print("SUPPORT TICKET WORKFLOW TEST")

    print("=" * 50)

    print("Available operations:")

    print("1. Create support ticket")

    print("2. Check ticket status")

    print("3. Show my tickets")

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

                state = process_ticket_workflow(

                    state,

                    message,

                    session_id

                )

            else:

                state = start_ticket_workflow(

                    message,

                    session_id

                )

            print("\nAgent:", state["response"])

            print(

                "[WORKFLOW]",

                state["active_workflow"]

            )

            print(

                "[OPERATION]",

                state["operation"]

            )

            print(

                "[STEP]",

                state["current_step"]

            )

            print(

                "[TICKET ID]",

                state["ticket_id"]

            )

            print(

                "[SUCCESS]",

                state["ticket_success"]

            )

    finally:

        clear_verification(session_id)

        print("\n[SESSION] Closed.")