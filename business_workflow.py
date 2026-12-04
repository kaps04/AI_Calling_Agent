# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re

from uuid import uuid4
from typing import TypedDict
from datetime import datetime
from contextlib import closing

from customer_database import get_connection

from customer_service import validate_email

from customer_workflow import (
    normalize_customer_name,
    validate_customer_name
)

from speech_utils import normalize_email

from identity_service import (
    get_verified_customer,
    clear_verification
)

from identity_workflow import (
    initialize_identity_state,
    start_identity_verification,
    process_identity_workflow
)


# ===================================
# 2. INITIALIZE DATABASE TABLES
# ===================================

def initialize_business_tables():

    with closing(get_connection()) as connection:

        connection.executescript("""

            CREATE TABLE IF NOT EXISTS appointments (

                appointment_id TEXT PRIMARY KEY,

                customer_id TEXT NOT NULL,

                purpose TEXT NOT NULL,

                requested_at TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'requested',

                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (customer_id)
                    REFERENCES customers(customer_id)

            );

            CREATE TABLE IF NOT EXISTS leads (

                lead_id TEXT PRIMARY KEY,

                name TEXT NOT NULL,

                email TEXT NOT NULL,

                interest TEXT NOT NULL,

                contact_consent INTEGER NOT NULL,

                status TEXT NOT NULL DEFAULT 'new',

                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            );

        """)

        connection.commit()

    print("[DATABASE] Appointment and lead tables ready.")


# ===================================
# 3. DEFINE WORKFLOW STATE
# ===================================

class BusinessWorkflowState(TypedDict, total=False):

    active_workflow: str
    current_step: str

    operation: str
    customer_id: str | None

    name: str
    email: str
    interest: str

    purpose: str
    appointment_time: str

    identity_workflow: dict

    response: str
    success: bool
    record_id: str | None


def initialize_business_state():

    return {

        "active_workflow": "",
        "current_step": "",
        "operation": "",

        "customer_id": None,

        "name": "",
        "email": "",
        "interest": "",

        "purpose": "",
        "appointment_time": "",

        "identity_workflow":
            initialize_identity_state(),

        "response": "",
        "success": False,
        "record_id": None

    }


# ===================================
# 4. COMPLETE WORKFLOW
# ===================================

def finish_business_workflow(
    response,
    success=False,
    record_id=None
):

    state = initialize_business_state()

    state["response"] = response

    state["success"] = success

    state["record_id"] = record_id

    return state


# ===================================
# 5. NORMALIZE APPOINTMENT DATE
# ===================================

def normalize_appointment_time(message):

    text = message.strip().rstrip(".")

    text = text.replace(" at ", " ")

    formats = [

        "%Y-%m-%d %H:%M",

        "%Y-%m-%d %I %p",

        "%Y-%m-%d %I:%M %p",

        "%B %d, %Y %I %p",

        "%B %d %Y %I %p",

        "%B %d, %Y %I:%M %p"

    ]

    for date_format in formats:

        try:

            value = datetime.strptime(
                text,
                date_format
            )

            # Reject past appointment requests.

            if value <= datetime.now():

                return None

            return value.strftime(
                "%Y-%m-%d %H:%M"
            )

        except ValueError:

            continue

    return None


# ===================================
# 6. START BUSINESS WORKFLOW
# ===================================

def start_business_workflow(message, session_id):

    state = initialize_business_state()

    state["active_workflow"] = "business_request"

    # -----------------------------------
    # APPOINTMENT REQUEST
    # -----------------------------------

    if re.search(
        r"\b(?:appointment|consultation|meeting)\b",
        message,
        re.IGNORECASE
    ):

        state["operation"] = "appointment"

        customer = get_verified_customer(session_id)

        if customer:

            state["customer_id"] = (
                customer["customer_id"]
            )

            state["current_step"] = "collect_purpose"

            state["response"] = (
                "What is the purpose of your appointment?"
            )

            return state

        identity = start_identity_verification(
            session_id
        )

        state["identity_workflow"] = identity

        state["current_step"] = "verify_identity"

        state["response"] = identity["response"]

        return state

    # -----------------------------------
    # SALES LEAD
    # -----------------------------------

    state["operation"] = "lead"

    state["current_step"] = "collect_name"

    state["response"] = (

        "Certainly! I can record your sales inquiry. "

        "May I have your full name?"

    )

    return state


