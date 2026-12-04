# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re


# ===================================
# 2. DEFINE CALL TERMINATION PHRASES
# ===================================

END_CALL_PHRASES = {

    "bye",

    "goodbye",

    "good bye",

    "bye bye",

    "thank you goodbye",

    "thanks goodbye",

    "end call",

    "end the call",

    "hang up",

    "disconnect",

    "please end the call",

    "i want to end the call",

    "thank you bye"

}


# These phrases should only end a call
# when the agent has asked whether the
# customer needs further assistance.

CONTEXTUAL_END_PHRASES = {

    "that's all",

    "that is all",

    "no that's all",

    "no thank you",

    "no thanks",

    "nothing else",

    "i don't need anything else",

    "that's it",

    "no"

}


# ===================================
# 3. NORMALIZE CUSTOMER MESSAGE
# ===================================

def normalize_call_message(message):

    message = message.lower().strip()

    message = message.replace("’", "'")

    message = re.sub(
        r"[,!.?]+",
        " ",
        message
    )

    message = re.sub(
        r"\s+",
        " ",
        message
    )

    return message.strip()


# ===================================
# 4. DETECT CALL TERMINATION
# ===================================

def should_end_call(
    message,
    awaiting_more_help=False
):

    cleaned = normalize_call_message(
        message
    )

    # Explicit call termination.

    if cleaned in END_CALL_PHRASES:

        return True

    # Context-dependent termination.

    if awaiting_more_help:

        if cleaned in CONTEXTUAL_END_PHRASES:

            return True

    return False


# ===================================
# 5. GENERATE GOODBYE RESPONSE
# ===================================

def get_goodbye_response():

    return (
        "Thank you for calling. "
        "Have a wonderful day. Goodbye!"
    )


# ===================================
# 6. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    test_cases = [

        ("Goodbye", False, True),

        ("End the call", False, True),

        ("Hang up", False, True),

        ("Thanks, goodbye", False, True),

        ("No, that's all", True, True),

        ("Nothing else", True, True),

        ("No", True, True),

        ("No", False, False),

        ("Thank you", False, False),

        ("Where is my order?", False, False),

        ("Yes, confirm", False, False),

        ("Skip", False, False)

    ]

    passed = 0

    for message, context, expected in test_cases:

        result = should_end_call(

            message,

            awaiting_more_help=context

        )

        if result == expected:

            passed += 1

            print("[PASS]", message, result)

        else:

            print("[FAIL]", message, result)

    print(
        f"\nTests passed: "
        f"{passed}/{len(test_cases)}"
    )