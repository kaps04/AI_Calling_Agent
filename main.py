# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import time
import tempfile
import traceback

from uuid import uuid4
from pathlib import Path

from fastapi import (
    FastAPI,
    HTTPException,
    UploadFile,
    File
)

from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel


# Import LangGraph agent and database initialization.

from agent_memory import (
    agent,
    initialize_agent_database
)


# Import Speech-to-Text module.

from stt import transcribe_audio


# Import Text-to-Speech module.

from tts import generate_speech


# Import customer management router.

from customer_router import router as customer_router


# Import call history router.

from history_router import router as history_router


# Import call history database functions.

from call_history import (
    initialize_history_database,
    save_conversation_turn,
    get_call
)


# Import telephone management router.

from telephony_router import router as telephony_router


# Import telephone history database initialization.

from telephony_history import (
    initialize_telephony_history
)


# ===================================
# 2. CREATE FASTAPI APPLICATION
# ===================================

app = FastAPI(

    title="AI Business Calling Agent",

    description=(
        "AI customer support agent using "
        "Qwen, LangGraph, RAG, Whisper, "
        "Piper and Asterisk"
    ),

    version="1.0"
)


# ===================================
# 3. REGISTER APPLICATION ROUTERS
# ===================================

# Customer registration, retrieval and updates.

app.include_router(customer_router)


# Conversation history and analytics.

app.include_router(history_router)


# Telephone management, inbound/outbound
# sessions, telephone history and analytics.

app.include_router(telephony_router)


# ===================================
# 4. INITIALIZE DATABASE TABLES
# ===================================

# Initialize customer, support ticket,
# appointment and business workflow tables.

initialize_agent_database()


# Initialize conversation history tables.

initialize_history_database()


# Initialize telephone history tables.

initialize_telephony_history()

print(
    "[DATABASE] Telephone history tables ready.",
    flush=True
)


# ===================================
# 5. CONFIGURE CORS
# ===================================

# Allow the React frontend to communicate
# with the FastAPI backend.

app.add_middleware(

    CORSMiddleware,

    allow_origins=[

        "http://localhost:5173",

        "http://127.0.0.1:5173"

    ],

    allow_credentials=False,

    allow_methods=[

        "GET",

        "POST",

        "PATCH",

        "DELETE"

    ],

    allow_headers=["*"],

    # Allow React to read TTS latency.

    expose_headers=["X-TTS-Latency"]
)


# ===================================
# 6. DEFINE REQUEST AND RESPONSE MODELS
# ===================================

# -----------------------------------
# 6.1. CHAT REQUEST
# -----------------------------------

class ChatRequest(BaseModel):

    message: str

    session_id: str | None = None


# -----------------------------------
# 6.2. CHAT RESPONSE
# -----------------------------------

class ChatResponse(BaseModel):

    session_id: str

    intent: str

    response: str

    awaiting_order_id: bool

    latency: float

    # Indicates whether the conversation
    # should terminate.

    end_call: bool = False


# -----------------------------------
# 6.3. TEXT-TO-SPEECH REQUEST
# -----------------------------------

class TTSRequest(BaseModel):

    text: str


# ===================================
# 7. ROOT ENDPOINT
# ===================================

@app.get("/")
def root():

    return {

        "message": "AI Business Calling Agent",

        "version": "1.0",

        "status": "running"

    }


# ===================================
# 8. HEALTH CHECK ENDPOINT
# ===================================

@app.get("/health")
def health_check():

    # Verify that the FastAPI application
    # is responding.

    return {

        "status": "healthy"

    }


# ===================================
# 9. CHAT API ENDPOINT
# ===================================

