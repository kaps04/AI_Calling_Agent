# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re
import ollama


# ===================================
# 2. DEFINE CONFIGURATION
# ===================================

MODEL = "qwen2.5:1.5b"

VALID_INTENTS = {
    "order_status",
    "refund",
    "business_hours",
    "human_support",
    "general",
    "chitchat",
    "clarification",
    "customer_registration",
    "customer_lookup",
    "customer_update",
    "support_ticket",
    "business_request"
}


# ===================================
# 3. NORMALIZE CUSTOMER MESSAGE
# ===================================

def normalize_message(message):

    text = message.lower().strip()

    text = text.replace("’", "'")

    text = re.sub(r"\s+", " ", text)

    return text.strip(" .!?,")


# ===================================
# 4. MATCH REGULAR EXPRESSIONS
# ===================================

def matches_patterns(text, patterns):

    return any(
        re.search(pattern, text)
        for pattern in patterns
    )


# ===================================
# 5. DETECT CUSTOMER MANAGEMENT INTENT
# ===================================

def detect_customer_intent(text):

    # -----------------------------------
    # CUSTOMER REGISTRATION
    # -----------------------------------

    registration_patterns = [

        r"^register$",

        r"\bregister as (?:a )?(?:new )?customer\b",

        r"\bregister (?:me|myself)\b",

        r"\bregister (?:a )?new account\b",

        r"\b(?:register|create|open) "
        r"(?:a |my )?(?:new )?(?:customer )?account\b",

        r"\bsign up\b",

        r"\bsign me up\b",

        r"\bbecome (?:a )?(?:new )?customer\b",

        r"\bnew customer registration\b"

    ]

    if matches_patterns(text, registration_patterns):

        return "customer_registration"

    # -----------------------------------
    # CUSTOMER PROFILE UPDATE
    # -----------------------------------

    update_patterns = [

        r"\b(?:update|change|modify|edit)\b.*"
        r"\b(?:email|phone|mobile|name|profile|"
        r"account details|customer information|"
        r"account information|contact information)\b"

    ]

    if matches_patterns(text, update_patterns):

        return "customer_update"

    # -----------------------------------
    # CUSTOMER ACCOUNT LOOKUP
    # -----------------------------------

    lookup_patterns = [

        r"\b(?:find|check|retrieve|show|view|"
        r"look up|access)\b.*"
        r"\b(?:account|profile|customer details)\b",

        r"\bmy customer id\b",

        r"\bmy customer number\b",

        r"\bmy account info(?:rmation)?\b",

        r"\bmy account details\b",

        r"\bmy customer info(?:rmation)?\b",

        r"\bverify my identity\b",

        r"\bverify my account\b",

        r"\bdo i have an account\b",

        r"\bam i (?:already )?registered\b",

        r"^cus-(?:[0-9]+|[a-f0-9]{32})$"

    ]

    if matches_patterns(text, lookup_patterns):

        return "customer_lookup"

    return None


# ===================================
# 6. DETECT SUPPORT TICKET INTENT
# ===================================

def detect_ticket_intent(text):

    ticket_patterns = [

        r"\b(?:create|open|raise|submit) "
        r"(?:a )?(?:support )?ticket\b",

        r"\breport (?:a |an )?(?:problem|issue)\b",

        r"\b(?:file|make) (?:a )?complaint\b",

        r"\b(?:my )?(?:support )?ticket status\b",

        r"\bstatus of my (?:support )?ticket\b",

        r"\b(?:check|track) my (?:support )?ticket\b",

        r"\b(?:show|list) (?:my )?(?:support )?tickets\b",

        r"\bmy (?:support )?tickets\b",

        r"\b(?:my )?latest ticket\b",

        r"\btkt-[a-f0-9]{12}\b"

    ]

    if matches_patterns(text, ticket_patterns):

        return "support_ticket"

    return None


# ===================================
# 7. DETECT APPOINTMENT AND SALES INTENT
# ===================================

def detect_business_intent(text):

    # -----------------------------------
    # APPOINTMENT REQUESTS
    # -----------------------------------

    appointment_patterns = [

        r"\b(?:book|schedule|request|arrange) "
        r"(?:an? )?(?:appointment|consultation|meeting)\b",

        r"\b(?:want|need|would like) "
        r"(?:an? )?(?:appointment|consultation|meeting)\b",

        r"^appointment$",

        r"^consultation$"

    ]

    if matches_patterns(text, appointment_patterns):

        return "business_request"

    # -----------------------------------
    # SALES AND LEAD GENERATION
    # -----------------------------------

    sales_patterns = [

        r"\binterested in (?:your|buying|purchasing)\b",

        r"\b(?:request|get|need|want) "
        r"(?:a )?(?:sales quote|quotation|price quote)\b",

        r"\bcontact (?:your )?sales team\b",

        r"\bspeak (?:to|with) (?:your )?sales team\b",

        r"\btalk (?:to|with) (?:your )?sales team\b",

        r"\bhave a sales inquiry\b",

        r"\bsales inquiry\b",

        r"\bsales enquiry\b"

    ]

    if matches_patterns(text, sales_patterns):

        return "business_request"

    return None