# ===================================
# 7. SAVE CONFIRMED APPOINTMENT
# ===================================

def save_appointment(state, session_id):

    customer = get_verified_customer(session_id)

    if (

        not customer

        or customer["customer_id"]
        != state["customer_id"]

    ):

        return finish_business_workflow(

            "Your verification is no longer valid. "

            "No appointment was requested."

        )

    requested_at = normalize_appointment_time(
        state["appointment_time"]
    )

    if not requested_at:

        return finish_business_workflow(
            "The requested time is no longer valid."
        )

    appointment_id = (
        "APT-" + uuid4().hex[:12].upper()
    )

    with closing(get_connection()) as connection:

        connection.execute("""

            INSERT INTO appointments (

                appointment_id,
                customer_id,
                purpose,
                requested_at

            )

            VALUES (?, ?, ?, ?)

        """, (

            appointment_id,
            customer["customer_id"],
            state["purpose"],
            requested_at

        ))

        connection.commit()

    return finish_business_workflow(

        f"Your appointment request has been recorded. "

        f"Your reference ID is {appointment_id}. "

        "The requested time is pending availability "

        "and staff confirmation. "

        "Is there anything else I can help you with?",

        success=True,

        record_id=appointment_id

    )


# ===================================
# 8. SAVE SALES LEAD
# ===================================

def save_lead(state):

    lead_id = (
        "LEAD-" + uuid4().hex[:12].upper()
    )

    with closing(get_connection()) as connection:

        connection.execute("""

            INSERT INTO leads (

                lead_id,
                name,
                email,
                interest,
                contact_consent

            )

            VALUES (?, ?, ?, ?, ?)

        """, (

            lead_id,
            state["name"],
            state["email"],
            state["interest"],
            1

        ))

        connection.commit()

    return finish_business_workflow(

        "Thank you. Your sales inquiry has been recorded "

        "along with your permission to be contacted. "

        "Is there anything else I can help you with?",

        success=True,

        record_id=lead_id

    )


# ===================================
# 9. PROCESS BUSINESS WORKFLOW
# ===================================

