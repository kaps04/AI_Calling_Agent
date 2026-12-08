# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from fastapi import APIRouter, HTTPException

from identity_service import clear_verification

from agent_memory import memory

from call_history import (

    get_call_history,

    get_call,

    get_conversation_history,

    get_analytics,

    close_call_session

)


# ===================================
# 2. INITIALIZE API ROUTER
# ===================================

router = APIRouter(

    tags=["Call History and Analytics"]

)


# ===================================
# 3. GET ALL CALL SESSIONS
# ===================================

@router.get("/calls")

def list_calls():

    return get_call_history()


# ===================================
# 4. GET INDIVIDUAL CALL
# ===================================

@router.get("/calls/{session_id}")

def retrieve_call(session_id: str):

    session = get_call(session_id)

    if session is None:

        raise HTTPException(

            status_code=404,

            detail="Session not found."

        )

    return session


# ===================================
# 5. GET CONVERSATION HISTORY
# ===================================

@router.get("/calls/{session_id}/transcript")

def retrieve_transcript(session_id: str):

    if get_call(session_id) is None:

        raise HTTPException(

            status_code=404,

            detail="Session not found."

        )

    return {

        "session_id": session_id,

        "turns": get_conversation_history(
            session_id
        )

    }


# ===================================
# 6. END CALL SESSION
# ===================================

@router.post("/calls/{session_id}/end")

def end_session(session_id: str):

    # Remove verified identity and pending OTPs.

    clear_verification(session_id)

    # Remove LangGraph conversation memory.

    memory.delete_thread(session_id)

    # Close persistent call record.

    close_call_session(session_id)

    return {

        "session_id": session_id,

        "status": "ended",

        "history_exists":
            get_call(session_id) is not None

    }


# ===================================
# 7. GET ANALYTICS
# ===================================

@router.get("/analytics")

def analytics():

    return get_analytics()