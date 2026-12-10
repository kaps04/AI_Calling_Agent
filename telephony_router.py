# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel


# Import Asterisk telephone management functions.

from telephony_service import (
    get_telephony_health,
    get_telephony_status,
    get_active_calls,
    get_registered_contacts,
    originate_call
)


# Import telephone history database functions.

from telephony_history import (
    register_telephone_session,
    close_telephone_session,
    get_telephone_history,
    get_telephone_analytics
)


# ===================================
# 2. CREATE TELEPHONY ROUTER
# ===================================

router = APIRouter(

    prefix="/telephony",

    tags=["Telephony Management"]

)


# ===================================
# 3. DEFINE REQUEST MODELS
# ===================================

# -----------------------------------
# 3.1. OUTBOUND CALL REQUEST
# -----------------------------------

class OutboundCallRequest(BaseModel):

    extension: str

    confirmed: bool = False


# -----------------------------------
# 3.2. TELEPHONE SESSION REQUEST
# -----------------------------------

class TelephoneSessionRequest(BaseModel):

    session_id: UUID

    direction: Literal["inbound", "outbound"]


# ===================================
# 4. TELEPHONY HEALTH ENDPOINT
# ===================================

@router.get("/health")
def telephony_health():

    # Check whether the Asterisk server
    # is available and responding.

    try:

        return get_telephony_health()

    except Exception as error:

        print(
            "[TELEPHONY HEALTH ERROR]",
            error,
            flush=True
        )

        raise HTTPException(

            status_code=503,

            detail="Asterisk server is unavailable."

        )


# ===================================
# 5. TELEPHONY STATUS ENDPOINT
# ===================================

@router.get("/status")
def telephony_status():

    # Retrieve the overall telephone system status,
    # including active calls and registered devices.

    try:

        return get_telephony_status()

    except Exception as error:

        print(
            "[TELEPHONY STATUS ERROR]",
            error,
            flush=True
        )

        raise HTTPException(

            status_code=503,

            detail="Unable to retrieve telephone status."

        )


# ===================================
# 6. ACTIVE CALLS ENDPOINT
# ===================================

@router.get("/active-calls")
def active_calls():

    # Retrieve current Asterisk call information.

    try:

        return get_active_calls()

    except Exception as error:

        print(
            "[ACTIVE CALLS ERROR]",
            error,
            flush=True
        )

        raise HTTPException(

            status_code=503,

            detail="Unable to retrieve active calls."

        )


# ===================================
# 7. REGISTERED SIP CONTACTS ENDPOINT
# ===================================

@router.get("/contacts")
def registered_contacts():

    # Retrieve registered SIP extensions,
    # such as our Linphone extension 1001.

    try:

        return get_registered_contacts()

    except Exception as error:

        print(
            "[SIP CONTACT ERROR]",
            error,
            flush=True
        )

        raise HTTPException(

            status_code=503,

            detail="Unable to retrieve SIP contacts."

        )


# ===================================
# 8. OUTBOUND CALL ENDPOINT
# ===================================

@router.post(
    "/outbound",
    status_code=202
)
def outbound_call(request: OutboundCallRequest):

    # Remove unnecessary spaces.

    extension = request.extension.strip()

    # Reject empty extensions.

    if not extension:

        raise HTTPException(

            status_code=400,

            detail="Telephone extension is required."

        )

    # Require explicit confirmation before
    # initiating an outbound telephone call.

    if not request.confirmed:

        raise HTTPException(

            status_code=400,

            detail="Outbound call confirmation is required."

        )

    try:

        print(

            "[TELEPHONY] Outbound call requested:",

            extension,

            flush=True

        )

        result = originate_call(

            extension=extension,

            confirmed=request.confirmed

        )

        return result

    except ValueError as error:

        raise HTTPException(

            status_code=400,

            detail=str(error)

        )

    except Exception as error:

        print(

            "[OUTBOUND CALL ERROR]",

            error,

            flush=True

        )

        raise HTTPException(

            status_code=503,

            detail="Unable to initiate outbound call."

        )


# ===================================
# 9. REGISTER TELEPHONE SESSION
# ===================================

@router.post(
    "/sessions",
    status_code=201
)
def create_telephone_session(
    request: TelephoneSessionRequest
):

    # Register a telephone session when
    # the Asterisk AGI script begins.

    session_id = str(request.session_id)

    try:

        register_telephone_session(

            session_id,

            request.direction

        )

        print(

            "[TELEPHONY] Session registered:",

            session_id,

            "| Direction:",

            request.direction,

            flush=True

        )

        return {

            "success": True,

            "session_id": session_id,

            "direction": request.direction

        }

    except ValueError as error:

        raise HTTPException(

            status_code=400,

            detail=str(error)

        )

    except Exception as error:

        print(

            "[TELEPHONE SESSION ERROR]",

            error,

            flush=True

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to register telephone session."

        )


# ===================================
# 10. CLOSE TELEPHONE SESSION
# ===================================

@router.post("/sessions/{session_id}/end")
def end_telephone_session(session_id: UUID):

    # Mark the telephone session as ended
    # when the customer or AI hangs up.

    session_id = str(session_id)

    try:

        changed = close_telephone_session(
            session_id
        )

        print(

            "[TELEPHONY] Session closed:",

            session_id,

            flush=True

        )

        return {

            "success": True,

            "session_id": session_id,

            "changed": changed

        }

    except Exception as error:

        print(

            "[SESSION CLOSING ERROR]",

            error,

            flush=True

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to close telephone session."

        )


# ===================================
# 11. TELEPHONE HISTORY ENDPOINT
# ===================================

@router.get("/history")
def telephone_history():

    # Retrieve telephone conversation metadata
    # stored in the SQLite database.

    try:

        return get_telephone_history()

    except Exception as error:

        print(

            "[TELEPHONE HISTORY ERROR]",

            error,

            flush=True

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to retrieve telephone history."

        )


# ===================================
# 12. TELEPHONE ANALYTICS ENDPOINT
# ===================================

@router.get("/analytics")
def telephone_analytics():

    # Calculate telephone statistics:
    #
    # Total calls
    # Inbound calls
    # Outbound calls
    # Active sessions
    # Completed sessions

    try:

        return get_telephone_analytics()

    except Exception as error:

        print(

            "[TELEPHONE ANALYTICS ERROR]",

            error,

            flush=True

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to retrieve telephone analytics."

        )


# ===================================
# 13. STANDALONE ROUTER TEST
# ===================================

if __name__ == "__main__":

    print("\n===================================")

    print("TELEPHONY ROUTER TEST")

    print("===================================\n")

    # Display all registered telephone endpoints.

    for route in router.routes:

        methods = ", ".join(
            sorted(route.methods or [])
        )

        print(
            f"{methods:10} {route.path}"
        )

    print("\nTelephone router loaded successfully.")