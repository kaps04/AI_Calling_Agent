# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re
import ollama

from typing import TypedDict
from uuid import uuid4

from langgraph.graph import (
    StateGraph,
    START,
    END
)

from langgraph.checkpoint.memory import InMemorySaver

from langchain_core.runnables import RunnableConfig


# Intent classification.

from intent import classify_intent


# Business tools.

from tools import get_order_status


# Knowledge retrieval.

from rag import answer_question


# Speech normalization.

from speech_utils import normalize_customer_message


# Customer registration.

from customer_workflow import (
    CustomerWorkflowState,
    initialize_customer_state,
    start_registration,
    process_customer_workflow
)


# Customer identity verification.

from identity_workflow import (
    IdentityWorkflowState,
    initialize_identity_state,
    start_identity_verification,
    process_identity_workflow
)

from identity_service import clear_verification


# Customer profile updates.

from customer_update_workflow import (
    CustomerUpdateState,
    initialize_update_state,
    start_customer_update,
    process_customer_update
)


# Support ticket management.

from ticket_workflow import (
    TicketWorkflowState,
    initialize_ticket_state,
    start_ticket_workflow,
    process_ticket_workflow
)


# Appointment scheduling and lead generation.

from business_workflow import (
    BusinessWorkflowState,
    initialize_business_state,
    start_business_workflow,
    process_business_workflow,
    initialize_business_tables
)


# Call management.

from call_utils import (
    should_end_call,
    get_goodbye_response
)


# Database initialization.

from customer_database import (
    initialize_customer_database
)

from ticket_database import (
    initialize_ticket_database
)


# ===================================
# 2. DEFINE CONFIGURATION
# ===================================

MODEL = "qwen2.5:1.5b"

MORE_HELP_MESSAGE = (
    "Is there anything else I can help you with?"
)


# ===================================
# 3. DEFINE AGENT STATE
# ===================================

class AgentState(TypedDict, total=False):

    # General conversation information.

    message: str
    intent: str
    previous_intent: str
    response: str

    # Order status workflow.

    order_id: str
    awaiting_order_id: bool

    # Customer registration workflow.

    customer_workflow: CustomerWorkflowState

    # Identity verification workflow.

    identity_workflow: IdentityWorkflowState

    # Customer profile update workflow.

    update_workflow: CustomerUpdateState

    # Support ticket workflow.

    ticket_workflow: TicketWorkflowState

    # Appointment and sales lead workflow.

    business_workflow: BusinessWorkflowState

    # Call management information.

    end_call: bool
    awaiting_more_help: bool


# ===================================
# 4. DEFINE BUSINESS WORKFLOW MAPPING
# ===================================

# Centralized workflow configuration.
# Future workflows can be added here.

WORKFLOW_MAPPING = {

    "customer_workflow":
        "customer_registration",

    "identity_workflow":
        "customer_lookup",

    "update_workflow":
        "customer_update",

    "ticket_workflow":
        "support_ticket",

    "business_workflow":
        "business_request"

}


# ===================================
# 5. INITIALIZE REQUIRED DATABASE TABLES
# ===================================

def initialize_agent_database():

    initialize_customer_database()

    initialize_ticket_database()

    initialize_business_tables()

    print("[DATABASE] All agent tables ready.")


# ===================================
# 6. RESPONSE HELPER
# ===================================

def add_more_help(response):

    if "anything else" in response.lower():

        return response

    return f"{response} {MORE_HELP_MESSAGE}"


# ===================================
# 7. GET ACTIVE BUSINESS WORKFLOW
# ===================================

def get_active_workflow(state):

    # Check every registered business workflow.

    for state_key, workflow_name in WORKFLOW_MAPPING.items():

        workflow_state = state.get(
            state_key,
            {}
        )

        if workflow_state.get(
            "active_workflow"
        ) == workflow_name:

            return workflow_name

    return None


# ===================================
# 8. CHECK CALL TERMINATION
# ===================================

def check_call_node(state):

    message = state.get("message", "")

    previous_response = state.get(
        "response", ""
    ).lower()

    active_workflow = get_active_workflow(
        state
    )

    help_phrases = [

        "anything else",

        "additional help",

        "further assistance"

    ]

    # Contextual goodbye commands should
    # not interrupt unfinished workflows.

    awaiting_more_help = (

        active_workflow is None

        and not state.get(
            "awaiting_order_id",
            False
        )

        and any(

            phrase in previous_response

            for phrase in help_phrases

        )

    )

    end_call = should_end_call(

        message,

        awaiting_more_help=awaiting_more_help

    )

    return {

        "end_call": end_call,

        "awaiting_more_help": awaiting_more_help

    }


