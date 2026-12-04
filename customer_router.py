
# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from fastapi import APIRouter, HTTPException
from fastapi import Query
from pydantic import BaseModel, Field

# Import our existing customer services.

from customer_service import (
    create_customer,
    get_customer,
    get_customer_by_email,
    get_all_customers,
    search_customers,
    update_customer
)


# ===================================
# 2. CREATE CUSTOMER ROUTER
# ===================================

router = APIRouter(

    prefix="/customers",

    tags=["Customer Management"]

)


# ===================================
# 3. DEFINE CUSTOMER REQUEST MODELS
# ===================================

# Information required to register
# a new customer.

class CustomerCreateRequest(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=100
    )

    email: str = Field(
        min_length=3,
        max_length=254
    )

    phone: str | None = Field(
        default=None,
        max_length=30
    )

    confirmed: bool = False


# Information required to update
# an existing customer.

class CustomerUpdateRequest(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    email: str | None = Field(
        default=None,
        min_length=3,
        max_length=254
    )

    phone: str | None = Field(
        default=None,
        max_length=30
    )

    confirmed: bool = False


# ===================================
# 4. DEFINE CUSTOMER RESPONSE MODEL
# ===================================

class CustomerResponse(BaseModel):

    customer_id: str

    name: str

    email: str

    phone: str | None = None

    created_at: str

    updated_at: str


# ===================================
# 5. CREATE CUSTOMER ENDPOINT
# ===================================

@router.post(
    "",
    response_model=CustomerResponse,
    status_code=201
)
def register_customer(
    request: CustomerCreateRequest
):

    # Require confirmation before
    # creating a new customer record.

    if not request.confirmed:

        raise HTTPException(
            status_code=400,
            detail="Customer creation requires confirmation."
        )

    # Execute the customer service function.

    result = create_customer(

        name=request.name,

        email=request.email,

        phone=request.phone

    )

    # Handle unsuccessful operations.

    if not result["success"]:

        message = result["message"]

        if "already exist" in message.lower():

            status_code = 409

        elif message == "Unable to create customer.":

            status_code = 500

        else:

            status_code = 400

        raise HTTPException(

            status_code=status_code,

            detail=message

        )

    # Return the newly created customer.

    return result["customer"]


# ===================================
# 6. LIST ALL CUSTOMERS
# ===================================

@router.get(
    "",
    response_model=list[CustomerResponse]
)
def list_customers():

    # Retrieve all customer records.

    customers = get_all_customers()

    return customers


# ===================================
# 7. SEARCH CUSTOMERS
# ===================================

@router.get(
    "/search",
    response_model=list[CustomerResponse]
)
def find_customers(

    query: str = Query(
        min_length=1,
        max_length=254
    )

):

    # Search using name, email or ID.

    customers = search_customers(query)

    return customers


# ===================================
# 8. GET CUSTOMER BY EMAIL
# ===================================

@router.get(
    "/by-email",
    response_model=CustomerResponse
)
def retrieve_customer_by_email(email: str):

    customer = get_customer_by_email(email)

    if not customer:

        raise HTTPException(

            status_code=404,

            detail="Customer not found."

        )

    return customer


# ===================================
# 9. GET CUSTOMER BY ID
# ===================================

@router.get(
    "/{customer_id}",
    response_model=CustomerResponse
)
def retrieve_customer(customer_id: str):

    customer = get_customer(customer_id)

    # Handle nonexistent customer records.

    if not customer:

        raise HTTPException(

            status_code=404,

            detail="Customer not found."

        )

    return customer


# ===================================
# 10. UPDATE CUSTOMER INFORMATION
# ===================================

@router.patch(
    "/{customer_id}",
    response_model=CustomerResponse
)
def modify_customer(

    customer_id: str,

    request: CustomerUpdateRequest

):

    # Require confirmation before
    # modifying existing customer data.

    if not request.confirmed:

        raise HTTPException(

            status_code=400,

            detail="Customer update requires confirmation."

        )

    # Execute the customer service function.

    result = update_customer(

        customer_id=customer_id,

        name=request.name,

        email=request.email,

        phone=request.phone

    )

    # Handle unsuccessful updates.

    if not result["success"]:

        message = result["message"]

        if message == "Customer not found.":

            status_code = 404

        elif "already belong" in message.lower():

            status_code = 409

        elif message == "Unable to update customer.":

            status_code = 500

        else:

            status_code = 400

        raise HTTPException(

            status_code=status_code,

            detail=message

        )

    # Return updated customer information.

    return result["customer"]
