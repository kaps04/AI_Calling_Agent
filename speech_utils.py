
# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re


# ===================================
# 2. DEFINE NUMBER MAPPINGS
# ===================================

# Map individually spoken digits.

DIGIT_WORDS = {
    "zero": 0,
    "oh": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9
}


# Map numbers from ten to nineteen.

TEEN_WORDS = {
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19
}


# Map multiples of ten.

TENS_WORDS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90
}


# ===================================
# 3. CLEAN CUSTOMER TEXT
# ===================================

def clean_text(text):

    # Convert text to lowercase.

    cleaned = text.lower().strip()

    # Normalize apostrophes.

    cleaned = cleaned.replace("’", "'")

    # Remove punctuation at sentence boundaries.

    cleaned = cleaned.strip(".,!?").strip()

    # Normalize multiple spaces.

    cleaned = re.sub(r"\s+", " ", cleaned)

    return cleaned


# ===================================
# 4. CONVERT NUMBERS BELOW ONE HUNDRED
# ===================================

def parse_small_number(words):

    # Handle a single number word.

    if len(words) == 1:

        word = words[0]

        if word in DIGIT_WORDS:

            return DIGIT_WORDS[word]

        if word in TEEN_WORDS:

            return TEEN_WORDS[word]

        if word in TENS_WORDS:

            return TENS_WORDS[word]


    # Handle numbers such as twenty-five.

    if len(words) == 2:

        first, second = words

        if (
            first in TENS_WORDS
            and second in DIGIT_WORDS
            and DIGIT_WORDS[second] > 0
        ):

            return (
                TENS_WORDS[first] +
                DIGIT_WORDS[second]
            )

    return None


# ===================================
# 5. CONVERT SPOKEN NUMBERS INTO DIGITS
# ===================================

def spoken_number_to_digits(text):

    cleaned = clean_text(text)

    # Replace hyphens with spaces.

    cleaned = cleaned.replace("-", " ")

    words = cleaned.split()

    if not words:

        return None


    # -----------------------------------
    # 5.1. HANDLE NUMERIC INPUT
    # -----------------------------------

    # Example: 105

    if re.fullmatch(r"[0-9]+", cleaned):

        return cleaned


    # -----------------------------------
    # 5.2. HANDLE INDIVIDUAL DIGITS
    # -----------------------------------

    # Examples:
    # one zero five -> 105
    # one oh two   -> 102

    if all(
        word in DIGIT_WORDS
        for word in words
    ):

        return "".join(

            str(DIGIT_WORDS[word])

            for word in words

        )


    # -----------------------------------
    # 5.3. HANDLE HUNDRED-BASED NUMBERS
    # -----------------------------------

    # Examples:
    # one hundred and five
    # one hundred twenty-five
    # two hundred and fifty

    if "hundred" in words:

        if (
            len(words) < 2
            or words[1] != "hundred"
            or words[0] not in DIGIT_WORDS
            or DIGIT_WORDS[words[0]] == 0
        ):

            return None

        # Calculate the hundreds portion.

        total = DIGIT_WORDS[words[0]] * 100

        # Retrieve remaining number words.

        remaining = words[2:]

        if remaining and remaining[0] == "and":

            remaining = remaining[1:]

            if not remaining:

                return None

        # Example: one hundred.

        if not remaining:

            return str(total)

        # Convert the remaining portion.

        small_number = parse_small_number(
            remaining
        )

        if small_number is None:

            return None

        return str(total + small_number)


    # -----------------------------------
    # 5.4. HANDLE SMALL CARDINAL NUMBERS
    # -----------------------------------

    number = parse_small_number(words)

    if number is not None:

        return str(number)


    # -----------------------------------
    # 5.5. UNRECOGNIZED NUMBER
    # -----------------------------------

    return None


# ===================================
# 6. NORMALIZE SPOKEN ORDER ID
# ===================================

