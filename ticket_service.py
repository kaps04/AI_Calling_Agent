# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import sqlite3

from uuid import uuid4
from contextlib import closing

from customer_database import get_connection

from identity_service import get_verified_customer


# ===================================
# 2. DEFINE VALID CONFIGURATIONS
# ===================================

VALID_CATEGORIES = {

    "damaged_product",

    "delivery",

    "payment",

    "refund",

    "technical",

    "account",

    "general"

}

VALID_PRIORITIES = {

    "low",

    "medium",

    "high",

    "urgent"

}

VALID_STATUSES = {

    "open",

    "in_progress",

    "resolved",

    "closed"

}


# ===================================
# 3. GENERATE UNIQUE TICKET ID
# ===================================

def generate_ticket_id():

    return "TKT-" + uuid4().hex[:12].upper()


# ===================================
# 4. CLASSIFY CUSTOMER ISSUE
# ===================================

def classify_issue(description):

    text = description.lower()

    # Damaged product.

    if any(word in text for word in [

        "damaged",

        "broken",

        "cracked",

        "defective"

    ]):

        return "damaged_product"

    # Delivery issues.

    if any(word in text for word in [

        "delivery",

        "shipping",

        "not arrived",

        "missing package",

        "late delivery"

    ]):

        return "delivery"

    # Payment issues.

    if any(word in text for word in [

        "payment",

        "charged",

        "credit card",

        "transaction"

    ]):

        return "payment"

    # Refund issues.

    if any(word in text for word in [

        "refund",

        "return",

        "money back"

    ]):

        return "refund"

    # Technical issues.

    if any(word in text for word in [

        "not working",

        "error",

        "technical",

        "crash"

    ]):

        return "technical"

    # Account issues.

    if any(word in text for word in [

        "account",

        "password",

        "login"

    ]):

        return "account"

    return "general"


# ===================================
# 5. DETERMINE TICKET PRIORITY
# ===================================

def determine_priority(description):

    text = description.lower()

    urgent_words = [

        "fire",

        "smoke",

        "electric shock",

        "security breach",

        "unauthorized transaction"

    ]

    high_words = [

        "broken",

        "damaged",

        "not working",

        "charged twice",

        "missing package"

    ]

    if any(word in text for word in urgent_words):

        return "urgent"

    if any(word in text for word in high_words):

        return "high"

    return "medium"


# ===================================
# 6. GENERATE TICKET SUBJECT
# ===================================

def generate_subject(category):

    subjects = {

        "damaged_product": "Damaged product complaint",

        "delivery": "Delivery issue",

        "payment": "Payment issue",

        "refund": "Refund request",

        "technical": "Technical support request",

        "account": "Customer account issue",

        "general": "General support request"

    }

    return subjects.get(

        category,

        "General support request"

    )


# ===================================
# 7. CREATE SUPPORT TICKET
# ===================================

def create_ticket(
    session_id,
    description,
    confirmed=False
):

    # -----------------------------------
    # REQUIRE CUSTOMER CONFIRMATION
    # -----------------------------------

    if confirmed is not True:

        return {

            "success": False,

            "message": "Customer confirmation required."

        }

    # -----------------------------------
    # VERIFY CUSTOMER IDENTITY
    # -----------------------------------

    customer = get_verified_customer(session_id)

    if not customer:

        return {

            "success": False,

            "message": "Customer verification required."

        }

    customer_id = customer["customer_id"]

    # -----------------------------------
    # VALIDATE ISSUE DESCRIPTION
    # -----------------------------------

    description = description.strip()

    if len(description) < 10:

        return {

            "success": False,

            "message": "Please provide more issue details."

        }

    if len(description) > 2000:

        return {

            "success": False,

            "message": "Issue description is too long."

        }

    # -----------------------------------
    # GENERATE TICKET INFORMATION
    # -----------------------------------

    ticket_id = generate_ticket_id()

    category = classify_issue(description)

    priority = determine_priority(description)

    subject = generate_subject(category)

    # -----------------------------------
    # INSERT TICKET INTO DATABASE
    # -----------------------------------

    try:

        with closing(get_connection()) as connection:

            connection.execute("""

                INSERT INTO support_tickets (

                    ticket_id,

                    customer_id,

                    subject,

                    description,

                    category,

                    priority,

                    status

                )

                VALUES (?, ?, ?, ?, ?, ?, ?)

            """, (

                ticket_id,

                customer_id,

                subject,

                description,

                category,

                priority,

                "open"

            ))

            connection.commit()

    except sqlite3.Error:

        return {

            "success": False,

            "message": "Unable to create support ticket."

        }

    return {

        "success": True,

        "message": "Support ticket created successfully.",

        "ticket_id": ticket_id,

        "category": category,

        "priority": priority,

        "status": "open"

    }


# ===================================
# 8. RETRIEVE CUSTOMER SUPPORT TICKET
# ===================================

def get_ticket(session_id, ticket_id):

    customer = get_verified_customer(session_id)

    if not customer:

        return None

    customer_id = customer["customer_id"]

    ticket_id = ticket_id.strip().upper()

    with closing(get_connection()) as connection:

        ticket = connection.execute("""

            SELECT *

            FROM support_tickets

            WHERE ticket_id = ?

            AND customer_id = ?

        """, (

            ticket_id,

            customer_id

        )).fetchone()

    if ticket:

        return dict(ticket)

    return None


# ===================================
# 9. RETRIEVE ALL CUSTOMER TICKETS
# ===================================

def get_customer_tickets(session_id):

    customer = get_verified_customer(session_id)

    if not customer:

        return None

    customer_id = customer["customer_id"]

    with closing(get_connection()) as connection:

        tickets = connection.execute("""

            SELECT *

            FROM support_tickets

            WHERE customer_id = ?

            ORDER BY created_at DESC

        """, (

            customer_id,

        )).fetchall()

    return [

        dict(ticket)

        for ticket in tickets

    ]


# ===================================
# 10. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    test_cases = [

        "My laptop arrived with a damaged screen.",

        "My package has not arrived.",

        "I was charged twice for my order.",

        "I would like to request a refund.",

        "The application is not working.",

        "I cannot login to my account."

    ]

    print("\nSUPPORT TICKET CLASSIFICATION TEST")

    print("=" * 50)

    for description in test_cases:

        category = classify_issue(description)

        priority = determine_priority(description)

        subject = generate_subject(category)

        print("\nDescription:", description)

        print("Category:", category)

        print("Priority:", priority)

        print("Subject:", subject)