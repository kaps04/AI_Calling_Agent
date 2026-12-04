
# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import sqlite3

from pathlib import Path
from contextlib import closing


# ===================================
# 2. DEFINE DATABASE CONFIGURATION
# ===================================

# Locate the root directory of our project.

BASE_DIR = Path(__file__).resolve().parent

# Use our existing business database.

DB_PATH = BASE_DIR / "business.db"


# ===================================
# 3. CREATE DATABASE CONNECTION
# ===================================

def get_connection():

    # Connect to the SQLite database.

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    # Return database rows in a
    # dictionary-like format.

    connection.row_factory = sqlite3.Row

    # Enable foreign key constraints
    # for future database relationships.

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


# ===================================
# 4. CREATE CUSTOMERS TABLE
# ===================================

def create_customers_table():

    # Open the database connection.

    with closing(get_connection()) as connection:

        cursor = connection.cursor()

        # Create the customers table only
        # if it does not already exist.

        cursor.execute("""

            CREATE TABLE IF NOT EXISTS customers (

                customer_id TEXT PRIMARY KEY NOT NULL,

                name TEXT NOT NULL,

                email TEXT NOT NULL
                    COLLATE NOCASE UNIQUE,

                phone TEXT,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                updated_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP

            )

        """)

        # Save database changes.

        connection.commit()

    print("[DATABASE] Customers table ready.")


# ===================================
# 5. INSERT SAMPLE CUSTOMERS
# ===================================

def insert_sample_customers():

    # Define fictional customer records
    # for local development and testing.

    customers = [

        (
            "CUS-101",
            "John",
            "john@example.com",
            None
        ),

        (
            "CUS-102",
            "Sarah",
            "sarah@example.com",
            None
        ),

        (
            "CUS-103",
            "David",
            "david@example.com",
            None
        ),

        (
            "CUS-104",
            "Emily",
            "emily@example.com",
            None
        ),

        (
            "CUS-105",
            "Michael",
            "michael@example.com",
            None
        )

    ]

    with closing(get_connection()) as connection:

        cursor = connection.cursor()

        # Insert multiple customer records.
        # Ignore existing primary keys or emails.

        cursor.executemany("""

            INSERT INTO customers (
                customer_id,
                name,
                email,
                phone
            )

            VALUES (?, ?, ?, ?)

            ON CONFLICT DO NOTHING

        """, customers)

        inserted_count = cursor.rowcount

        # Save inserted records.

        connection.commit()

    print(
        "[DATABASE] New sample customers:",
        inserted_count
    )


# ===================================
# 6. DISPLAY CUSTOMER RECORDS
# ===================================

def display_customers():

    with closing(get_connection()) as connection:

        cursor = connection.cursor()

        # Retrieve all customer records.

        cursor.execute("""

            SELECT
                customer_id,
                name,
                email,
                phone,
                created_at,
                updated_at

            FROM customers

            ORDER BY customer_id

        """)

        customers = cursor.fetchall()

    print("\n" + "=" * 60)

    print("CUSTOMER DATABASE")

    print("=" * 60)

    # Handle an empty customer database.

    if not customers:

        print("No customers found.")

        return

    # Display each customer record.

    for customer in customers:

        print(
            "Customer ID:",
            customer["customer_id"]
        )

        print(
            "Name:",
            customer["name"]
        )

        print(
            "Email:",
            customer["email"]
        )

        print(
            "Phone:",
            customer["phone"] or "Not provided"
        )

        print(
            "Created At:",
            customer["created_at"]
        )

        print(
            "Updated At:",
            customer["updated_at"]
        )

        print("-" * 60)

    print(
        "Total Customers:",
        len(customers)
    )


# ===================================
# 7. DISPLAY DATABASE TABLES
# ===================================

def display_tables():

    with closing(get_connection()) as connection:

        cursor = connection.cursor()

        # Retrieve all tables in the database.

        cursor.execute("""

            SELECT name

            FROM sqlite_master

            WHERE type = 'table'

            ORDER BY name

        """)

        tables = cursor.fetchall()

    print("\n[DATABASE] Available tables:")

    for table in tables:

        print("-", table["name"])


# ===================================
# 8. INITIALIZE CUSTOMER DATABASE
# ===================================

def initialize_customer_database():

    print("[DATABASE] Initializing...")

    print("[DATABASE] Path:", DB_PATH)

    # Create the customer table.

    create_customers_table()

    print("[DATABASE] Initialization completed.")


# ===================================
# 9. TEST CUSTOMER DATABASE
# ===================================

if __name__ == "__main__":

    # Initialize the database.

    initialize_customer_database()

    # Insert fictional test customers.

    insert_sample_customers()

    # Display available database tables.

    display_tables()

    # Display customer records.

    display_customers()