# ===================================
# 9. ROUTE CALL STATUS
# ===================================

def route_call_status(state):

    if state.get("end_call", False):

        return "end_call"

    return "check_workflow"


# ===================================
# 10. TERMINATE CUSTOMER CALL
# ===================================

def end_call_node(
    state,
    config: RunnableConfig
):

    print("[CALL] Customer requested termination.")

    session_id = config["configurable"]["thread_id"]

    # Remove verified identity and pending OTPs.

    clear_verification(session_id)

    # Reset all unfinished workflows.

    return {

        "intent": "end_call",

        "previous_intent": state.get(
            "intent", ""
        ),

        "response": get_goodbye_response(),

        "end_call": True,

        "awaiting_more_help": False,

        "awaiting_order_id": False,

        "order_id": "",

        "customer_workflow":
            initialize_customer_state(),

        "identity_workflow":
            initialize_identity_state(),

        "update_workflow":
            initialize_update_state(),

        "ticket_workflow":
            initialize_ticket_state(),

        "business_workflow":
            initialize_business_state()

    }


# ===================================
# 11. CHECK ACTIVE WORKFLOW
# ===================================

def check_workflow_node(state):

    active_workflow = get_active_workflow(
        state
    )

    if active_workflow:

        print(

            "[WORKFLOW] Continuing:",

            active_workflow

        )

        return {

            "previous_intent": state.get(
                "intent", ""
            ),

            "intent": active_workflow

        }

    return {}


# ===================================
# 12. ROUTE ACTIVE WORKFLOW
# ===================================

def route_active_workflow(state):

    active_workflow = get_active_workflow(
        state
    )

    if active_workflow:

        return active_workflow

    # Classify only when no workflow is active.

    return "classify"


# ===================================
# 13. EXTRACT ORDER ID
# ===================================

def extract_order_id(message):

    match = re.search(

        r"\bORD[\s-]*(\d+)\b",

        message,

        flags=re.IGNORECASE

    )

    if match:

        return f"ORD-{match.group(1)}"

    return ""


# ===================================
# 14. CLASSIFY CUSTOMER MESSAGE
# ===================================

def classify_node(state):

    message = state.get(
        "message", ""
    ).strip()

    previous_intent = state.get(
        "intent", ""
    )

    awaiting_order_id = state.get(
        "awaiting_order_id", False
    )

    # -----------------------------------
    # NORMALIZE SPOKEN ORDER NUMBERS
    # -----------------------------------

    normalized_message = normalize_customer_message(

        message,

        awaiting_order_id=awaiting_order_id

    )

    order_id = extract_order_id(
        normalized_message
    )

    # -----------------------------------
    # HANDLE PROVIDED ORDER ID
    # -----------------------------------

    if order_id and (

        awaiting_order_id

        or re.fullmatch(

            r"ORD-\d+",

            normalized_message.strip(),

            flags=re.IGNORECASE

        )

    ):

        print("[INTENT] order_status")

        return {

            "previous_intent": previous_intent,

            "intent": "order_status",

            "order_id": order_id,

            "awaiting_order_id": False

        }

    # -----------------------------------
    # CLASSIFY NEW CUSTOMER REQUEST
    # -----------------------------------

    detected_intent = classify_intent(message)

    print("[INTENT]", detected_intent)

    # -----------------------------------
    # HANDLE ORDER INQUIRY
    # -----------------------------------

    if detected_intent == "order_status":

        return {

            "previous_intent": previous_intent,

            "intent": "order_status",

            "order_id": order_id,

            "awaiting_order_id": not bool(order_id)

        }

    # -----------------------------------
    # CANCEL PENDING ORDER INQUIRY
    # -----------------------------------

    if awaiting_order_id and message.lower().strip(
        " .!?"
    ) in {"cancel", "stop", "never mind"}:

        return {

            "previous_intent": previous_intent,

            "intent": "clarification",

            "order_id": "",

            "awaiting_order_id": False

        }

    # -----------------------------------
    # HANDLE AMBIGUOUS ORDER RESPONSE
    # -----------------------------------

    if (

        awaiting_order_id

        and detected_intent == "clarification"

    ):

        return {

            "previous_intent": previous_intent,

            "intent": "order_status",

            "order_id": "",

            "awaiting_order_id": True

        }

    # -----------------------------------
    # PRESERVE ORDER CONTEXT DURING CHAT
    # -----------------------------------

    if detected_intent == "chitchat":

        return {

            "previous_intent": previous_intent,

            "intent": detected_intent,

            "awaiting_order_id": awaiting_order_id

        }

    # -----------------------------------
    # HANDLE ALL OTHER INTENTS
    # -----------------------------------

    return {

        "previous_intent": previous_intent,

        "intent": detected_intent,

        "order_id": "",

        "awaiting_order_id": False

    }


