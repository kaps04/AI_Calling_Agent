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

SESSION_STARTED = False

DIRECTION = (
    sys.argv[1]
    if len(sys.argv) > 1
    else "inbound"
)


# ===================================
# 3. TELEPHONE HANGUP HANDLING
# ===================================

def handle_hangup(signum, frame):

    raise SystemExit(0)


signal.signal(
    signal.SIGHUP,
    handle_hangup
)


# ===================================
# 4. READ ASTERISK CALL INFORMATION
# ===================================

def read_agi_environment():

    environment = {}

    for line in sys.stdin:

        line = line.strip()

        if not line:
            break

        key, separator, value = line.partition(":")

        if separator:

            environment[key.strip()] = value.strip()

    return environment


# ===================================
# 5. EXECUTE ASTERISK COMMANDS
# ===================================

def agi(command):

    # Standard output is reserved for AGI commands.

    print(command, flush=True)

    response = sys.stdin.readline().strip()

    if not response:
        raise SystemExit(0)

    if re.search(r"\bresult=-1\b", response):
        raise SystemExit(0)

    if not response.startswith("200 result="):

        raise RuntimeError(
            f"AGI command failed: {response}"
        )

    return response


# ===================================
# 6. COMMUNICATE WITH FASTAPI
# ===================================

def post_json(endpoint, payload, timeout=120):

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

        return response.read()


# ===================================
# 7. SPEECH-TO-TEXT
# ===================================

def transcribe_audio(filename):

    boundary = uuid4().hex

    audio_data = Path(filename).read_bytes()

    body = (

        f"--{boundary}\r\n"

        'Content-Disposition: form-data; '

        'name="file"; filename="customer.wav"\r\n'

        "Content-Type: audio/wav\r\n\r\n"

    ).encode()

    body += audio_data

    body += f"\r\n--{boundary}--\r\n".encode()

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

        result = json.loads(response.read())

    return result["text"].strip()


# ===================================
# 8. PROCESS CUSTOMER REQUEST
# ===================================

def process_message(message):

    global SESSION_STARTED

    SESSION_STARTED = True

    response = post_json(

        "/chat",

        {
            "message": message,
            "session_id": SESSION_ID
        }
    )

    return json.loads(response)


# ===================================
# 9. GENERATE AND PLAY AI SPEECH
# ===================================

def speak(text, directory):

    generated_file = directory / "generated.wav"

    telephone_file = directory / "telephone.wav"

    # Generate speech using Piper through FastAPI.

    audio_data = post_json(

        "/synthesize",

        {"text": text}

    )

    generated_file.write_bytes(audio_data)

    # Convert Piper audio to telephone-compatible
    # 8000 Hz, mono, 16-bit PCM audio.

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

        timeout=30
    )

    # Play the generated audio through Asterisk.
    # STREAM FILE requires a filename without extension.

    agi(
        f'STREAM FILE {telephone_file.with_suffix("")} ""'
    )


# ===================================
# 10. RECORD CUSTOMER TELEPHONE AUDIO
# ===================================

def record_customer(directory):

    recording = directory / "customer"

    audio_file = recording.with_suffix(".wav")

    # Remove previous audio to avoid processing
    # an old recording accidentally.

    audio_file.unlink(missing_ok=True)

    # Record until:
    # 1. Two seconds of silence.
    # 2. Maximum twenty-second recording.
    # 3. Customer presses the hash key.

    agi(

        f'RECORD FILE {recording} wav "#" '

        "20000 0 BEEP s=2"
    )

    if not audio_file.exists():

        return None

    if audio_file.stat().st_size <= 44:

        return None

    return audio_file


# ===================================
# 11. GENERATE GREETING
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
# 12. CONTINUOUS TELEPHONE CONVERSATION
# ===================================

def run_call():

    read_agi_environment()

    empty_turns = 0

    # Create a temporary directory for this call.
    # Audio files are deleted when the directory closes.

    with tempfile.TemporaryDirectory(

        prefix="ai-phone-"

    ) as temporary_directory:

        directory = Path(temporary_directory)

        # -----------------------------------
        # 12.1. PLAY INITIAL GREETING
        # -----------------------------------

        speak(
            get_greeting(),
            directory
        )

        # -----------------------------------
        # 12.2. CONTINUOUS CONVERSATION
        # -----------------------------------

        for turn in range(MAX_TURNS):

            audio_file = record_customer(directory)

            message = ""

            if audio_file:

                message = transcribe_audio(
                    audio_file
                )

            # -----------------------------------
            # 12.3. HANDLE SILENCE
            # -----------------------------------

            if not message:

                empty_turns += 1

                if empty_turns >= MAX_EMPTY_TURNS:

                    speak(

                        "I am unable to hear you. "

                        "Please call again. Goodbye.",

                        directory
                    )

                    break

                speak(

                    "I could not hear you clearly. "

                    "Could you please repeat?",

                    directory
                )

                continue

            empty_turns = 0

            # -----------------------------------
            # 12.4. EXECUTE AI AGENT
            # -----------------------------------

            result = process_message(message)

            response = result["response"]

            # -----------------------------------
            # 12.5. PLAY AI RESPONSE
            # -----------------------------------

            speak(
                response,
                directory
            )

            # -----------------------------------
            # 12.6. AUTOMATIC CALL TERMINATION
            # -----------------------------------

            if result.get("end_call", False):

                break

        else:

            speak(

                "We have reached the demonstration "

                "conversation limit. Goodbye.",

                directory
            )


# ===================================
# 13. CLOSE BACKEND SESSION
# ===================================

def close_backend_session():

    if not SESSION_STARTED:

        return

    try:

        post_json(

            f"/calls/{SESSION_ID}/end",

            {},

            timeout=10
        )

    except Exception as error:

        print(

            "[SESSION CLEANUP ERROR]",

            type(error).__name__,

            file=sys.stderr
        )


# ===================================
# 14. MAIN EXECUTION
# ===================================

if __name__ == "__main__":

    try:

        run_call()

    except Exception as error:

        print(

            "[TELEPHONE ERROR]",

            type(error).__name__,

            str(error),

            file=sys.stderr
        )

    finally:

        signal.signal(
            signal.SIGHUP,
            signal.SIG_IGN
        )

        close_backend_session()