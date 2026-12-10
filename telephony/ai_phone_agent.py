#!/usr/bin/env python3

# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import sys
import re
import json
import signal
import tempfile
import subprocess
import logging
import traceback

from pathlib import Path
from uuid import uuid4
from urllib.request import Request, urlopen


# ===================================
# 2. CONFIGURATION
# ===================================

API_URL = "http://127.0.0.1:8000"

SESSION_ID = str(uuid4())

MAX_TURNS = 40

MAX_EMPTY_TURNS = 3

MAX_PROCESSING_ERRORS = 3

RECORDING_TIMEOUT = 20000

RECORDING_SILENCE = 2

SESSION_STARTED = False

TELEPHONE_SESSION_STARTED = False

DIRECTION = (
    sys.argv[1]
    if len(sys.argv) > 1
    else "inbound"
)

if DIRECTION not in {"inbound", "outbound"}:

    DIRECTION = "inbound"


# ===================================
# 3. LOGGING CONFIGURATION
# ===================================

# AGI uses standard output for communication
# with Asterisk.
#
# Application logs must therefore go to
# a separate log file or standard error.

logging.basicConfig(

    filename="/tmp/ai_phone_agent_debug.log",

    level=logging.DEBUG,

    format=(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(message)s"
    )
)

logger = logging.getLogger("telephone_agent")


# ===================================
# 4. TELEPHONE HANGUP HANDLING
# ===================================

def handle_hangup(signum, frame):

    logger.info(
        "Received telephone hangup signal."
    )

    raise SystemExit(0)


signal.signal(

    signal.SIGHUP,

    handle_hangup
)


# ===================================
# 5. READ ASTERISK CALL INFORMATION
# ===================================

def read_agi_environment():

    environment = {}

    while True:

        line = sys.stdin.readline()

        if not line:

            raise SystemExit(0)

        line = line.strip()

        if not line:
            break

        key, separator, value = line.partition(":")

        if separator:

            environment[key.strip()] = value.strip()

    logger.info(

        "Asterisk channel: %s",

        environment.get("agi_channel")
    )

    logger.info(

        "Call direction: %s",

        DIRECTION
    )

    return environment


# ===================================
# 6. EXECUTE ASTERISK COMMANDS
# ===================================

def agi(command):

    logger.debug(

        "AGI command: %s",

        command
    )

    # Send command to Asterisk.

    print(
        command,
        flush=True
    )

    # Receive response from Asterisk.

    response = sys.stdin.readline().strip()

    logger.debug(

        "AGI response: %s",

        response
    )

    # Empty response indicates that the AGI
    # communication channel has closed.

    if not response:

        logger.warning(
            "Asterisk communication closed."
        )

        raise SystemExit(0)

    # Asterisk returns -1 for certain
    # hangup or command failure conditions.

    if re.search(

        r"\bresult=-1\b",

        response

    ):

        logger.warning(
            "Asterisk returned result=-1."
        )

        raise SystemExit(0)

    # Validate AGI response format.

    if not response.startswith("200 result="):

        raise RuntimeError(

            f"AGI command failed: {response}"
        )

    return response


# ===================================
# 7. COMMUNICATE WITH FASTAPI
# ===================================

def post_json(endpoint, payload, timeout=120):

    logger.info(

        "Calling backend endpoint: %s",

        endpoint
    )

    request = Request(

        API_URL + endpoint,

        data=json.dumps(payload).encode(),

        headers={

            "Content-Type": "application/json"
        },

        method="POST"
    )

    with urlopen(

        request,

        timeout=timeout

    ) as response:

        data = response.read()

        logger.info(

            "Backend response: HTTP %s | %s bytes",

            response.status,

            len(data)
        )

        return data


# ===================================
# 8. REGISTER TELEPHONE SESSION
# ===================================

def register_telephone_session():

    global TELEPHONE_SESSION_STARTED

    try:

        post_json(

            "/telephony/sessions",

            {

                "session_id": SESSION_ID,

                "direction": DIRECTION
            },

            timeout=10
        )

        TELEPHONE_SESSION_STARTED = True

        logger.info(

            "Telephone session registered: %s",

            SESSION_ID
        )

    except Exception:

        # Telephone history failure should not
        # prevent the actual conversation.

        logger.exception(

            "Telephone session registration failed."
        )


# ===================================
# 9. SPEECH-TO-TEXT
# ===================================

