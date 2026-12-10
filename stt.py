# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import os
import time

from pathlib import Path
from faster_whisper import WhisperModel


# ===================================
# 2. MODEL CONFIGURATION
# ===================================

MODEL_SIZE = os.getenv("WHISPER_MODEL", "tiny")

DEVICE = "cpu"

COMPUTE_TYPE = "int8"


# ===================================
# 3. INITIALIZE WHISPER MODEL
# ===================================

print(
    f"[STT] Loading Whisper model: {MODEL_SIZE}",
    flush=True
)

start_time = time.perf_counter()

# Load the model once when the module is imported.
# Reuse the same model for every transcription.

model = WhisperModel(
    MODEL_SIZE,
    device=DEVICE,
    compute_type=COMPUTE_TYPE,
    local_files_only=True
)

loading_time = time.perf_counter() - start_time

print(
    "[STT] Model loaded successfully.",
    flush=True
)

print(
    f"[STT] Model loading time: {loading_time:.3f} seconds",
    flush=True
)


# ===================================
# 4. TRANSCRIBE CUSTOMER AUDIO
# ===================================

def transcribe_audio(audio_path):

    # Verify that the audio file exists.

    audio_file = Path(audio_path)

    if not audio_file.is_file():

        raise FileNotFoundError(
            f"Audio file not found: {audio_path}"
        )

    if audio_file.stat().st_size == 0:

        raise ValueError(
            "Audio file is empty."
        )

    start_time = time.perf_counter()

    print(
        "[STT] Transcribing audio...",
        flush=True
    )

    # Convert recorded customer speech into text.

    segments, info = model.transcribe(

        str(audio_file),

        language="en",

        beam_size=3,

        temperature=0.0,

        condition_on_previous_text=False,

        vad_filter=True,

        vad_parameters={
            "min_silence_duration_ms": 500,
            "speech_pad_ms": 300
        }
    )

    # Combine all recognized speech segments.

    text = " ".join(

        segment.text.strip()

        for segment in segments

        if segment.text.strip()

    ).strip()

    latency = time.perf_counter() - start_time

    print(
        "[STT] Transcription:", text,
        flush=True
    )

    print(
        f"[STT] Latency: {latency:.3f} seconds",
        flush=True
    )

    # Return a string compatible with FastAPI
    # and the telephone AGI bridge.

    return text


# ===================================
# 5. STANDALONE STT TEST
# ===================================

if __name__ == "__main__":

    print("\n===================================")

    print("WHISPER SPEECH-TO-TEXT TEST")

    print("===================================\n")

    audio_path = "customer.wav"

    try:

        result = transcribe_audio(audio_path)

        print("\nFinal transcription:", result)

        print("Return type:", type(result).__name__)

        print("\n[TEST] STT executed successfully.")

    except Exception as error:

        print("\n[TEST FAILED]", error)

        raise