# ===================================
# 8. RULE-BASED INTENT CLASSIFICATION
# ===================================

def rule_based_intent(message):

    text = normalize_message(message)

    # -----------------------------------
    # EMPTY OR UNCLEAR MESSAGES
    # -----------------------------------

    if not text:

        return "clarification"

    clarification_messages = {

        "yes",
        "no",
        "okay",
        "ok",
        "sure",
        "maybe",
        "cancel",
        "stop",
        "help",
        "what",
        "hmm",
        "i don't know"

    }

    if text in clarification_messages:

        return "clarification"

    # -----------------------------------
    # GREETINGS AND CHITCHAT
    # -----------------------------------

    greetings = {

        "hi",
        "hello",
        "hey",
        "good morning",
        "good afternoon",
        "good evening",
        "how are you",
        "how are you doing",
        "thank you",
        "thanks",
        "who are you",
        "bye",
        "goodbye"

    }

    if text in greetings:

        return "chitchat"

    # -----------------------------------
    # NEGATED BUSINESS REQUESTS
    # -----------------------------------

    # Prevent obvious negative or cancellation
    # commands from starting a new workflow.

    negative_patterns = [

        r"\b(?:don't|do not|never)\s+"
        r"(?:want to\s+)?"
        r"(?:register|sign up|create|open|update|"
        r"change|book|schedule|submit|report)\b",

        r"^(?:cancel|stop)\b"

    ]

    if matches_patterns(text, negative_patterns):

        return "clarification"

    # -----------------------------------
    # HUMAN SUPPORT REQUESTS
    # -----------------------------------

    human_patterns = [

        r"\b(?:speak|talk) (?:to|with) "
        r"(?:a |an )?(?:human|real person|human agent|"
        r"representative|agent)\b",

        r"\bhuman representative\b",

        r"\btransfer me\b",

        r"\bconnect me to (?:a )?human\b",

        r"\bi want a human\b"

    ]

    if matches_patterns(text, human_patterns):

        return "human_support"

    # -----------------------------------
    # SUPPORT TICKET REQUESTS
    # -----------------------------------

    ticket_intent = detect_ticket_intent(text)

    if ticket_intent:

        return ticket_intent

    # -----------------------------------
    # CUSTOMER MANAGEMENT REQUESTS
    # -----------------------------------

    customer_intent = detect_customer_intent(text)

    if customer_intent:

        return customer_intent

    # -----------------------------------
    # APPOINTMENT AND SALES REQUESTS
    # -----------------------------------

    business_intent = detect_business_intent(text)

    if business_intent:

        return business_intent

    # -----------------------------------
    # ORDER IDENTIFIERS
    # -----------------------------------

    if re.fullmatch(r"ord[\s-]*\d+", text):

        return "order_status"

    # A number alone requires conversation
    # context to identify its purpose.

    if re.fullmatch(r"\d+", text):

        return "clarification"

    # -----------------------------------
    # REFUND REQUESTS
    # -----------------------------------

    refund_patterns = [

        r"\brefund\b",

        r"\brefund policy\b",

        r"\breturn policy\b",

        r"\breturn (?:my|the|a) (?:item|product|order)\b",

        r"\bmoney back\b"

    ]

    if matches_patterns(text, refund_patterns):

        return "refund"

    # -----------------------------------
    # ORDER STATUS REQUESTS
    # -----------------------------------

    order_patterns = [

        r"\border status\b",

        r"\bstatus of my order\b",

        r"\btrack (?:my|the) (?:order|package)\b",

        r"\bwhere is my (?:order|package)\b",

        r"\bcheck my order\b",

        r"\bwhen will my order arrive\b",

        r"\bhas my order shipped\b",

        r"\bhas my order been delivered\b",

        r"\bord[\s-]*\d+\b"

    ]

    if matches_patterns(text, order_patterns):

        return "order_status"

    # -----------------------------------
    # BUSINESS HOURS REQUESTS
    # -----------------------------------

    hours_patterns = [

        r"\bbusiness hours\b",

        r"\bopening hours\b",

        r"\bworking hours\b",

        r"\boperating hours\b",

        r"\bwhen (?:do|are) you open\b",

        r"\bwhen do you close\b",

        r"\bwhat time do you (?:open|close)\b",

        r"\bare you open\b",

        r"\bopen on (?:weekends|saturday|sunday)\b"

    ]

    if matches_patterns(text, hours_patterns):

        return "business_hours"

    # -----------------------------------
    # GENERAL COMPANY INFORMATION
    # -----------------------------------

    general_patterns = [

        r"\bpaypal\b",

        r"\bpayment methods?\b",

        r"\bpayment options?\b",

        r"\bcredit cards?\b",

        r"\bshipping (?:cost|fee|policy|options|time)\b",

        r"\bdelivery (?:cost|fee|policy|options|time)\b",

        r"\bfree shipping\b",

        r"\bexpress shipping\b",

        r"\bcash on delivery\b"

    ]

    if matches_patterns(text, general_patterns):

        return "general"

    # Use the LLM if no rule matches.

    return None