# ===================================
# 15. ORDER STATUS AGENT
# ===================================

def order_node(state):

    print("[ORDER] Processing order inquiry.")

    order_id = state.get(
        "order_id", ""
    )

    # Ask for missing order ID.

    if not order_id:

        return {

            "response": (

                "Certainly! I can help you track "
                "your order. "

                "May I have your order ID?"

            ),

            "awaiting_order_id": True

        }

    # Retrieve order status from SQLite.

    try:

        status = get_order_status(
            order_id
        )

    except Exception:

        return {

            "response": (

                "I am currently unable to retrieve "
                "your order information. "

                "Please try again later."

            ),

            "awaiting_order_id": False,

            "order_id": ""

        }

    # Handle unknown order.

    if not status or str(status).lower() == "order not found":

        return {

            "response": (

                "I could not find that order. "

                "Please check your order ID "
                "and provide it again."

            ),

            "awaiting_order_id": True,

            "order_id": ""

        }

    response = (

        f"Your order {order_id} "

        f"is currently {status}."

    )

    return {

        "response": add_more_help(response),

        "awaiting_order_id": False

    }


# ===================================
# 16. CUSTOMER REGISTRATION AGENT
# ===================================

def customer_registration_node(state):

    print("[CUSTOMER] Processing registration.")

    customer_state = state.get(

        "customer_workflow",

        initialize_customer_state()

    )

    if customer_state.get(
        "active_workflow"
    ) != "customer_registration":

        customer_state = start_registration()

    else:

        customer_state = process_customer_workflow(

            customer_state,

            state["message"]

        )

    response = customer_state["response"]

    if customer_state.get(
        "registration_success", False
    ):

        response = add_more_help(response)

    return {

        "intent": "customer_registration",

        "customer_workflow": customer_state,

        "response": response,

        "awaiting_order_id": False,

        "order_id": ""

    }


# ===================================
# 17. CUSTOMER IDENTITY AGENT
# ===================================

def customer_lookup_node(
    state,
    config: RunnableConfig
):

    print("[IDENTITY] Processing customer lookup.")

    session_id = config["configurable"]["thread_id"]

    identity_state = state.get(

        "identity_workflow",

        initialize_identity_state()

    )

    if identity_state.get(
        "active_workflow"
    ) != "customer_lookup":

        identity_state = start_identity_verification(

            session_id

        )

    else:

        identity_state = process_identity_workflow(

            identity_state,

            state["message"],

            session_id

        )

    return {

        "intent": "customer_lookup",

        "identity_workflow": identity_state,

        "response": identity_state["response"],

        "awaiting_order_id": False,

        "order_id": ""

    }


# ===================================
# 18. CUSTOMER PROFILE UPDATE AGENT
# ===================================

def customer_update_node(
    state,
    config: RunnableConfig
):

    print("[CUSTOMER] Processing profile update.")

    session_id = config["configurable"]["thread_id"]

    update_state = state.get(

        "update_workflow",

        initialize_update_state()

    )

    if update_state.get(
        "active_workflow"
    ) != "customer_update":

        update_state = start_customer_update(

            state["message"],

            session_id

        )

    else:

        update_state = process_customer_update(

            update_state,

            state["message"],

            session_id

        )

    return {

        "intent": "customer_update",

        "update_workflow": update_state,

        "response": update_state["response"],

        "awaiting_order_id": False,

        "order_id": ""

    }


# ===================================
# 19. SUPPORT TICKET AGENT
# ===================================