def normalize_order_id(text):

    # Preserve the original customer message.

    original_text = text

    cleaned = clean_text(text)


    # -----------------------------------
    # 6.1. REMOVE INTRODUCTORY PHRASES
    # -----------------------------------

    cleaned = re.sub(

        r"^(?:my order id is|"
        r"my order number is|"
        r"the order id is|"
        r"the order number is|"
        r"it is|it's|"
        r"order number|order id|order)\s+",

        "",

        cleaned

    )


    # -----------------------------------
    # 6.2. HANDLE NUMERIC ORDER IDS
    # -----------------------------------

    # Examples:
    # 105
    # ORD-105
    # ORD 105

    match = re.fullmatch(

        r"(?:ord[\s-]*)?([0-9]+)",

        cleaned

    )

    if match:

        return "ORD-" + match.group(1)


    # -----------------------------------
    # 6.3. REMOVE SPOKEN ORD PREFIX
    # -----------------------------------

    # Examples:
    # ORD one zero five
    # O R D one zero five

    cleaned = re.sub(

        r"^(?:ord[\s-]+|o\s+r\s+d[\s-]+)",

        "",

        cleaned

    )


    # -----------------------------------
    # 6.4. CONVERT SPOKEN NUMBER
    # -----------------------------------

    digits = spoken_number_to_digits(
        cleaned
    )

    if digits is not None:

        return "ORD-" + digits


    # -----------------------------------
    # 6.5. PRESERVE UNRECOGNIZED MESSAGES
    # -----------------------------------

    return original_text


# ===================================
# 7. CONTEXT-AWARE NORMALIZATION
# ===================================

def normalize_customer_message(
    text,
    awaiting_order_id=False
):

    # Do not normalize unrelated messages.

    if not awaiting_order_id:

        return text

    # Normalize only when the agent
    # is expecting an order ID.

    normalized_text = normalize_order_id(text)

    return normalized_text


# ===================================
# NORMALIZE SPOKEN EMAIL ADDRESSES
# ===================================

def normalize_email(text):

    # Clean the spoken email address.

    cleaned = clean_text(text)

    # Remove common introductory phrases.

    cleaned = re.sub(

        r"^(?:my email address is|"
        r"my email is|"
        r"email address is|"
        r"email is|"
        r"it is|it's)\s+",

        "",

        cleaned

    )


    # -----------------------------------
    # CONVERT SPOKEN EMAIL SYMBOLS
    # -----------------------------------

    replacements = {

        "at the rate": "@",

        "at sign": "@",

        "at": "@",

        "dot": ".",

        "period": ".",

        "underscore": "_",

        "under score": "_",

        "hyphen": "-",

        "dash": "-",

        "plus": "+"

    }

    for word, symbol in replacements.items():

        cleaned = re.sub(

            rf"\b{re.escape(word)}\b",

            lambda match: symbol,

            cleaned

        )


    # -----------------------------------
    # CONVERT SPOKEN DIGITS
    # -----------------------------------

    # Example:
    # john one two three -> john123

    for word, digit in DIGIT_WORDS.items():

        cleaned = re.sub(

            rf"\b{word}\b",

            str(digit),

            cleaned

        )


    # -----------------------------------
    # HANDLE SPACES
    # -----------------------------------

    # An email must contain exactly one @.

    if cleaned.count("@") != 1:

        return None

    local_part, domain = cleaned.split("@")

    # Remove spaces introduced by STT.

    local_part = re.sub(
        r"\s+", "", local_part
    )

    domain = re.sub(
        r"\s+", "", domain
    )

    email = local_part + "@" + domain


    # -----------------------------------
    # VALIDATE NORMALIZED EMAIL
    # -----------------------------------

    pattern = (

        r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+"

        r"@"

        r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+"

        r"[a-z]{2,}"

    )

    if not re.fullmatch(pattern, email):

        return None

    if (
        local_part.startswith(".")
        or local_part.endswith(".")
        or ".." in local_part
    ):

        return None

    if len(email) > 254 or len(local_part) > 64:

        return None

    return email


# ===================================
# NORMALIZE SPOKEN PHONE NUMBERS
# ===================================

def normalize_phone_number(text):

    # Clean customer message.

    cleaned = clean_text(text)


    # -----------------------------------
    # REMOVE INTRODUCTORY PHRASES
    # -----------------------------------

    cleaned = re.sub(

        r"^(?:my phone number is|"
        r"my mobile number is|"
        r"my number is|"
        r"phone number is|"
        r"mobile number is|"
        r"it is|it's)\s+",

        "",

        cleaned

    )


    # -----------------------------------
    # HANDLE INTERNATIONAL PREFIX
    # -----------------------------------

    cleaned = re.sub(

        r"^plus\s+",

        "+",

        cleaned

    )


    # -----------------------------------
    # HANDLE REPEATED SPOKEN DIGITS
    # -----------------------------------

    # Example:
    # double nine -> 99
    # triple zero -> 000

    def expand_repeated_digit(match):

        repetition = match.group(1)

        word = match.group(2)

        count = 2 if repetition == "double" else 3

        digit = DIGIT_WORDS.get(word, word)

        return str(digit) * count

    digit_pattern = "|".join(DIGIT_WORDS.keys())

    cleaned = re.sub(

        rf"\b(double|triple)\s+({digit_pattern}|[0-9])\b",

        expand_repeated_digit,

        cleaned

    )


    # -----------------------------------
    # CONVERT NUMBER WORDS INTO DIGITS
    # -----------------------------------

    for word, digit in DIGIT_WORDS.items():

        cleaned = re.sub(

            rf"\b{word}\b",

            str(digit),

            cleaned

        )


    # -----------------------------------
    # REMOVE PHONE FORMATTING
    # -----------------------------------

    # Example:
    # +1 (202) 555-0142
    # becomes +12025550142

    cleaned = re.sub(

        r"[\s().-]+",

        "",

        cleaned

    )


    # -----------------------------------
    # VALIDATE PHONE NUMBER
    # -----------------------------------

    # Basic validation:
    # optional + followed by 7-15 digits.

    if not re.fullmatch(

        r"\+?[0-9]{7,15}",

        cleaned

    ):

        return None

    return cleaned