def process_business_workflow(
    state,
    message,
    session_id
):

    state = state.copy()

    message = message.strip()

    command = re.sub(
        r"[,!.?]+",
        " ",
        message.lower()
    )

    command = " ".join(command.split())

    step = state["current_step"]

    # -----------------------------------
    # CANCEL WORKFLOW
    # -----------------------------------

    if command in {

        "cancel",
        "stop",
        "cancel request",
        "never mind"

    }:

        if step == "verify_identity":

            clear_verification(session_id)

        return finish_business_workflow(

            "Your request has been cancelled. "

            "No record was created. "

            "Is there anything else I can help you with?"

        )

    # -----------------------------------
    # VERIFY APPOINTMENT CUSTOMER
    # -----------------------------------

    if step == "verify_identity":

        identity = process_identity_workflow(

            state["identity_workflow"],
            message,
            session_id

        )

        state["identity_workflow"] = identity

        customer = get_verified_customer(session_id)

        if customer:

            state["customer_id"] = (
                customer["customer_id"]
            )

            state["identity_workflow"] = (
                initialize_identity_state()
            )

            state["current_step"] = "collect_purpose"

            state["response"] = (

                "Identity verified. "

                "What is the purpose of your appointment?"

            )

            return state

        if identity["active_workflow"]:

            state["response"] = identity["response"]

            return state

        return finish_business_workflow(
            identity["response"]
        )

    # -----------------------------------
    # COLLECT APPOINTMENT PURPOSE
    # -----------------------------------

    if step == "collect_purpose":

        if not 3 <= len(message) <= 500:

            state["response"] = (
                "Please provide a brief appointment purpose."
            )

            return state

        state["purpose"] = message

        state["current_step"] = "collect_datetime"

        state["response"] = (

            "Please provide your preferred date and time "

            "in the business's local time zone. "

            "For example, December ten, twenty twenty-six, "

            "at ten AM."

        )

        return state

    # -----------------------------------
    # COLLECT APPOINTMENT TIME
    # -----------------------------------

    if step == "collect_datetime":

        appointment_time = normalize_appointment_time(
            message
        )

        if not appointment_time:

            state["response"] = (

                "Please provide a valid future date and time. "

                "For example, 2026-12-10 at 10 AM."

            )

            return state

        state["appointment_time"] = appointment_time

        state["current_step"] = "confirm_appointment"

        state["response"] = (

            f"Appointment purpose: {state['purpose']}. "

            f"Requested date and time: {appointment_time}. "

            "Do you confirm this appointment request?"

        )

        return state

    # -----------------------------------
    # CONFIRM APPOINTMENT
    # -----------------------------------

    if step == "confirm_appointment":

        if command in {"yes", "confirm", "yes confirm"}:

            return save_appointment(
                state,
                session_id
            )

        if command in {"no", "change it"}:

            state["current_step"] = "collect_datetime"

            state["response"] = (
                "Please provide another date and time."
            )

            return state

        state["response"] = (
            "Please say yes to confirm or cancel."
        )

        return state

    # -----------------------------------
    # COLLECT SALES LEAD NAME
    # -----------------------------------

    if step == "collect_name":

        name = normalize_customer_name(message)

        if not validate_customer_name(name):

            state["response"] = (
                "Please provide your valid full name."
            )

            return state

        state["name"] = name

        state["current_step"] = "collect_email"

        state["response"] = (
            "What is your email address?"
        )

        return state

    # -----------------------------------
    # COLLECT SALES LEAD EMAIL
    # -----------------------------------

    if step == "collect_email":

        if "@" in message and " " not in message:

            email = message.lower()

        else:

            email = normalize_email(message)

        if not email or not validate_email(email):

            state["response"] = (
                "Please provide a valid email address."
            )

            return state

        state["email"] = email

        state["current_step"] = "collect_interest"

        state["response"] = (

            "What product or service are you interested in?"

        )

        return state

    # -----------------------------------
    # COLLECT PRODUCT INTEREST
    # -----------------------------------

    if step == "collect_interest":

        if not 3 <= len(message) <= 500:

            state["response"] = (
                "Please describe your interest briefly."
            )

            return state

        state["interest"] = message

        state["current_step"] = "confirm_lead"

        state["response"] = (

            f"You are interested in {message}. "

            f"May our sales team contact you at "

            f"{state['email']} regarding this inquiry?"

        )

        return state

    # -----------------------------------
    # COLLECT CONTACT CONSENT
    # -----------------------------------

    if step == "confirm_lead":

        if command in {

            "yes",

            "yes please",

            "yes confirm",

            "i consent"

        }:

            return save_lead(state)

        if command in {"no", "no thanks", "no thank you"}:

            return finish_business_workflow(

                "Understood. Your sales inquiry "

                "has not been saved. "

                "Is there anything else I can help you with?"

            )

        state["response"] = (

            "Please say yes if you agree "

            "to be contacted by email, or no."

        )

        return state

    return finish_business_workflow(
        "Please start your request again."
    )


# ===================================
# 10. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    from customer_database import (
        initialize_customer_database
    )

    initialize_customer_database()

    initialize_business_tables()

    session_id = str(uuid4())

    state = initialize_business_state()

    print("\nAPPOINTMENT AND LEAD WORKFLOW")

    print("Type exit to close.")

    try:

        while True:

            message = input("\nCustomer: ").strip()

            if message.lower() == "exit":

                break

            if not message:

                continue

            if state["active_workflow"]:

                state = process_business_workflow(

                    state,
                    message,
                    session_id

                )

            else:

                state = start_business_workflow(

                    message,
                    session_id

                )

            print("\nAgent:", state["response"])

            print("[STEP]", state["current_step"])

            print("[SUCCESS]", state["success"])

    finally:

        clear_verification(session_id)