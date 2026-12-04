
# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re
import sqlite3

from uuid import uuid4
from contextlib import closing

# Import our existing database functions.

from customer_database import (
    get_connection,
    initialize_customer_database
)


# ===================================
# 2. VALIDATE CUSTOMER EMAIL
# ===================================

def validate_email(email):

    # Define a basic email format.

    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    return bool(
        re.fullmatch(pattern, email)
    )


# ===================================
# 3. GENERATE UNIQUE CUSTOMER ID
# ===================================

def generate_customer_id():

    # Generate a unique customer identifier.

    return "CUS-" + uuid4().hex.upper()


# ===================================
# 4. CREATE NEW CUSTOMER
# ===================================

def create_customer(name, email, phone=None):

    # Clean customer information.

    name = name.strip()

    email = email.strip().lower()

    phone = phone.strip() if phone else None

    # -----------------------------------
    # VALIDATE CUSTOMER INFORMATION
    # -----------------------------------

    if not name:

        return {
            "success": False,
            "message": "Customer name cannot be empty."
        }

    if not validate_email(email):

        return {
            "success": False,
            "message": "Invalid email address."
        }


    # -----------------------------------
    # GENERATE CUSTOMER ID
    # -----------------------------------

    customer_id = generate_customer_id()


    # -----------------------------------
    # INSERT CUSTOMER INTO DATABASE
    # -----------------------------------

    try:

        with closing(get_connection()) as connection:

            connection.execute("""

                INSERT INTO customers (

                    customer_id,
                    name,
                    email,
                    phone

                )

                VALUES (?, ?, ?, ?)

            """, (
                customer_id,
                name,
                email,
                phone
            ))

            connection.commit()

        print(
            "[CUSTOMER] Account created:",
            customer_id
        )

        return {

            "success": True,

            "message": "Customer created successfully.",

            "customer": get_customer(customer_id)

        }

    except sqlite3.IntegrityError:

        return {

            "success": False,

            "message": (
                "A customer with this email "
                "may already exist."
            )

        }

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)

        return {

            "success": False,

            "message": "Unable to create customer."

        }


# ===================================
# 5. GET CUSTOMER BY ID
# ===================================

def get_customer(customer_id):

    # Standardize customer ID.

    customer_id = customer_id.strip().upper()

    with closing(get_connection()) as connection:

        cursor = connection.execute("""

            SELECT *

            FROM customers

            WHERE customer_id = ?

        """, (customer_id,))

        customer = cursor.fetchone()

    # Return customer data as a dictionary.

    if customer:

        return dict(customer)

    return None


# ===================================
# 6. GET CUSTOMER BY EMAIL
# ===================================

def get_customer_by_email(email):

    # Standardize email address.

    email = email.strip().lower()

    with closing(get_connection()) as connection:

        cursor = connection.execute("""

            SELECT *

            FROM customers

            WHERE email = ?

        """, (email,))

        customer = cursor.fetchone()

    if customer:

        return dict(customer)

    return None


# ===================================
# 7. GET ALL CUSTOMERS
# ===================================

def get_all_customers():

    with closing(get_connection()) as connection:

        cursor = connection.execute("""

            SELECT *

            FROM customers

            ORDER BY created_at DESC, customer_id

        """)

        customers = cursor.fetchall()

    # Convert SQLite rows into dictionaries.

    return [

        dict(customer)

        for customer in customers

    ]


# ===================================
# 8. SEARCH CUSTOMERS
# ===================================

def search_customers(query):

    query = query.strip()

    # Avoid returning all records
    # when the search query is empty.

    if not query:

        return []

    # Escape SQL LIKE wildcard characters.

    query = query.replace("\\", "\\\\")

    query = query.replace("%", "\\%")

    query = query.replace("_", "\\_")

    search_query = f"%{query}%"

    with closing(get_connection()) as connection:

        cursor = connection.execute("""

            SELECT *

            FROM customers

            WHERE name LIKE ? ESCAPE '\\'

               OR email LIKE ? ESCAPE '\\'

               OR customer_id LIKE ? ESCAPE '\\'

            ORDER BY name

        """, (
            search_query,
            search_query,
            search_query
        ))

        customers = cursor.fetchall()

    return [

        dict(customer)

        for customer in customers

    ]


# ===================================
# 9. UPDATE CUSTOMER INFORMATION
# ===================================