@app.post(

    "/chat",

    response_model=ChatResponse

)
def chat(request: ChatRequest):

    # -----------------------------------
    # 9.1. VALIDATE CUSTOMER MESSAGE
    # -----------------------------------

    message = request.message.strip()

    if not message:

        raise HTTPException(

            status_code=400,

            detail="Message cannot be empty"

        )


    # -----------------------------------
    # 9.2. MANAGE CONVERSATION SESSION
    # -----------------------------------

    # Generate a new session ID if one
    # was not provided by the customer.

    session_id = (

        request.session_id

        or str(uuid4())

    )

    # Retrieve existing conversation history.

    existing_session = get_call(session_id)

    # Prevent additional messages from
    # being sent to completed sessions.

    if (

        existing_session

        and existing_session["status"] == "ended"

    ):

        raise HTTPException(

            status_code=409,

            detail=(
                "This session has ended. "
                "Start a new conversation."
            )

        )


    # -----------------------------------
    # 9.3. CONFIGURE LANGGRAPH MEMORY
    # -----------------------------------

    # Use the same thread ID for all messages
    # belonging to the same conversation.

    config = {

        "configurable": {

            "thread_id": session_id

        }

    }

    start_time = time.perf_counter()

    try:

        print(

            "[API] Session:",

            session_id,

            flush=True

        )

        print(

            "[API] Customer message received.",

            flush=True

        )


        # -----------------------------------
        # 9.4. EXECUTE LANGGRAPH AGENT
        # -----------------------------------

        result = agent.invoke(

            {

                "message": message

            },

            config=config

        )


        # -----------------------------------
        # 9.5. VALIDATE AGENT RESPONSE
        # -----------------------------------

        if not isinstance(result, dict):

            raise RuntimeError(

                "Invalid response from LangGraph."

            )

        intent = result.get(

            "intent",

            "general"

        )

        response = result.get(

            "response"

        )

        if (

            not isinstance(response, str)

            or not response.strip()

        ):

            raise RuntimeError(

                "Agent returned an empty or invalid response."

            )

        awaiting_order_id = (

            result.get("awaiting_order_id") is True

        )

        end_call = (

            result.get("end_call") is True

        )


        # -----------------------------------
        # 9.6. CALCULATE API LATENCY
        # -----------------------------------

        latency = time.perf_counter() - start_time

        print(

            "[API] Intent:",

            intent,

            flush=True

        )

        print(

            "[API] Awaiting order ID:",

            awaiting_order_id,

            flush=True

        )

        print(

            "[API] End call:",

            end_call,

            flush=True

        )

        print(

            "[API] Latency:",

            round(latency, 3),

            "seconds",

            flush=True

        )


        # -----------------------------------
        # 9.7. SAVE CALL HISTORY
        # -----------------------------------

        try:

            save_conversation_turn(

                session_id=session_id,

                message=message,

                response=response,

                intent=intent,

                latency=latency,

                end_call=end_call

            )

        except Exception as error:

            # A history database error should
            # not interrupt the conversation.

            print(

                "[HISTORY ERROR]",

                type(error).__name__,

                flush=True

            )


        # -----------------------------------
        # 9.8. RETURN CHAT RESPONSE
        # -----------------------------------

        return ChatResponse(

            session_id=session_id,

            intent=intent,

            response=response,

            awaiting_order_id=awaiting_order_id,

            latency=round(latency, 3),

            end_call=end_call

        )


    # -----------------------------------
    # 9.9. HANDLE CHAT ERRORS
    # -----------------------------------

    except HTTPException:

        raise

    except Exception as error:

        print(

            "[CHAT API ERROR]",

            error,

            flush=True

        )

        traceback.print_exc()

        raise HTTPException(

            status_code=500,

            detail="AI agent processing failed."

        )


# ===================================
# 10. SPEECH-TO-TEXT API ENDPOINT
# ===================================

@app.post("/transcribe")
def transcribe(file: UploadFile = File(...)):

    start_time = time.perf_counter()

    audio_path = None

    # Maximum accepted audio size: 10 MB.

    max_size = 10 * 1024 * 1024

    try:

        # -----------------------------------
        # 10.1. RECEIVE CUSTOMER AUDIO
        # -----------------------------------

        print(

            "[STT API] Received:",

            file.filename,

            flush=True

        )

        audio_data = file.file.read(

            max_size + 1

        )

        print(

            "[STT API] Received audio size:",

            len(audio_data),

            "bytes",

            flush=True

        )


        # -----------------------------------
        # 10.2. VALIDATE AUDIO SIZE
        # -----------------------------------

        if not audio_data:

            raise HTTPException(

                status_code=400,

                detail="Empty audio file"

            )

        if len(audio_data) > max_size:

            raise HTTPException(

                status_code=413,

                detail="Audio file is too large"

            )


        # -----------------------------------
        # 10.3. VALIDATE AUDIO FORMAT
        # -----------------------------------

        suffix = Path(

            file.filename or ""

        ).suffix.lower()

        allowed_formats = {

            ".wav",

            ".webm",

            ".mp3",

            ".ogg",

            ".m4a",

            ".mp4"

        }

        if suffix not in allowed_formats:

            raise HTTPException(

                status_code=415,

                detail="Unsupported audio format"

            )

        # A WAV file must contain more
        # than an empty standard header.

        if suffix == ".wav" and len(audio_data) <= 44:

            raise HTTPException(

                status_code=400,

                detail="WAV file contains no audio data"

            )


        # -----------------------------------
        # 10.4. CREATE TEMPORARY AUDIO FILE
        # -----------------------------------

        with tempfile.NamedTemporaryFile(

            suffix=suffix,

            delete=False

        ) as temporary_file:

            audio_path = temporary_file.name

            temporary_file.write(audio_data)

        print(

            "[STT API] Temporary file created:",

            audio_path,

            flush=True

        )


        # -----------------------------------
        # 10.5. EXECUTE WHISPER STT
        # -----------------------------------

        print(

            "[STT API] Starting transcription...",

            flush=True

        )

        stt_result = transcribe_audio(

            audio_path

        )


        # -----------------------------------
        # 10.6. NORMALIZE STT RESPONSE
        # -----------------------------------

        # Support both STT implementations:
        #
        # 1. transcribe_audio returns text.
        #
        # 2. transcribe_audio returns
        #    (text, latency).

        if isinstance(stt_result, str):

            transcription = stt_result

        elif (

            isinstance(stt_result, tuple)

            and len(stt_result) >= 1

            and isinstance(stt_result[0], str)

        ):

            transcription = stt_result[0]

        else:

            raise RuntimeError(

                "Whisper returned an invalid transcription format."

            )

        transcription = transcription.strip()

        print(

            "[STT API] Transcription completed.",

            flush=True

        )

        print(

            "[STT API] Transcription characters:",

            len(transcription),

            flush=True

        )

        if not transcription:

            print(

                "[STT API] No speech detected.",

                flush=True

            )


        # -----------------------------------
        # 10.7. CALCULATE STT LATENCY
        # -----------------------------------

        latency = time.perf_counter() - start_time

        print(

            "[STT API] Latency:",

            round(latency, 3),

            "seconds",

            flush=True

        )


        # -----------------------------------
        # 10.8. RETURN TRANSCRIPTION
        # -----------------------------------

        # Always return text as a string.
        # Both React and Asterisk depend on
        # this response format.

        return {

            "text": transcription,

            "latency": round(latency, 3)

        }


    # -----------------------------------
    # 10.9. HANDLE HTTP ERRORS
    # -----------------------------------

    except HTTPException:

        raise


    # -----------------------------------
    # 10.10. HANDLE STT ERRORS
    # -----------------------------------

    except Exception as error:

        print(

            "[STT API ERROR]",

            error,

            flush=True

        )

        traceback.print_exc()

        raise HTTPException(

            status_code=500,

            detail="Speech recognition failed."

        )


    # -----------------------------------
    # 10.11. CLEAN UP TEMPORARY AUDIO
    # -----------------------------------

    finally:

        file.file.close()

        if audio_path is not None:

            Path(audio_path).unlink(

                missing_ok=True

            )