def transcribe_audio(filename):

    logger.info(

        "Starting speech recognition."
    )

    boundary = uuid4().hex

    audio_data = Path(filename).read_bytes()

    logger.info(

        "Audio submitted: %s bytes",

        len(audio_data)
    )

    # Construct multipart/form-data request.

    body = (

        f"--{boundary}\r\n"

        'Content-Disposition: form-data; '

        'name="file"; filename="customer.wav"\r\n'

        "Content-Type: audio/wav\r\n\r\n"

    ).encode()

    body += audio_data

    body += (

        f"\r\n--{boundary}--\r\n"

    ).encode()

    request = Request(

        API_URL + "/transcribe",

        data=body,

        headers={

            "Content-Type":
                f"multipart/form-data; boundary={boundary}"
        },

        method="POST"
    )

    with urlopen(

        request,

        timeout=120

    ) as response:

        result = json.loads(

            response.read()
        )

    text = result.get("text", "")

    if not isinstance(text, str):

        raise ValueError(

            "Invalid transcription response."
        )

    text = text.strip()

    logger.info(

        "Speech recognition completed. Characters: %s",

        len(text)
    )

    return text


# ===================================
# 10. PROCESS CUSTOMER REQUEST
# ===================================

def process_message(message):

    global SESSION_STARTED

    logger.info(

        "Processing customer message."
    )

    # Use the same session ID throughout
    # the entire telephone conversation.

    SESSION_STARTED = True

    response = post_json(

        "/chat",

        {

            "message": message,

            "session_id": SESSION_ID
        }
    )

    result = json.loads(response)

    if not isinstance(result, dict):

        raise ValueError(

            "Invalid response from AI backend."
        )

    if not isinstance(result.get("response"), str):

        raise ValueError(

            "AI response text is missing or invalid."
        )

    logger.info(

        "Intent=%s | Awaiting order=%s | End call=%s",

        result.get("intent"),

        result.get("awaiting_order_id"),

        result.get("end_call")
    )

    return result


# ===================================
# 11. GENERATE AND PLAY AI SPEECH
# ===================================

def speak(text, directory):

    if not isinstance(text, str) or not text.strip():

        raise ValueError(
            "Speech text cannot be empty."
        )

    logger.info(

        "Generating AI speech."
    )

    generated_file = directory / "generated.wav"

    telephone_file = directory / "telephone.wav"

    # Remove previous audio files.

    generated_file.unlink(missing_ok=True)

    telephone_file.unlink(missing_ok=True)

    # Generate speech through Piper.

    audio_data = post_json(

        "/synthesize",

        {"text": text}
    )

    if not audio_data:

        raise RuntimeError(

            "Backend returned empty speech audio."
        )

    generated_file.write_bytes(audio_data)

    # Convert Piper output into an Asterisk-compatible
    # telephone audio format:
    #
    # 8000 Hz
    # Mono
    # 16-bit PCM

    subprocess.run(

        [

            "ffmpeg",

            "-y",

            "-loglevel", "error",

            "-i", str(generated_file),

            "-ar", "8000",

            "-ac", "1",

            "-c:a", "pcm_s16le",

            str(telephone_file)

        ],

        check=True,

        timeout=30,

        capture_output=True
    )

    # Verify that telephone audio exists.

    if not telephone_file.exists():

        raise RuntimeError(

            "Converted telephone audio was not created."
        )

    if telephone_file.stat().st_size <= 44:

        raise RuntimeError(

            "Converted telephone audio is empty."
        )

    logger.info(

        "Playing telephone audio: %s bytes",

        telephone_file.stat().st_size
    )

    # Asterisk STREAM FILE expects a filename
    # without the file extension.

    response = agi(

        f'STREAM FILE {telephone_file.with_suffix("")} ""'
    )

    logger.info(

        "Telephone playback completed: %s",

        response
    )


# ===================================
# 12. RECORD CUSTOMER TELEPHONE AUDIO
# ===================================