# ===================================
# 9. LLM-BASED INTENT CLASSIFICATION
# ===================================

def llm_based_intent(message):

    system_prompt = """

You are an intent classifier for an AI business
calling agent.

Classify the customer message into exactly
one of the following intents:

order_status:
Tracking an existing order or checking delivery.

refund:
Questions about refunds, returns and refund policies.

business_hours:
Questions about opening and closing times.

human_support:
Requests to speak with a human representative.

general:
Company policies, payment methods, shipping
information and other business questions.

chitchat:
Greetings, thanks and casual conversation.

clarification:
Unclear, incomplete, negated or ambiguous requests.

customer_registration:
Registering or creating a new customer account.

customer_lookup:
Finding an existing account, retrieving a customer
ID or verifying customer identity.

customer_update:
Changing existing customer account information.

support_ticket:
Creating support tickets, reporting complaints,
checking ticket status or listing support tickets.

business_request:
Requesting appointments, consultations, meetings,
sales quotes or recording sales inquiries.

Examples:

"Where is my order?" -> order_status

"What is your refund policy?" -> refund

"When do you open?" -> business_hours

"I want to speak with a human" -> human_support

"Do you accept PayPal?" -> general

"Hello" -> chitchat

"Maybe" -> clarification

"I want to register" -> customer_registration

"What is my customer ID?" -> customer_lookup

"Change my phone number" -> customer_update

"Create a support ticket" -> support_ticket

"Check my ticket status" -> support_ticket

"Book an appointment" -> business_request

"I am interested in your products" -> business_request

Return only the exact intent label.

Do not explain your answer.

"""

    try:

        result = ollama.chat(

            model=MODEL,

            messages=[

                {
                    "role": "system",
                    "content": system_prompt
                },

                {
                    "role": "user",
                    "content": message
                }

            ],

            options={

                "temperature": 0,

                "num_predict": 24

            }

        )

        intent = (

            result["message"]["content"]

            .strip()

            .lower()

            .strip("'\". ")

        )

        if intent in VALID_INTENTS:

            print("[LLM INTENT]", intent)

            return intent

        print("[LLM INTENT] Invalid classification")

        return "clarification"

    except Exception as error:

        print(

            "[INTENT ERROR]",

            type(error).__name__

        )

        return "clarification"


# ===================================
# 10. MAIN INTENT CLASSIFIER
# ===================================

def classify_intent(message):

    if not isinstance(message, str):

        return "clarification"

    if not message.strip():

        return "clarification"

    # First use deterministic rules.
    # This avoids unnecessary LLM latency.

    intent = rule_based_intent(message)

    if intent:

        print("[RULE INTENT]", intent)

        return intent

    # Use the local LLM for unfamiliar requests.

    return llm_based_intent(message)


# ===================================
# 11. AUTOMATED RULE-BASED TESTS
# ===================================

def run_tests():

    test_cases = [

        ("Hello", "chitchat"),

        ("Thank you", "chitchat"),

        ("Where is my order?", "order_status"),

        ("ORD-101", "order_status"),

        ("What is your refund policy?", "refund"),

        ("What time do you open?", "business_hours"),

        ("Do you accept PayPal?", "general"),

        ("I want to speak with a human", "human_support"),

        ("Register me", "customer_registration"),

        ("Create a new account", "customer_registration"),

        ("I want to check my account", "customer_lookup"),

        ("What is my customer ID?", "customer_lookup"),

        ("Update my phone number", "customer_update"),

        ("Change my name", "customer_update"),

        ("Create a support ticket", "support_ticket"),

        ("I want to report a problem", "support_ticket"),

        ("Check my ticket status", "support_ticket"),

        ("Show my support tickets", "support_ticket"),

        ("I want to book an appointment", "business_request"),

        ("Schedule a consultation", "business_request"),

        ("I am interested in your products", "business_request"),

        ("I want a sales quote", "business_request"),

        ("I want to contact your sales team", "business_request"),

        ("I do not want to register", "clarification"),

        ("Do not create a ticket", "clarification"),

        ("No", "clarification"),

        ("123456", "clarification")

    ]

    passed = 0

    print("\nINTENT CLASSIFICATION TESTS")

    print("=" * 60)

    for message, expected in test_cases:

        actual = rule_based_intent(message)

        success = actual == expected

        if success:

            passed += 1

        print(

            f"{'PASS' if success else 'FAIL'} | "

            f"{message} | "

            f"Expected: {expected} | "

            f"Actual: {actual}"

        )

    print("=" * 60)

    print(f"Passed: {passed}/{len(test_cases)}")

    return passed == len(test_cases)


# ===================================
# 12. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    import sys

    if "--test" in sys.argv:

        sys.exit(0 if run_tests() else 1)

    run_tests()

    print("\nINTERACTIVE INTENT CLASSIFIER")

    print("Type exit to close.")

    while True:

        message = input("\nCustomer: ").strip()

        if message.lower() == "exit":

            break

        if not message:

            continue

        intent = classify_intent(message)

        print("Detected intent:", intent)