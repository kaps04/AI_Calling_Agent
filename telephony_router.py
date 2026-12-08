# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from fastapi import APIRouter, HTTPException

from pydantic import BaseModel

from telephony_service import (
    get_telephony_health,
    get_active_calls,
    get_registered_contacts,
    get_telephony_status,
    originate_call
)


# ===================================
# 2. INITIALIZE ROUTER
# ===================================

router = APIRouter(
    prefix="/telephony",
    tags=["Telephony Management"]
)


# ===================================
# 3. REQUEST MODEL
# ===================================

class OutboundCallRequest(BaseModel):

    extension: str

    confirmed: bool = False


# ===================================
# 4. HEALTH CHECK
# ===================================

@router.get("/health")
def telephony_health():

    return get_telephony_health()


# ===================================
# 5. COMPLETE TELEPHONY STATUS
# ===================================

@router.get("/status")
def telephony_status():

    try:

        return get_telephony_status()

    except Exception as error:

        print("[TELEPHONY ERROR]", str(error))

        raise HTTPException(
            status_code=503,
            detail="Telephony status unavailable."
        )


# ===================================
# 6. ACTIVE CALLS
# ===================================

@router.get("/active-calls")
def active_calls():

    try:

        return get_active_calls()

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve active calls."
        )


# ===================================
# 7. REGISTERED CONTACTS
# ===================================

@router.get("/contacts")
def registered_contacts():

    try:

        return get_registered_contacts()

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve SIP contacts."
        )


# ===================================
# 8. OUTBOUND CALL
# ===================================

@router.post("/outbound", status_code=202)
def outbound_call(request: OutboundCallRequest):

    try:

        return originate_call(
            extension=request.extension,
            confirmed=request.confirmed
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        print("[OUTBOUND ERROR]", str(error))

        raise HTTPException(
            status_code=503,
            detail="Unable to initiate outbound call."
        )