def support_ticket_node(
    state,
    config: RunnableConfig
):

    print("[TICKET] Processing support request.")

    session_id = config["configurable"]["thread_id"]

    ticket_state = state.get(

        "ticket_workflow",

        initialize_ticket_state()

    )

    if ticket_state.get(
        "active_workflow"
    ) != "support_ticket":

        ticket_state = start_ticket_workflow(

            state["message"],

            session_id

        )

    else:

        ticket_state = process_ticket_workflow(

            ticket_state,

            state["message"],

            session_id

        )

    return {

        "intent": "support_ticket",

        "ticket_workflow": ticket_state,

        "response": ticket_state["response"],

        "awaiting_order_id": False,

        "order_id": ""

    }


# ===================================
# 20. APPOINTMENT AND SALES AGENT
# ===================================

def business_request_node(
    state,
    config: RunnableConfig
):

    print("[BUSINESS] Processing business request.")

    # Use the current session for identity
    # verification and workflow memory.

    session_id = config["configurable"]["thread_id"]

    business_state = state.get(

        "business_workflow",

        initialize_business_state()

    )

    # -----------------------------------
    # START NEW BUSINESS REQUEST
    # -----------------------------------

    if business_state.get(
        "active_workflow"
    ) != "business_request":

        business_state = start_business_workflow(

            state["message"],

            session_id

        )

    # -----------------------------------
    # CONTINUE EXISTING BUSINESS REQUEST
    # -----------------------------------

    else:

        business_state = process_business_workflow(

            business_state,

            state["message"],

            session_id

        )

    # -----------------------------------
    # RETURN UPDATED WORKFLOW STATE
    # -----------------------------------

    return {

        "intent": "business_request",

        "business_workflow": business_state,

        "response": business_state["response"],

        "awaiting_order_id": False,

        "order_id": ""

    }


# ===================================
# 21. REFUND INFORMATION AGENT
# ===================================

def refund_node(state):

    print("[RAG] Processing refund inquiry.")

    try:

        response = answer_question(
            state["message"]
        )

    except Exception:

        response = (

            "I am currently unable to retrieve "
            "the refund policy. "

            "Please try again later."

        )

    return {

        "response": add_more_help(response),

        "awaiting_order_id": False

    }


# ===================================
# 22. BUSINESS HOURS AGENT
# ===================================

def hours_node(state):

    print("[RAG] Processing business hours inquiry.")

    try:

        response = answer_question(
            state["message"]
        )

    except Exception:

        response = (

            "I am currently unable to retrieve "
            "our business hours. "

            "Please try again later."

        )

    return {

        "response": add_more_help(response),

        "awaiting_order_id": False

    }


# ===================================
# 23. GENERAL KNOWLEDGE AGENT
# ===================================

def general_node(state):

    print("[RAG] Processing general inquiry.")

    try:

        response = answer_question(
            state["message"]
        )

    except Exception:

        response = (

            "I am currently unable to retrieve "
            "that information. "

            "Please try again later."

        )

    return {

        "response": response,

        "awaiting_order_id": False

    }


# ===================================
# 24. HUMAN SUPPORT AGENT
# ===================================

def human_support_node(state):

    print("[SUPPORT] Human representative requested.")

    # Actual telephone transfer will be
    # implemented during SIP integration.

    return {

        "response": (

            "I understand that you would like "
            "to speak with a human representative. "

            "Live agent transfer is not currently "
            "available in this system. "

            "However, I can help you create "
            "a support ticket or request an appointment."

        ),

        "awaiting_order_id": False,

        "order_id": ""

    }


# ===================================
# 25. CHITCHAT AGENT
# ===================================

