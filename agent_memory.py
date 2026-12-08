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


# Appointment and sales lead management.

from business_workflow import (
    BusinessWorkflowState,
    initialize_business_state,
    start_business_workflow,
    process_business_workflow,
    initialize_business_tables
)


# Contextual conversation management.

from context_manager import (
    manage_context,
    finalize_context_response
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

    # -----------------------------------
    # GENERAL CONVERSATION STATE
    # -----------------------------------

    message: str

    intent: str

    previous_intent: str

    response: str


    # -----------------------------------
    # ORDER TRACKING STATE
    # -----------------------------------

    order_id: str

    awaiting_order_id: bool


    # -----------------------------------
    # CUSTOMER BUSINESS WORKFLOWS
    # -----------------------------------

    customer_workflow: CustomerWorkflowState

    identity_workflow: IdentityWorkflowState

    update_workflow: CustomerUpdateState

    ticket_workflow: TicketWorkflowState

    business_workflow: BusinessWorkflowState


    # -----------------------------------
    # CONTEXT MANAGEMENT STATE
    # -----------------------------------

    paused_workflows: list[dict]

    awaiting_resume: bool

    context_reply: bool

    context_notice: str

    switch_intent: str

    context_before_step: str

    context_before_intent: str

    repeated_attempts: int


    # -----------------------------------
    # CALL MANAGEMENT STATE
    # -----------------------------------

    end_call: bool

    awaiting_more_help: bool


# ===================================
# 4. DEFINE WORKFLOW MAPPING
# ===================================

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
# 5. INITIALIZE DATABASE TABLES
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

    # Avoid repeating the same question.

    if "anything else" in response.lower():

        return response

    return f"{response} {MORE_HELP_MESSAGE}"


# ===================================
# 7. FIND ACTIVE BUSINESS WORKFLOW
# ===================================

def get_active_workflow(state):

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

    message = state.get(
        "message",
        ""
    )

    previous_response = state.get(
        "response",
        ""
    ).lower()

    active_workflow = get_active_workflow(
        state
    )

    help_phrases = [

        "anything else",

        "additional help",

        "further assistance"

    ]

    # -----------------------------------
    # IDENTIFY CONTEXTUAL GOODBYE
    # -----------------------------------

    # A simple "no" should only terminate a call
    # when the agent previously asked whether
    # the customer needs further assistance.

    awaiting_more_help = (

        active_workflow is None

        and not state.get(
            "awaiting_resume",
            False
        )

        and not state.get(
            "awaiting_order_id",
            False
        )

        and any(

            phrase in previous_response

            for phrase in help_phrases

        )

    )

    # Detect explicit or contextual termination.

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

    # Remove customer identity verification.

    clear_verification(session_id)

    # Reset active and paused workflows.

    return {

        "intent": "end_call",

        "previous_intent": state.get(
            "intent",
            ""
        ),

        "response": get_goodbye_response(),

        "end_call": True,

        "awaiting_more_help": False,

        "awaiting_order_id": False,

        "order_id": "",


        # Reset business workflows.

        "customer_workflow":
            initialize_customer_state(),

        "identity_workflow":
            initialize_identity_state(),

        "update_workflow":
            initialize_update_state(),

        "ticket_workflow":
            initialize_ticket_state(),

        "business_workflow":
            initialize_business_state(),


        # Reset contextual conversation memory.

        "paused_workflows": [],

        "awaiting_resume": False,

        "context_reply": False,

        "context_notice": "",

        "switch_intent": "",

        "context_before_step": "",

        "context_before_intent": "",

        "repeated_attempts": 0

    }


# ===================================
# 11. MANAGE ACTIVE CONVERSATION CONTEXT
# ===================================

def check_workflow_node(
    state,
    config: RunnableConfig
):

    session_id = config["configurable"]["thread_id"]

    # Determine whether the customer wants to:
    #
    # 1. Continue the current workflow.
    # 2. Switch to a different request.
    # 3. Resume a paused workflow.
    # 4. Discard paused requests.

    updates = manage_context(

        state,

        session_id,

        WORKFLOW_MAPPING

    )

    updated_state = {

        **state,

        **updates

    }

    # -----------------------------------
    # HANDLE CONTEXT-ONLY RESPONSE
    # -----------------------------------

    # For example, the customer says "yes"
    # after being asked to resume registration.

    if updates.get("context_reply", False):

        print("[CONTEXT] Context-only response.")

        return updates

    # -----------------------------------
    # HANDLE NEW CUSTOMER INTENT
    # -----------------------------------

    if updates.get("switch_intent"):

        updates["previous_intent"] = state.get(

            "intent",

            ""

        )

        updates["intent"] = updates["switch_intent"]

        print(

            "[CONTEXT] Switching to:",

            updates["switch_intent"]

        )

        return updates

    # -----------------------------------
    # CONTINUE EXISTING BUSINESS WORKFLOW
    # -----------------------------------

    active_workflow = get_active_workflow(

        updated_state

    )

    if active_workflow:

        print(

            "[WORKFLOW] Continuing:",

            active_workflow

        )

        updates["previous_intent"] = state.get(

            "intent",

            ""

        )

        updates["intent"] = active_workflow

    return updates


# ===================================
# 12. ROUTE CONVERSATION CONTEXT
# ===================================

def route_active_workflow(state):

    # -----------------------------------
    # CONTEXT-ONLY RESPONSE
    # -----------------------------------

    if state.get("context_reply", False):

        return "finalize_context"

    # -----------------------------------
    # CONTEXTUAL INTENT SWITCHING
    # -----------------------------------

    switch_intent = state.get(

        "switch_intent",

        ""

    )

    if switch_intent:

        # Order tracking requires classification
        # to extract any supplied order identifier.

        if switch_intent == "order_status":

            return "classify"

        return ROUTES.get(

            switch_intent,

            "clarification"

        )

    # -----------------------------------
    # CONTINUE ACTIVE WORKFLOW
    # -----------------------------------

    active_workflow = get_active_workflow(state)

    if active_workflow:

        return active_workflow

    # -----------------------------------
    # CLASSIFY NEW CUSTOMER REQUEST
    # -----------------------------------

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

        "message",

        ""

    ).strip()

    previous_intent = state.get(

        "intent",

        ""

    )

    awaiting_order_id = state.get(

        "awaiting_order_id",

        False

    )

    switch_intent = state.get(

        "switch_intent",

        ""

    )

    # -----------------------------------
    # HANDLE ORDER INQUIRY CANCELLATION
    # -----------------------------------

    command = message.lower().strip(" .!?")

    if awaiting_order_id and command in {

        "cancel",

        "stop",

        "never mind"

    }:

        return {

            "previous_intent": previous_intent,

            "intent": "clarification",

            "order_id": "",

            "awaiting_order_id": False

        }

    # -----------------------------------
    # NORMALIZE SPOKEN ORDER IDENTIFIERS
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
    # USE CONTEXTUAL INTENT WHEN AVAILABLE
    # -----------------------------------

    # Avoid unnecessary LLM classification
    # when the context manager has already
    # recognized the customer's new request.

    detected_intent = (

        switch_intent

        or classify_intent(message)

    )

    print("[INTENT]", detected_intent)

    # -----------------------------------
    # HANDLE ORDER STATUS REQUEST
    # -----------------------------------

    if detected_intent == "order_status":

        return {

            "previous_intent": previous_intent,

            "intent": "order_status",

            "order_id": order_id,

            "awaiting_order_id": not bool(order_id)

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
    # HANDLE OTHER INTENTS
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

        "order_id",

        ""

    )

    # -----------------------------------
    # REQUEST MISSING ORDER ID
    # -----------------------------------

    if not order_id:

        return {

            "response": (

                "Certainly! I can help you track "

                "your order. "

                "May I have your order ID?"

            ),

            "awaiting_order_id": True

        }

    # -----------------------------------
    # RETRIEVE ORDER STATUS
    # -----------------------------------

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

    # -----------------------------------
    # HANDLE INVALID ORDER ID
    # -----------------------------------

    if (

        not status

        or str(status).lower() == "order not found"

    ):

        return {

            "response": (

                "I could not find that order. "

                "Please check your order ID "

                "and provide it again."

            ),

            "awaiting_order_id": True,

            "order_id": ""

        }

    # -----------------------------------
    # RETURN ORDER INFORMATION
    # -----------------------------------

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

    # Start new registration.

    if customer_state.get(

        "active_workflow"

    ) != "customer_registration":

        customer_state = start_registration()

    # Continue registration.

    else:

        customer_state = process_customer_workflow(

            customer_state,

            state["message"]

        )

    response = customer_state["response"]

    if customer_state.get(

        "registration_success",

        False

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

    # Start identity verification.

    if identity_state.get(

        "active_workflow"

    ) != "customer_lookup":

        identity_state = start_identity_verification(

            session_id

        )

    # Continue verification.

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

    # Start a new update request.

    if update_state.get(

        "active_workflow"

    ) != "customer_update":

        update_state = start_customer_update(

            state["message"],

            session_id

        )

    # Continue the existing update.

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

    # Start a new support request.

    if ticket_state.get(

        "active_workflow"

    ) != "support_ticket":

        ticket_state = start_ticket_workflow(

            state["message"],

            session_id

        )

    # Continue the existing support request.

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

    session_id = config["configurable"]["thread_id"]

    business_state = state.get(

        "business_workflow",

        initialize_business_state()

    )

    # Start appointment or sales workflow.

    if business_state.get(

        "active_workflow"

    ) != "business_request":

        business_state = start_business_workflow(

            state["message"],

            session_id

        )

    # Continue the existing business workflow.

    else:

        business_state = process_business_workflow(

            business_state,

            state["message"],

            session_id

        )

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

You can help customers with:

- Order tracking.
- Customer registration.
- Identity verification.
- Customer account lookup.
- Profile updates.
- Support tickets.
- Appointment requests.
- Sales inquiries.
- Company information.

Do not invent company policies.

Do not invent customer information.

Do not invent order IDs or support ticket IDs.

Do not claim to have verified customer identity.

Do not claim to have modified database records.

Do not claim to have created appointments,
support tickets or sales leads.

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

    # Preserve an unfinished order inquiry.

    if state.get(

        "awaiting_order_id",

        False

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

    print("[CLARIFICATION] Requesting clarification.")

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
# 27. FINALIZE CONTEXTUAL RESPONSE
# ===================================

def finalize_context_node(state):

    # Add contextual switching notices.
    #
    # Detect repeated workflow steps.
    #
    # Offer to resume paused workflows
    # after the current request is completed.

    updates = finalize_context_response(

        state,

        WORKFLOW_MAPPING

    )

    paused_workflows = state.get(

        "paused_workflows",

        []

    )

    if paused_workflows:

        print(

            "[CONTEXT] Paused workflows:",

            len(paused_workflows)

        )

    if updates.get("awaiting_resume", False):

        print("[CONTEXT] Offering workflow resumption.")

    if updates.get("repeated_attempts", 0) >= 2:

        print("[CONTEXT] Repeated input recovery.")

    return updates


# ===================================
# 28. DEFINE INTENT ROUTING
# ===================================

ROUTES = {

    "order_status":
        "order",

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

    "refund":
        "refund",

    "business_hours":
        "hours",

    "general":
        "general",

    "human_support":
        "human_support",

    "chitchat":
        "chitchat",

    "clarification":
        "clarification"

}


# ===================================
# 29. ROUTE CLASSIFIED INTENT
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
# 30. DEFINE SPECIALIZED AGENT NODES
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
# 31. CREATE LANGGRAPH WORKFLOW
# ===================================

workflow = StateGraph(AgentState)


# ===================================
# 32. DEFINE CONTROL NODES
# ===================================

CONTROL_NODES = {

    "check_call":
        check_call_node,

    "check_workflow":
        check_workflow_node,

    "classify":
        classify_node,

    "finalize_context":
        finalize_context_node,

    "end_call":
        end_call_node

}


# ===================================
# 33. REGISTER CONTROL NODES
# ===================================

for node_name, node_function in CONTROL_NODES.items():

    workflow.add_node(

        node_name,

        node_function

    )


# ===================================
# 34. REGISTER SPECIALIZED AGENTS
# ===================================

for node_name, node_function in AGENT_NODES.items():

    workflow.add_node(

        node_name,

        node_function

    )


# ===================================
# 35. DEFINE GRAPH ENTRY POINT
# ===================================

# Every customer message begins with
# call termination detection.

workflow.add_edge(

    START,

    "check_call"

)


# ===================================
# 36. ROUTE CALL TERMINATION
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
# 37. DEFINE CONTEXTUAL ROUTING
# ===================================

# Generate routes from all specialized
# agents to support contextual switching.

CONTEXT_ROUTES = {

    node_name: node_name

    for node_name in AGENT_NODES

}

CONTEXT_ROUTES["classify"] = "classify"

CONTEXT_ROUTES["finalize_context"] = (
    "finalize_context"
)


# ===================================
# 38. ROUTE ACTIVE WORKFLOWS
# ===================================

workflow.add_conditional_edges(

    "check_workflow",

    route_active_workflow,

    CONTEXT_ROUTES

)


# ===================================
# 39. ROUTE CLASSIFIED INTENTS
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
# 40. FINALIZE ALL AGENT RESPONSES
# ===================================

# Previously, each specialized agent
# connected directly to END.
#
# Now, every response passes through
# the contextual response manager.

for node_name in AGENT_NODES:

    workflow.add_edge(

        node_name,

        "finalize_context"

    )


# ===================================
# 41. DEFINE GRAPH TERMINATION
# ===================================

workflow.add_edge(

    "finalize_context",

    END

)

workflow.add_edge(

    "end_call",

    END

)


# ===================================
# 42. INITIALIZE CONVERSATION MEMORY
# ===================================

# Each thread ID maintains its own
# conversation and paused workflows.

memory = InMemorySaver()


# ===================================
# 43. COMPILE LANGGRAPH AGENT
# ===================================

agent = workflow.compile(

    checkpointer=memory

)

print(

    "[AGENT] LangGraph agent initialized successfully."

)

print(

    "[AGENT] Contextual switching enabled."

)


# ===================================
# 44. DISPLAY CONVERSATION STATUS
# ===================================

def display_agent_status(result):

    print("\n" + "-" * 50)

    print(

        "[INTENT]",

        result.get("intent", "")

    )

    print(

        "[PREVIOUS INTENT]",

        result.get("previous_intent", "")

    )

    print(

        "[ACTIVE WORKFLOW]",

        get_active_workflow(result) or "None"

    )

    print(

        "[AWAITING ORDER ID]",

        result.get("awaiting_order_id", False)

    )


    # -----------------------------------
    # ACTIVE WORKFLOW DETAILS
    # -----------------------------------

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
    # CONTEXTUAL WORKFLOW DETAILS
    # -----------------------------------

    paused_workflows = result.get(

        "paused_workflows",

        []

    )

    print(

        "[PAUSED WORKFLOWS]",

        len(paused_workflows)

    )

    for index, paused in enumerate(

        paused_workflows,

        start=1

    ):

        print(

            f"[PAUSED {index}]",

            paused.get("intent", "")

        )

    print(

        "[AWAITING RESUME]",

        result.get("awaiting_resume", False)

    )

    print(

        "[REPEATED ATTEMPTS]",

        result.get("repeated_attempts", 0)

    )


    # -----------------------------------
    # REGISTRATION RESULT
    # -----------------------------------

    if result.get("intent") == "customer_registration":

        registration = result.get(

            "customer_workflow",

            {}

        )

        print(

            "[REGISTRATION SUCCESS]",

            registration.get(

                "registration_success",

                False

            )

        )


    # -----------------------------------
    # PROFILE UPDATE RESULT
    # -----------------------------------

    if result.get("intent") == "customer_update":

        update = result.get(

            "update_workflow",

            {}

        )

        print(

            "[UPDATE SUCCESS]",

            update.get("update_success", False)

        )


    # -----------------------------------
    # SUPPORT TICKET RESULT
    # -----------------------------------

    if result.get("intent") == "support_ticket":

        ticket = result.get(

            "ticket_workflow",

            {}

        )

        print(

            "[TICKET SUCCESS]",

            ticket.get("ticket_success", False)

        )

        print(

            "[TICKET ID]",

            ticket.get("ticket_id")

        )


    # -----------------------------------
    # APPOINTMENT AND LEAD RESULT
    # -----------------------------------

    if result.get("intent") == "business_request":

        business = result.get(

            "business_workflow",

            {}

        )

        print(

            "[BUSINESS OPERATION]",

            business.get("operation", "")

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

    print("-" * 50)


# ===================================
# 45. INDEPENDENT AGENT TESTING
# ===================================

if __name__ == "__main__":

    # Initialize required databases.

    initialize_agent_database()

    # Create an independent test session.

    session_id = str(uuid4())

    config = {

        "configurable": {

            "thread_id": session_id

        }

    }

    print("\n" + "=" * 60)

    print("CONTEXT-AWARE AI BUSINESS CALLING AGENT")

    print("=" * 60)

    operations = [

        "Order status inquiry",

        "Customer registration",

        "Identity verification",

        "Customer account lookup",

        "Customer profile updates",

        "Support ticket creation",

        "Support ticket retrieval",

        "Appointment requests",

        "Sales lead generation",

        "Refund information",

        "Business hours",

        "General company information",

        "Human support request",

        "Contextual workflow switching",

        "Pause and resume workflows",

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

            # Exit independent testing.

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

                # Display agent response.

                print(

                    "\nAgent:",

                    result["response"]

                )

                # Display internal workflow status.

                display_agent_status(result)

                # End automatically when requested.

                if result.get(

                    "end_call",

                    False

                ):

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

        # Clear verified identity and pending OTPs.

        clear_verification(session_id)

        # Remove conversation checkpoints when
        # supported by the installed LangGraph version.

        delete_thread = getattr(

            memory,

            "delete_thread",

            None

        )

        if callable(delete_thread):

            delete_thread(session_id)

        print("\n[AGENT] Session closed.")