# ===================================
# 11. TEXT-TO-SPEECH API ENDPOINT
# ===================================

@app.post(

    "/synthesize",

    response_class=Response,

    responses={

        200: {

            "content": {

                "audio/wav": {}

            },

            "description": "Generated WAV audio"

        }

    }

)
def synthesize(request: TTSRequest):

    start_time = time.perf_counter()

    audio_path = None

    text = request.text.strip()


    # -----------------------------------
    # 11.1. VALIDATE TEXT
    # -----------------------------------

    if not text:

        raise HTTPException(

            status_code=400,

            detail="Text cannot be empty"

        )

    if len(text) > 2000:

        raise HTTPException(

            status_code=400,

            detail="Text is too long"

        )

    try:

        print(

            "[TTS API] Received text characters:",

            len(text),

            flush=True

        )


        # -----------------------------------
        # 11.2. CREATE TEMPORARY WAV FILE
        # -----------------------------------

        with tempfile.NamedTemporaryFile(

            suffix=".wav",

            delete=False

        ) as temporary_file:

            audio_path = temporary_file.name

        print(

            "[TTS API] Temporary file created:",

            audio_path,

            flush=True

        )


        # -----------------------------------
        # 11.3. GENERATE PIPER SPEECH
        # -----------------------------------

        print(

            "[TTS API] Starting Piper TTS...",

            flush=True

        )

        generate_speech(

            text,

            audio_path

        )

        print(

            "[TTS API] Piper TTS completed.",

            flush=True

        )


        # -----------------------------------
        # 11.4. VALIDATE GENERATED AUDIO
        # -----------------------------------

        audio_file = Path(audio_path)

        if not audio_file.exists():

            raise RuntimeError(

                "Generated audio file does not exist."

            )

        audio_data = audio_file.read_bytes()

        if len(audio_data) <= 44:

            raise RuntimeError(

                "Generated WAV contains no usable audio."

            )

        print(

            "[TTS API] Audio size:",

            len(audio_data),

            "bytes",

            flush=True

        )


        # -----------------------------------
        # 11.5. CALCULATE TTS LATENCY
        # -----------------------------------

        latency = time.perf_counter() - start_time

        print(

            "[TTS API] Latency:",

            round(latency, 3),

            "seconds",

            flush=True

        )


        # -----------------------------------
        # 11.6. RETURN GENERATED AUDIO
        # -----------------------------------

        return Response(

            content=audio_data,

            media_type="audio/wav",

            headers={

                "X-TTS-Latency": str(

                    round(latency, 3)

                )

            }

        )


    # -----------------------------------
    # 11.7. HANDLE HTTP ERRORS
    # -----------------------------------

    except HTTPException:

        raise


    # -----------------------------------
    # 11.8. HANDLE TTS ERRORS
    # -----------------------------------

    except Exception as error:

        print(

            "[TTS API ERROR]",

            error,

            flush=True

        )

        traceback.print_exc()

        raise HTTPException(

            status_code=500,

            detail="Speech generation failed."

        )


    # -----------------------------------
    # 11.9. CLEAN UP TEMPORARY AUDIO
    # -----------------------------------

    finally:

        if audio_path is not None:

            Path(audio_path).unlink(

                missing_ok=True

            )


# ===================================
# 12. STANDALONE APPLICATION EXECUTION
# ===================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(

        app,

        host="127.0.0.1",

        port=8000

    )