# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from contextlib import closing

from customer_database import (
    get_connection,
    initialize_customer_database
)


# ===================================
# 2. CREATE SUPPORT TICKETS TABLE
# ===================================

def create_tickets_table():

    with closing(get_connection()) as connection:

        connection.execute("""

            CREATE TABLE IF NOT EXISTS support_tickets (

                ticket_id TEXT PRIMARY KEY NOT NULL,

                customer_id TEXT NOT NULL,

                subject TEXT NOT NULL,

                description TEXT NOT NULL,

                category TEXT NOT NULL,

                priority TEXT NOT NULL DEFAULT 'medium',

                status TEXT NOT NULL DEFAULT 'open',

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                updated_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (customer_id)

                    REFERENCES customers(customer_id)

                    ON DELETE RESTRICT,

                CHECK (

                    priority IN (

                        'low',

                        'medium',

                        'high',

                        'urgent'

                    )

                ),

                CHECK (

                    status IN (

                        'open',

                        'in_progress',

                        'resolved',

                        'closed'

                    )

                )

            )

        """)

        connection.commit()

    print("[DATABASE] Support tickets table ready.")


# ===================================
# 3. CREATE DATABASE INDEXES
# ===================================

def create_ticket_indexes():

    with closing(get_connection()) as connection:

        # Improve customer-specific ticket searches.

        connection.execute("""

            CREATE INDEX IF NOT EXISTS
                idx_ticket_customer

            ON support_tickets(customer_id)

        """)

        # Improve ticket status searches.

        connection.execute("""

            CREATE INDEX IF NOT EXISTS
                idx_ticket_status

            ON support_tickets(status)

        """)

        connection.commit()

    print("[DATABASE] Ticket indexes ready.")


# ===================================
# 4. DISPLAY TICKET TABLE STRUCTURE
# ===================================

def display_ticket_structure():

    with closing(get_connection()) as connection:

        rows = connection.execute(

            "PRAGMA table_info(support_tickets)"

        ).fetchall()

    print("\nSUPPORT TICKETS TABLE")

    print("=" * 50)

    for row in rows:

        print(

            row["name"],

            "|",

            row["type"]

        )


# ===================================
# 5. DISPLAY EXISTING TICKETS
# ===================================

def display_tickets():

    with closing(get_connection()) as connection:

        tickets = connection.execute("""

            SELECT *

            FROM support_tickets

            ORDER BY created_at DESC

        """).fetchall()

    print("\nEXISTING SUPPORT TICKETS")

    print("=" * 50)

    if not tickets:

        print("No support tickets available.")

        return

    for ticket in tickets:

        print(dict(ticket))


# ===================================
# 6. INITIALIZE TICKET DATABASE
# ===================================

def initialize_ticket_database():

    # Customer table must exist before
    # creating the support tickets table.

    initialize_customer_database()

    create_tickets_table()

    create_ticket_indexes()


# ===================================
# 7. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    initialize_ticket_database()

    display_ticket_structure()

    display_tickets()