# ===================================
# NORMALIZE SPOKEN CUSTOMER ID
# ===================================

def normalize_customer_id(text):

    cleaned = clean_text(text)

    # Remove introductory phrases.

    cleaned = re.sub(

        r"^(?:my customer id is|"
        r"customer id is|"
        r"customer id|it is|it's)\s+",

        "",

        cleaned

    )


    # Handle existing customer IDs.
    # Example: CUS-101 or UUID-based IDs.

    match = re.fullmatch(

        r"cus[\s-]*([0-9a-f]{32}|[0-9]+)",

        cleaned

    )

    if match:

        return "CUS-" + match.group(1).upper()


    # Remove spoken customer ID prefix.

    cleaned = re.sub(

        r"^(?:cus[\s-]+|c\s+u\s+s[\s-]+)",

        "",

        cleaned

    )


    # Reuse our existing number parser.

    digits = spoken_number_to_digits(cleaned)

    if digits is not None:

        return "CUS-" + digits

    return None

# ===================================
# FORMAT PHONE NUMBERS FOR SPEECH
# ===================================

def phone_to_speech(phone):

    if not phone:
        return "Not provided"

    digit_names = {
        "0": "zero",
        "1": "one",
        "2": "two",
        "3": "three",
        "4": "four",
        "5": "five",
        "6": "six",
        "7": "seven",
        "8": "eight",
        "9": "nine",
        "+": "plus"
    }

    spoken_parts = []

    for character in str(phone):

        if character in digit_names:

            spoken_parts.append(
                digit_names[character]
            )

    return " ".join(spoken_parts)


# ===================================
# FORMAT CUSTOMER IDS FOR SPEECH
# ===================================

def customer_id_to_speech(customer_id):

    if not customer_id:
        return ""

    characters = []

    for character in customer_id.upper():

        if character == "-":

            characters.append("dash")

        elif character.isdigit():

            characters.append(
                phone_to_speech(character)
            )

        else:

            characters.append(character)

    return " ".join(characters)


# ===================================
# FORMAT EMAIL ADDRESS FOR SPEECH
# ===================================

def email_to_speech(email):

    if not email:
        return "Not provided"

    replacements = {
        "@": " at ",
        ".": " dot ",
        "_": " underscore ",
        "-": " dash ",
        "+": " plus "
    }

    for symbol, word in replacements.items():

        email = email.replace(symbol, word)

    return email

# ===================================
# PREPARE AGENT RESPONSE FOR TTS
# ===================================

def prepare_text_for_tts(text):

    # -----------------------------------
    # FORMAT EMAIL ADDRESSES
    # -----------------------------------

    text = re.sub(
        r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
        lambda match: email_to_speech(
            match.group(0)
        ),
        text
    )


    # -----------------------------------
    # FORMAT CUSTOMER IDS
    # -----------------------------------

    text = re.sub(
        r"\bCUS-(?:[0-9A-F]{32}|[0-9]+)\b",
        lambda match: customer_id_to_speech(
            match.group(0)
        ),
        text,
        flags=re.IGNORECASE
    )


    # -----------------------------------
    # FORMAT ORDER IDS
    # -----------------------------------

    text = re.sub(
        r"\bORD-([0-9]+)\b",
        lambda match: (
            "O R D dash "
            + phone_to_speech(match.group(1))
        ),
        text,
        flags=re.IGNORECASE
    )


    # -----------------------------------
    # FORMAT PHONE NUMBERS
    # -----------------------------------

    text = re.sub(
        r"(?i)(phone(?: number)?\s*:\s*)"
        r"(\+?[0-9]{7,15})\b",
        lambda match: (
            match.group(1)
            + phone_to_speech(match.group(2))
        ),
        text
    )

    return text

