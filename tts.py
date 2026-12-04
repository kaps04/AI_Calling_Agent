# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import wave
import subprocess

from pathlib import Path
from piper import PiperVoice

# Import speech formatting utility.

from speech_utils import prepare_text_for_tts


# ===================================
# 2. LOAD VOICE MODEL
# ===================================

BASE_DIR = Path(__file__).resolve().parent

VOICE_PATH = (
    BASE_DIR / "voices" / "en_US-lessac-medium.onnx"
)

print("[TTS] Loading voice model...")

# Load the pretrained Piper voice.

voice = PiperVoice.load(str(VOICE_PATH))

print("[TTS] Voice model loaded successfully.")


# ===================================
# 3. CONVERT TEXT INTO SPEECH
# ===================================

def generate_speech(text, filename="response.wav"):

    print("[TTS] Generating speech...")

    # Convert phone numbers, emails and IDs
    # into speech-friendly text.

    speech_text = prepare_text_for_tts(text)

    # Generate audio from the formatted text
    # and save it as a WAV file.

    with wave.open(str(filename), "wb") as file:

        voice.synthesize_wav(speech_text, file)

    print("[TTS] Audio saved:", filename)

    return filename


# ===================================
# 4. PLAY GENERATED AUDIO
# ===================================

def play_audio(filename):

    # afplay is the built-in macOS audio player.
    # Wait until audio playback is completed.

    subprocess.run(
        ["afplay", str(filename)],
        check=True
    )


# ===================================
# 5. TEST TEXT-TO-SPEECH
# ===================================

if __name__ == "__main__":

    test_cases = [

        "Hello! I am your AI customer support assistant.",

        "Phone number: 2025550142.",

        "Phone number: +9779801234567.",

        "Email: alex@example.com.",

        "Your customer ID is CUS-101.",

        "Your order ORD-105 has been shipped.",

        "Your total payment is 1500 dollars.",

        "Thank you for calling. Have a wonderful day. Goodbye!"

    ]

    for index, text in enumerate(test_cases, start=1):

        print("\n" + "=" * 50)

        print("TEST:", index)

        print("[ORIGINAL]", text)

        print(
            "[FORMATTED]",
            prepare_text_for_tts(text)
        )

        # Generate speech.

        filename = generate_speech(text)

        # Play generated audio.

        play_audio(filename)

    print("\n[TTS] All audio test cases completed.")