def record_customer(directory):

    recording = directory / "customer"

    audio_file = recording.with_suffix(".wav")

    # Prevent accidental reuse of old audio.

    audio_file.unlink(missing_ok=True)

    logger.info(

        "Starting customer recording."
    )

    # Recording stops when:
    #
    # 1. Customer stops speaking.
    # 2. Maximum recording duration is reached.
    # 3. Customer presses the hash key.

    response = agi(

        f'RECORD FILE {recording} wav "#" '

        f"{RECORDING_TIMEOUT} 0 BEEP "

        f"s={RECORDING_SILENCE}"
    )

    logger.info(

        "Recording response: %s",

        response
    )

    # A recording timeout is not automatically
    # treated as an error. Check the audio file.

    if not audio_file.exists():

        logger.warning(

            "Recorded audio file does not exist."
        )

        return None

    file_size = audio_file.stat().st_size

    logger.info(

        "Recorded audio size: %s bytes",

        file_size
    )

    # A WAV file containing only its header
    # does not contain useful speech.

    if file_size <= 44:

        logger.warning(

            "Recorded audio is empty."
        )

        return None

    return audio_file


# ===================================
# 13. TELEPHONE KEYPAD ORDER FALLBACK
# ===================================

def collect_order_id(directory):

    logger.info(

        "Offering keypad order ID fallback."
    )

    speak(

        "You may enter your three digit order number "

        "using your telephone keypad after the beep. "

        "Or wait to continue speaking.",

        directory
    )

    # GET DATA collects DTMF digits.
    #
    # beep: sound played before collecting digits
    # 8000: digit collection timeout in milliseconds
    # 3: maximum number of digits

    response = agi(

        "GET DATA beep 8000 3"
    )

    match = re.search(

        r"\bresult=([0-9]{3})(?=\s|$)",

        response
    )

    if match:

        order_id = f"ORD-{match.group(1)}"

        logger.info(

            "Order ID received through keypad."
        )

        return order_id

    logger.info(

        "No complete keypad order ID received."
    )

    return ""


# ===================================
# 14. GENERATE CALL GREETING
# ===================================

def get_greeting():

    if DIRECTION == "outbound":

        return (

            "Hello. This is an AI customer support "

            "assistant calling for an authorized "

            "demonstration. How can I help you today?"
        )

    return (

        "Hello! Thank you for calling. "

        "I am your AI customer support assistant. "

        "How can I help you today?"
    )


# ===================================
# 15. HANDLE EMPTY CUSTOMER INPUT
# ===================================

def handle_empty_input(empty_turns, directory):

    logger.warning(

        "Empty customer input. Attempt: %s",

        empty_turns
    )

    if empty_turns >= MAX_EMPTY_TURNS:

        speak(

            "I am unable to hear you clearly. "

            "Please call again. Goodbye.",

            directory
        )

        return False

    speak(

        "I could not hear you clearly. "

        "Could you please repeat after the beep?",

        directory
    )

    return True


# ===================================
# 16. CONTINUOUS TELEPHONE CONVERSATION
# ===================================