def update_customer(
    customer_id,
    name=None,
    email=None,
    phone=None
):

    customer_id = customer_id.strip().upper()

    # Store fields that need modification.

    updates = []

    values = []


    # -----------------------------------
    # UPDATE CUSTOMER NAME
    # -----------------------------------

    if name is not None:

        name = name.strip()

        if not name:

            return {

                "success": False,

                "message": "Name cannot be empty."

            }

        updates.append("name = ?")

        values.append(name)


    # -----------------------------------
    # UPDATE CUSTOMER EMAIL
    # -----------------------------------

    if email is not None:

        email = email.strip().lower()

        if not validate_email(email):

            return {

                "success": False,

                "message": "Invalid email address."

            }

        updates.append("email = ?")

        values.append(email)


    # -----------------------------------
    # UPDATE CUSTOMER PHONE
    # -----------------------------------

    if phone is not None:

        phone = phone.strip()

        updates.append("phone = ?")

        values.append(phone or None)


    # -----------------------------------
    # CHECK WHETHER CHANGES WERE PROVIDED
    # -----------------------------------

    if not updates:

        return {

            "success": False,

            "message": "No changes were provided."

        }


    # -----------------------------------
    # UPDATE MODIFICATION TIMESTAMP
    # -----------------------------------

    updates.append(
        "updated_at = CURRENT_TIMESTAMP"
    )

    values.append(customer_id)


    # -----------------------------------
    # BUILD SQL UPDATE QUERY
    # -----------------------------------

    # Column names come from predefined
    # fields, not directly from user input.

    sql_query = f"""

        UPDATE customers

        SET {", ".join(updates)}

        WHERE customer_id = ?

    """


    # -----------------------------------
    # EXECUTE DATABASE UPDATE
    # -----------------------------------

    try:

        with closing(get_connection()) as connection:

            cursor = connection.execute(

                sql_query,

                values

            )

            if cursor.rowcount == 0:

                return {

                    "success": False,

                    "message": "Customer not found."

                }

            connection.commit()

        return {

            "success": True,

            "message": "Customer updated successfully.",

            "customer": get_customer(customer_id)

        }

    except sqlite3.IntegrityError:

        return {

            "success": False,

            "message": (
                "This email address may already "
                "belong to another customer."
            )

        }

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)

        return {

            "success": False,

            "message": "Unable to update customer."

        }


# ===================================
# 10. DISPLAY CUSTOMER INFORMATION
# ===================================

def display_customer(customer):

    if not customer:

        print("[CUSTOMER] Customer not found.")

        return

    print("-" * 50)

    print("Customer ID:", customer["customer_id"])

    print("Name:", customer["name"])

    print("Email:", customer["email"])

    print(
        "Phone:",
        customer["phone"] or "Not provided"
    )

    print("Created At:", customer["created_at"])

    print("Updated At:", customer["updated_at"])

    print("-" * 50)


# ===================================
# 11. DISPLAY APPLICATION MENU
# ===================================

def display_menu():

    print("\n" + "=" * 50)

    print("CUSTOMER MANAGEMENT SYSTEM")

    print("=" * 50)

    print("1. Create Customer")

    print("2. Get Customer by ID")

    print("3. Get Customer by Email")

    print("4. List All Customers")

    print("5. Search Customers")

    print("6. Update Customer")

    print("7. Exit")


# ===================================
# 12. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    # Ensure the customer table exists.

    initialize_customer_database()

    while True:

        display_menu()

        choice = input(
            "\nSelect an option: "
        ).strip()

        try:

            # -----------------------------------
            # CREATE CUSTOMER
            # -----------------------------------

            if choice == "1":

                name = input("Name: ")

                email = input("Email: ")

                phone = input("Phone: ")

                confirmation = input(
                    "Confirm customer creation? (y/n): "
                ).strip().lower()

                if confirmation != "y":

                    print("Customer creation cancelled.")

                    continue

                result = create_customer(

                    name,

                    email,

                    phone

                )

                print(result["message"])

                if result["success"]:

                    display_customer(
                        result["customer"]
                    )


            # -----------------------------------
            # GET CUSTOMER BY ID
            # -----------------------------------

            elif choice == "2":

                customer_id = input(
                    "Customer ID: "
                )

                customer = get_customer(
                    customer_id
                )

                display_customer(customer)


            # -----------------------------------
            # GET CUSTOMER BY EMAIL
            # -----------------------------------

            elif choice == "3":

                email = input("Email: ")

                customer = get_customer_by_email(
                    email
                )

                display_customer(customer)


            # -----------------------------------
            # LIST ALL CUSTOMERS
            # -----------------------------------

            elif choice == "4":

                customers = get_all_customers()

                for customer in customers:

                    display_customer(customer)

                print(
                    "Total customers:",
                    len(customers)
                )


            # -----------------------------------
            # SEARCH CUSTOMERS
            # -----------------------------------

            elif choice == "5":

                query = input("Search: ")

                customers = search_customers(query)

                if not customers:

                    print("No matching customers.")

                for customer in customers:

                    display_customer(customer)

                print(
                    "Matching customers:",
                    len(customers)
                )


            # -----------------------------------
            # UPDATE CUSTOMER
            # -----------------------------------

            elif choice == "6":

                customer_id = input(
                    "Customer ID: "
                )

                customer = get_customer(
                    customer_id
                )

                if not customer:

                    print("Customer not found.")

                    continue

                display_customer(customer)

                print(
                    "Leave fields empty to "
                    "preserve existing values."
                )

                name = input("New name: ").strip()

                email = input("New email: ").strip()

                phone = input("New phone: ").strip()

                confirmation = input(
                    "Confirm changes? (y/n): "
                ).strip().lower()

                if confirmation != "y":

                    print("Update cancelled.")

                    continue

                result = update_customer(

                    customer_id,

                    name=name or None,

                    email=email or None,

                    phone=phone or None

                )

                print(result["message"])

                if result["success"]:

                    display_customer(
                        result["customer"]
                    )


            # -----------------------------------
            # EXIT APPLICATION
            # -----------------------------------

            elif choice == "7":

                print("Customer service stopped.")

                break

            else:

                print("Invalid option.")

        except sqlite3.Error as error:

            print("[DATABASE ERROR]", error)