# ===================================
# 8. AUTOMATED TEST CASES
# ===================================

def run_tests():

    test_cases = [

        ("105", True, "ORD-105"),

        ("ORD-105", True, "ORD-105"),

        ("one zero five", True, "ORD-105"),

        ("one oh two", True, "ORD-102"),

        ("one hundred and five", True, "ORD-105"),

        ("one hundred and twenty-five", True, "ORD-125"),

        ("two hundred and fifty", True, "ORD-250"),

        ("my order ID is 102", True, "ORD-102"),

        ("O R D one zero three", True, "ORD-103"),

        ("it's one hundred and four", True, "ORD-104"),

        ("three", False, "three"),

        ("I want five laptops", False, "I want five laptops"),

        ("I need a refund", True, "I need a refund"),

        ("Do you accept PayPal?", True, "Do you accept PayPal?"),

        ("one hundred and", True, "one hundred and")

    ]

    passed = 0

    print("\n" + "=" * 50)

    print("AUTOMATED NORMALIZATION TESTS")

    print("=" * 50)

    for text, awaiting, expected in test_cases:

        result = normalize_customer_message(

            text,

            awaiting_order_id=awaiting

        )

        if result == expected:

            passed += 1

            print("[PASS]", text, "->", result)

        else:

            print("[FAIL]", text)

            print("Expected:", expected)

            print("Received:", result)

    print("-" * 50)

    print(
        f"Tests passed: {passed}/{len(test_cases)}"
    )
# ===================================
# NORMALIZE SPOKEN OTP
# ===================================

def normalize_otp(text):

    if not isinstance(text, str):
        return None

    text = text.lower().strip()

    # Remove common introductory phrases.

    text = re.sub(
        r"^(?:my verification code is|"
        r"the verification code is|"
        r"my code is|"
        r"the code is|"
        r"my otp is|"
        r"otp is|"
        r"it is)\s*",
        "",
        text
    )

    # Remove punctuation.

    text = re.sub(
        r"[.,!?-]",
        " ",
        text
    )

    # Map spoken numbers to digits.

    digit_words = {

        "zero": "0",
        "oh": "0",
        "one": "1",
        "two": "2",
        "three": "3",
        "four": "4",
        "five": "5",
        "six": "6",
        "seven": "7",
        "eight": "8",
        "nine": "9"

    }

    parts = text.split()

    digits = []

    # Convert spoken words into digits.

    for part in parts:

        if part.isascii() and part.isdigit():

            digits.append(part)

        elif part in digit_words:

            digits.append(digit_words[part])

        else:

            return None

    otp = "".join(digits)

    # Accept exactly six digits.

    if re.fullmatch(r"[0-9]{6}", otp):

        return otp

    return None

# ===================================
# 9. INTERACTIVE TESTING
# ===================================

if __name__ == "__main__":

    print("=" * 50)

    print("Speech Normalization System")

    print("=" * 50)

    # Run automated tests first.

    run_tests()

    print("\nType 'exit' to stop.")

    while True:

        text = input("\nEnter text: ").strip()

        if text.lower() == "exit":

            break

        if not text:

            continue

        # Simulate the conversation state.

        awaiting = input(

            "Awaiting order ID? (y/n): "

        ).strip().lower() == "y"

        # Normalize the customer message.

        result = normalize_customer_message(

            text,

            awaiting_order_id=awaiting

        )

        print("\n[ORIGINAL]", text)

        print("[AWAITING ORDER ID]", awaiting)

        print("[NORMALIZED]", result)

        if result != text:

            print("[STATUS] Normalization applied")

        else:

            print("[STATUS] Original message preserved")

        print("-" * 50)


# ===================================
# EXTENDED ORDER ID NORMALIZATION
# ===================================

_original_normalize_customer_message = normalize_customer_message


def normalize_customer_message(
    text,
    awaiting_order_id=False
):

    import re

    # Handle separated digits during order tracking.

    if awaiting_order_id:

        cleaned = text.strip()

        if re.fullmatch(
            r"[0-9](?:[\s,.-]+[0-9]){2}[.!?]?",
            cleaned
        ):

            digits = re.sub(
                r"[^0-9]",
                "",
                cleaned
            )

            return f"ORD-{digits}"

    # Preserve all previously working behavior.

    return _original_normalize_customer_message(
        text,
        awaiting_order_id=awaiting_order_id
    )