def run_call():

    # Read the initial Asterisk environment.

    read_agi_environment()

    # Register inbound or outbound metadata.

    register_telephone_session()

    # Initialize conversation counters.

    empty_turns = 0

    processing_errors = 0

    awaiting_order_id = False

    order_attempts = 0

    # Temporary audio files are removed
    # automatically when the call ends.

    with tempfile.TemporaryDirectory(

        prefix="ai-phone-"

    ) as temporary_directory:

        directory = Path(temporary_directory)

        logger.info(

            "Temporary audio directory created."
        )

        # ===================================
        # 16.1. INITIAL GREETING
        # ===================================

        speak(

            get_greeting(),

            directory
        )

        # ===================================
        # 16.2. CONVERSATION LOOP
        # ===================================

        for turn in range(MAX_TURNS):

            logger.info(

                "Starting conversation turn %s",

                turn + 1
            )

            message = ""

            try:

                # ===================================
                # 16.3. OPTIONAL KEYPAD FALLBACK
                # ===================================

                if awaiting_order_id and order_attempts >= 1:

                    message = collect_order_id(

                        directory
                    )

                # ===================================
                # 16.4. RECORD CUSTOMER SPEECH
                # ===================================

                if not message:

                    audio_file = record_customer(

                        directory
                    )

                    # ===================================
                    # 16.5. TRANSCRIBE CUSTOMER SPEECH
                    # ===================================

                    if audio_file:

                        message = transcribe_audio(

                            audio_file
                        )

                # ===================================
                # 16.6. HANDLE SILENCE
                # ===================================

                if not message:

                    empty_turns += 1

                    should_continue = handle_empty_input(

                        empty_turns,

                        directory
                    )

                    if not should_continue:

                        logger.info(

                            "Ending call after empty input limit."
                        )

                        break

                    continue

                empty_turns = 0

                # ===================================
                # 16.7. PROCESS AI REQUEST
                # ===================================

                result = process_message(message)

                response = result["response"]

                # ===================================
                # 16.8. UPDATE ORDER TRACKING STATE
                # ===================================

                previously_waiting = awaiting_order_id

                awaiting_order_id = (

                    result.get("awaiting_order_id") is True
                )

                if awaiting_order_id and previously_waiting:

                    order_attempts += 1

                else:

                    order_attempts = 0

                logger.info(

                    "Order state: awaiting=%s | attempts=%s",

                    awaiting_order_id,

                    order_attempts
                )

                # ===================================
                # 16.9. GENERATE AI VOICE RESPONSE
                # ===================================

                speak(

                    response,

                    directory
                )

                # A successful turn resets
                # the processing error counter.

                processing_errors = 0

                # ===================================
                # 16.10. AUTOMATIC CALL TERMINATION
                # ===================================

                if result.get("end_call") is True:

                    logger.info(

                        "Agent requested call termination."
                    )

                    break

            # ===================================
            # 16.11. ERROR RECOVERY
            # ===================================

            except Exception:

                processing_errors += 1

                logger.exception(

                    "Conversation turn failed. Error attempt: %s",

                    processing_errors
                )

                if processing_errors >= MAX_PROCESSING_ERRORS:

                    logger.error(

                        "Maximum processing errors reached."
                    )

                    try:

                        speak(

                            "I am experiencing a technical problem. "

                            "Please call again later. Goodbye.",

                            directory
                        )

                    except Exception:

                        logger.exception(

                            "Unable to play final error message."
                        )

                    break

                # Attempt to recover instead of
                # disconnecting immediately.

                try:

                    speak(

                        "I experienced a temporary technical problem. "

                        "Could you please repeat your request?",

                        directory
                    )

                except Exception:

                    logger.exception(

                        "Unable to play recovery message."
                    )

                    break

                continue

        # ===================================
        # 16.12. CONVERSATION LIMIT
        # ===================================

        else:

            logger.info(

                "Maximum conversation turns reached."
            )

            speak(

                "We have reached the demonstration "

                "conversation limit. Goodbye.",

                directory
            )


# ===================================
# 17. CLOSE BACKEND SESSION
# ===================================

def close_backend_session():

    # Close LangGraph conversation memory
    # and normal call history.

    if SESSION_STARTED:

        try:

            post_json(

                f"/calls/{SESSION_ID}/end",

                {},

                timeout=10
            )

            logger.info(

                "Conversation session closed."
            )

        except Exception:

            logger.exception(

                "Conversation session cleanup failed."
            )

    # Close telephone-specific metadata.

    if TELEPHONE_SESSION_STARTED:

        try:

            post_json(

                f"/telephony/sessions/{SESSION_ID}/end",

                {},

                timeout=10
            )

            logger.info(

                "Telephone history session closed."
            )

        except Exception:

            logger.exception(

                "Telephone history cleanup failed."
            )


# ===================================
# 18. MAIN EXECUTION
# ===================================

if __name__ == "__main__":

    logger.info(

        "==================================="
    )

    logger.info(

        "Starting AI telephone session."
    )

    logger.info(

        "Session ID: %s",

        SESSION_ID
    )

    logger.info(

        "Direction: %s",

        DIRECTION
    )

    try:

        run_call()

    except SystemExit as error:

        logger.info(

            "AGI session exit: %s",

            error.code
        )

        raise

    except Exception as error:

        # Save the complete traceback in our
        # telephone debugging log.

        logger.exception(

            "Fatal telephone agent error."
        )

        # Standard error is safe for diagnostics.
        # Standard output remains reserved for AGI.

        print(

            "[TELEPHONE ERROR]",

            type(error).__name__,

            str(error),

            file=sys.stderr
        )

        traceback.print_exc(

            file=sys.stderr
        )

        sys.exit(1)

    finally:

        # Prevent repeated hangup signals
        # from interrupting session cleanup.

        signal.signal(

            signal.SIGHUP,

            signal.SIG_IGN
        )

        close_backend_session()

        logger.info(

            "Telephone session ended: %s",

            SESSION_ID
        )

        logger.info(

            "==================================="
        )