def chitchat_node(state):

    print("[CHAT] Processing conversational message.")

    message = state["message"]

    system_prompt = """

You are a friendly AI customer support assistant.

Respond naturally, politely and concisely.

You can assist customers with:

- Order tracking.
- Customer registration.
- Account verification.
- Customer profile updates.
- Support tickets.
- Appointment requests.
- Sales inquiries.
- Company information.

Do not invent company policies.

Do not invent customer information.

Do not invent order or ticket IDs.

Do not claim to have verified customer identity.

Do not claim to have modified database records.

Do not claim to have created appointments,
tickets or sales leads.

Actual business operations are handled by
dedicated business workflows.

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

                "temperature": 0.3,

                "num_predict": 100

            }

        )

        response = result["message"]["content"].strip()

        if not response:

            response = "How can I help you today?"

    except Exception:

        response = (

            "Hello! I am your AI customer "
            "support assistant. "

            "How can I help you?"

        )

    # Preserve unfinished order inquiries.

    if state.get(
        "awaiting_order_id", False
    ):

        response += (

            " Could you please provide your order ID?"

        )

    return {

        "response": response

    }


# ===================================
# 26. CLARIFICATION AGENT
# ===================================

def clarification_node(state):

    print("[CLARIFICATION] Requesting more information.")

    return {

        "response": (

            "Could you please provide a little "
            "more information about what you need? "

            "I can help with order tracking, "

            "customer registration, "

            "account lookup, "

            "profile updates, "

            "support tickets, "

            "appointment requests, "

            "sales inquiries, "

            "refund policies, "

            "shipping information "

            "and business hours."

        ),

        "awaiting_order_id": False

    }


# ===================================
# 27. DEFINE INTENT ROUTING
# ===================================

ROUTES = {

    "order_status": "order",

    "customer_registration":
        "customer_registration",

    "customer_lookup":
        "customer_lookup",

    "customer_update":
        "customer_update",

    "support_ticket":
        "support_ticket",

    "business_request":
        "business_request",

    "refund": "refund",

    "business_hours": "hours",

    "general": "general",

    "human_support": "human_support",

    "chitchat": "chitchat",

    "clarification": "clarification"

}


# ===================================
# 28. ROUTE CLASSIFIED INTENT
# ===================================

def route_intent(state):

    intent = state.get(

        "intent",

        "clarification"

    )

    return ROUTES.get(

        intent,

        "clarification"

    )


# ===================================
# 29. DEFINE SPECIALIZED AGENT NODES
# ===================================

AGENT_NODES = {

    "order":
        order_node,

    "customer_registration":
        customer_registration_node,

    "customer_lookup":
        customer_lookup_node,

    "customer_update":
        customer_update_node,

    "support_ticket":
        support_ticket_node,

    "business_request":
        business_request_node,

    "refund":
        refund_node,

    "hours":
        hours_node,

    "general":
        general_node,

    "human_support":
        human_support_node,

    "chitchat":
        chitchat_node,

    "clarification":
        clarification_node

}


# ===================================
# 30. CREATE LANGGRAPH WORKFLOW
# ===================================

workflow = StateGraph(AgentState)


# ===================================
# 31. REGISTER CONTROL NODES
# ===================================

CONTROL_NODES = {

    "check_call":
        check_call_node,

    "check_workflow":
        check_workflow_node,

    "classify":
        classify_node,

    "end_call":
        end_call_node

}

for node_name, node_function in CONTROL_NODES.items():

    workflow.add_node(

        node_name,

        node_function

    )


# ===================================
# 32. REGISTER SPECIALIZED AGENT NODES
# ===================================

for node_name, node_function in AGENT_NODES.items():

    workflow.add_node(

        node_name,

        node_function

    )


# ===================================
# 33. DEFINE GRAPH ENTRY POINT
# ===================================

workflow.add_edge(

    START,

    "check_call"

)


# ===================================
# 34. ROUTE CALL TERMINATION
# ===================================

workflow.add_conditional_edges(

    "check_call",

    route_call_status,

    {

        "end_call":
            "end_call",

        "check_workflow":
            "check_workflow"

    }

)


# ===================================
# 35. ROUTE ACTIVE BUSINESS WORKFLOWS
# ===================================

# Generate routes automatically from the
# centralized business workflow mapping.

ACTIVE_WORKFLOW_ROUTES = {

    workflow_name: workflow_name

    for workflow_name in WORKFLOW_MAPPING.values()

}

ACTIVE_WORKFLOW_ROUTES["classify"] = "classify"

workflow.add_conditional_edges(

    "check_workflow",

    route_active_workflow,

    ACTIVE_WORKFLOW_ROUTES

)


# ===================================
# 36. ROUTE CLASSIFIED INTENTS
# ===================================

workflow.add_conditional_edges(

    "classify",

    route_intent,

    {

        node_name: node_name

        for node_name in AGENT_NODES

    }

)


# ===================================
# 37. CONNECT ALL AGENTS TO END
# ===================================

for node_name in AGENT_NODES:

    workflow.add_edge(

        node_name,

        END

    )

workflow.add_edge(

    "end_call",

    END

)


# ===================================
# 38. INITIALIZE CONVERSATION MEMORY
# ===================================

# Each thread ID maintains its own
# independent conversation state.

memory = InMemorySaver()


# ===================================
# 39. COMPILE LANGGRAPH AGENT
# ===================================

agent = workflow.compile(

    checkpointer=memory

)

print("[AGENT] LangGraph agent initialized successfully.")


# ===================================
# 40. DISPLAY AGENT STATUS
# ===================================

def display_agent_status(result):

    print(

        "\n[INTENT]",

        result.get("intent", "")

    )

    print(

        "[ACTIVE WORKFLOW]",

        get_active_workflow(result) or "None"

    )

    print(

        "[AWAITING ORDER ID]",

        result.get("awaiting_order_id", False)

    )

    # Display active business workflow information.

    for state_key, workflow_name in WORKFLOW_MAPPING.items():

        workflow_state = result.get(

            state_key,

            {}

        )

        current_step = workflow_state.get(

            "current_step",

            ""

        )

        if current_step:

            print(

                f"[{workflow_name.upper()} STEP]",

                current_step

            )

    # -----------------------------------
    # SUPPORT TICKET RESULT
    # -----------------------------------

    ticket = result.get(

        "ticket_workflow",

        {}

    )

    if result.get("intent") == "support_ticket":

        print(

            "[TICKET SUCCESS]",

            ticket.get("ticket_success", False)

        )

        print(

            "[TICKET ID]",

            ticket.get("ticket_id")

        )

    # -----------------------------------
    # CUSTOMER UPDATE RESULT
    # -----------------------------------

    update = result.get(

        "update_workflow",

        {}

    )

    if result.get("intent") == "customer_update":

        print(

            "[UPDATE SUCCESS]",

            update.get("update_success", False)

        )

    # -----------------------------------
    # APPOINTMENT AND SALES RESULT
    # -----------------------------------

    business = result.get(

        "business_workflow",

        {}

    )

    if result.get("intent") == "business_request":

        print(

            "[BUSINESS OPERATION]",

            business.get("operation", "")

        )

        print(

            "[BUSINESS STEP]",

            business.get("current_step", "")

        )

        print(

            "[BUSINESS SUCCESS]",

            business.get("success", False)

        )

        print(

            "[BUSINESS RECORD ID]",

            business.get("record_id")

        )

    # -----------------------------------
    # CALL TERMINATION STATUS
    # -----------------------------------

    print(

        "[END CALL]",

        result.get("end_call", False)

    )


# ===================================
# 41. INDEPENDENT AGENT TESTING
# ===================================

if __name__ == "__main__":

    # Initialize all required SQLite tables.

    initialize_agent_database()

    # Generate a unique test conversation.

    session_id = str(uuid4())

    config = {

        "configurable": {

            "thread_id": session_id

        }

    }

    print("\n" + "=" * 60)

    print("AI BUSINESS CALLING AGENT")

    print("=" * 60)

    operations = [

        "Order status inquiry",

        "Customer registration",

        "Identity verification",

        "Customer account lookup",

        "Customer profile updates",

        "Support ticket creation",

        "Support ticket status",

        "List support tickets",

        "Appointment requests",

        "Sales lead generation",

        "Refund information",

        "Business hours",

        "General company information",

        "Human support requests",

        "Automatic call termination"

    ]

    for index, operation in enumerate(

        operations,

        start=1

    ):

        print(f"{index}. {operation}")

    print("\nType 'exit' to close.")

    print("=" * 60)

    print(

        "\nAgent: Hello! I am your AI customer "

        "support assistant. How can I help you today?"

    )

    try:

        while True:

            customer_message = input(

                "\nCustomer: "

            ).strip()

            if customer_message.lower() == "exit":

                break

            if not customer_message:

                continue

            try:

                # Execute one conversation turn.

                result = agent.invoke(

                    {

                        "message": customer_message

                    },

                    config=config

                )

                # Display AI response.

                print(

                    "\nAgent:",

                    result["response"]

                )

                # Display workflow state.

                display_agent_status(result)

                # Automatically end completed calls.

                if result.get("end_call", False):

                    print(

                        "\n[CALL] Conversation ended."

                    )

                    break

            except Exception as error:

                print(

                    "[AGENT ERROR]",

                    type(error).__name__,

                    str(error)

                )

                print(

                    "Agent: Something went wrong. "

                    "Please try again."

                )

    finally:

        # Remove identity verification when
        # the independent test session closes.

        clear_verification(session_id)

        print("\n[AGENT] Session closed.")