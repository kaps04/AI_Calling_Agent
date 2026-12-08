# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import re

from copy import deepcopy

from intent import rule_based_intent

from identity_service import clear_verification


# ===================================
# 2. DEFINE CONTEXT CONFIGURATION
# ===================================

MAX_PAUSED_WORKFLOWS = 3

WORKFLOW_LABELS = {

    "customer_registration": "customer registration",

    "customer_lookup": "account verification",

    "customer_update": "profile update",

    "support_ticket": "support request",

    "business_request": "business request",

    "order_status": "order tracking"

}


# ===================================
# 3. NORMALIZE CUSTOMER COMMAND
# ===================================

def normalize_command(message):

    message = message.lower().strip()

    message = message.replace("’", "'")

    message = re.sub(r"[,!.?]+", " ", message)

    return " ".join(message.split())


# ===================================
# 4. DETECT RESUME REQUEST
# ===================================

def is_resume_request(message):

    command = normalize_command(message)

    resume_commands = {

        "resume",

        "continue",

        "resume registration",

        "continue registration",

        "resume previous request",

        "continue previous request",

        "go back",

        "go back to my previous request",

        "continue where we left off",

        "resume my previous task",

        "resume my appointment",

        "continue my appointment"

    }

    return command in resume_commands


# ===================================
# 5. DETECT NEW CUSTOMER REQUEST
# ===================================

def detect_context_switch(message, current_intent):

    command = normalize_command(message)

    # Detect explicit conversational transitions.

    switch_prefix = re.match(

        r"^(?:actually|instead|by the way|"

        r"before that|first|another question|"

        r"i changed my mind)\b",

        command

    )

    # Remove transition words before classification.

    if switch_prefix:

        command = command[
            switch_prefix.end():
        ].strip()

    # Recognize complete requests rather than
    # arbitrary workflow answers.

    explicit_request = re.match(

        r"^(?:"

        r"i want to|"

        r"i would like to|"

        r"i need to|"

        r"can you|"

        r"could you|"

        r"would you|"

        r"what is|"

        r"what are|"

        r"where is|"

        r"when do|"

        r"how long|"

        r"how much|"

        r"do you accept|"

        r"do you provide|"

        r"tell me|"

        r"show my|"

        r"check my|"

        r"track my|"

        r"create a|"

        r"book an|"

        r"schedule an|"

        r"update my|"

        r"change my"

        r")\b",

        command

    )

    # Do not treat ordinary field values
    # as a new customer intent.

    if not switch_prefix and not explicit_request:

        return None

    detected_intent = rule_based_intent(command)

    # Ignore ambiguous messages and chitchat.

    if detected_intent in {

        None,

        "clarification",

        "chitchat"

    }:

        return None

    # Continue if the detected intent
    # matches the current workflow.

    if detected_intent == current_intent:

        return None

    return detected_intent


# ===================================
# 6. FIND ACTIVE WORKFLOW
# ===================================

def find_active_context(state, workflow_mapping):

    for state_key, workflow_name in workflow_mapping.items():

        workflow_state = state.get(
            state_key,
            {}
        )

        if workflow_state.get(
            "active_workflow"
        ) == workflow_name:

            return {

                "state_key": state_key,

                "intent": workflow_name,

                "workflow_state": deepcopy(
                    workflow_state
                ),

                "prompt": state.get(
                    "response", ""
                )

            }

    # Order tracking has a separate state field.

    if state.get("awaiting_order_id", False):

        return {

            "state_key": "order_status",

            "intent": "order_status",

            "workflow_state": {

                "order_id": state.get(
                    "order_id", ""
                ),

                "awaiting_order_id": True

            },

            "prompt": state.get(
                "response", ""
            )

        }

    return None


# ===================================
# 7. CHECK SENSITIVE VERIFICATION STEP
# ===================================

def is_verification_context(context):

    workflow = context["workflow_state"]

    step = workflow.get(
        "current_step", ""
    )

    # Do not suspend unfinished OTP verification.

    if context["intent"] == "customer_lookup":

        return True

    if step in {

        "verify_identity",

        "collect_otp"

    }:

        return True

    return False


# ===================================
# 8. CLEAR ACTIVE CONTEXT
# ===================================

def clear_active_context(context):

    state_key = context["state_key"]

    if state_key == "order_status":

        return {

            "order_id": "",

            "awaiting_order_id": False

        }

    return {

        state_key: {},

        "order_id": "",

        "awaiting_order_id": False

    }


# ===================================
# 9. PAUSE ACTIVE WORKFLOW
# ===================================

def pause_active_workflow(
    state,
    context,
    session_id
):

    paused = deepcopy(
        state.get("paused_workflows", [])
    )

    label = WORKFLOW_LABELS.get(

        context["intent"],

        "previous request"

    )

    updates = clear_active_context(context)

    # -----------------------------------
    # HANDLE ACTIVE OTP VERIFICATION
    # -----------------------------------

    if is_verification_context(context):

        clear_verification(session_id)

        updates["paused_workflows"] = paused

        updates["context_notice"] = (

            f"I have stopped your current {label}. "

            "You can start it again later. "

        )

        return updates

    # -----------------------------------
    # LIMIT NUMBER OF SUSPENDED WORKFLOWS
    # -----------------------------------

    if len(paused) >= MAX_PAUSED_WORKFLOWS:

        return {

            "context_reply": True,

            "response": (

                "Several requests are already paused. "

                "Please complete or cancel your current "

                "request before starting another one."

            )

        }

    # -----------------------------------
    # SAVE CURRENT WORKFLOW STATE
    # -----------------------------------

    paused.append(context)

    updates["paused_workflows"] = paused

    updates["context_notice"] = (

        f"I have paused your {label}. "

    )

    return updates


# ===================================
# 10. RESTORE PREVIOUS WORKFLOW
# ===================================

def resume_previous_workflow(state):

    paused = deepcopy(
        state.get("paused_workflows", [])
    )

    if not paused:

        return {

            "context_reply": True,

            "awaiting_resume": False,

            "response": (

                "There are no paused requests. "

                "How can I help you?"

            )

        }

    # Resume the most recently paused workflow.

    previous = paused.pop()

    label = WORKFLOW_LABELS.get(

        previous["intent"],

        "previous request"

    )

    updates = {

        "paused_workflows": paused,

        "awaiting_resume": False,

        "context_reply": True,

        "intent": previous["intent"],

        "response": (

            f"Let's continue your {label}. "

            + previous["prompt"]

        )

    }

    # Restore order tracking state.

    if previous["state_key"] == "order_status":

        updates.update(
            previous["workflow_state"]
        )

    # Restore a business workflow.

    else:

        updates[previous["state_key"]] = (
            previous["workflow_state"]
        )

    return updates


# ===================================
# 11. MANAGE CONVERSATION CONTEXT
# ===================================

def manage_context(
    state,
    session_id,
    workflow_mapping
):

    message = state.get(
        "message", ""
    )

    command = normalize_command(message)

    active_context = find_active_context(

        state,

        workflow_mapping

    )

    updates = {

        "context_reply": False,

        "context_notice": "",

        "switch_intent": "",

        "context_before_step": "",

        "context_before_intent": ""

    }

    # -----------------------------------
    # HANDLE RESUMPTION CONFIRMATION
    # -----------------------------------

    if state.get("awaiting_resume", False):

        if command in {

            "yes",

            "yes please",

            "yes confirm",

            "sure",

            "okay",

            "ok"

        } or is_resume_request(message):

            updates.update(
                resume_previous_workflow(state)
            )

            return updates

        if command in {

            "no",

            "no thanks",

            "no thank you",

            "cancel"

        }:

            updates.update({

                "paused_workflows": [],

                "awaiting_resume": False,

                "context_reply": True,

                "response": (

                    "Your paused requests have been discarded. "

                    "No unfinished operation was submitted. "

                    "Is there anything else I can help you with?"

                )

            })

            return updates

        updates["awaiting_resume"] = False

    # -----------------------------------
    # EXPLICIT RESUME REQUEST
    # -----------------------------------

    if is_resume_request(message):

        if active_context:

            updates.update({

                "context_reply": True,

                "response": (

                    "A request is currently in progress. "

                    "Please complete it or say cancel "

                    "before resuming a paused request."

                )

            })

            return updates

        updates.update(
            resume_previous_workflow(state)
        )

        return updates

    # -----------------------------------
    # NO ACTIVE WORKFLOW
    # -----------------------------------

    if not active_context:

        return updates

    # Record the current step so the response
    # handler can recognize repeated questions.

    updates["context_before_intent"] = (
        active_context["intent"]
    )

    updates["context_before_step"] = (

        active_context["workflow_state"].get(

            "current_step",

            "collect_order_id"

        )

    )

    # -----------------------------------
    # DETECT CONTEXTUAL SWITCHING
    # -----------------------------------

    new_intent = detect_context_switch(

        message,

        active_context["intent"]

    )

    if new_intent:

        pause_updates = pause_active_workflow(

            state,

            active_context,

            session_id

        )

        updates.update(pause_updates)

        if not updates["context_reply"]:

            updates["switch_intent"] = new_intent

            updates["awaiting_resume"] = False

            updates["context_before_step"] = ""

            updates["context_before_intent"] = ""

        print(

            "[CONTEXT] Switch requested:",

            active_context["intent"],

            "->",

            new_intent

        )

    return updates


# ===================================
# 12. FINALIZE CONVERSATION RESPONSE
# ===================================

def finalize_context_response(
    state,
    workflow_mapping
):

    response = state.get(
        "response", ""
    )

    notice = state.get(
        "context_notice", ""
    )

    paused = state.get(
        "paused_workflows", []
    )

    active = find_active_context(

        state,

        workflow_mapping

    )

    repeated_attempts = 0

    # -----------------------------------
    # DETECT REPEATED WORKFLOW STEP
    # -----------------------------------

    if active and not state.get("context_reply"):

        current_step = (

            active["workflow_state"].get(

                "current_step",

                "collect_order_id"

            )

        )

        if (

            active["intent"]
            == state.get("context_before_intent")

            and current_step
            == state.get("context_before_step")

        ):

            repeated_attempts = (

                state.get("repeated_attempts", 0)

                + 1

            )

    # Give customers an escape option instead
    # of repeating the same question indefinitely.

    if repeated_attempts >= 2:

        response += (

            " If you are having difficulty, "

            "you can say cancel or ask me "

            "a different question."

        )

    # -----------------------------------
    # OFFER TO RESUME PAUSED WORKFLOW
    # -----------------------------------

    awaiting_resume = False

    if (

        not active

        and paused

        and not state.get("end_call", False)

    ):

        label = WORKFLOW_LABELS.get(

            paused[-1]["intent"],

            "previous request"

        )

        # Avoid asking two different questions
        # at the end of the response.

        response = response.replace(

            "Is there anything else I can help you with?",

            ""

        ).strip()

        response += (

            f" Would you like to resume "

            f"your {label}?"

        )

        awaiting_resume = True

    return {

        "response": notice + response,

        "awaiting_resume": awaiting_resume,

        "repeated_attempts": repeated_attempts,

        "context_notice": "",

        "switch_intent": "",

        "context_reply": False

    }


# ===================================
# 13. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    tests = [

        (

            "Actually, where is my order?",

            "customer_registration",

            "order_status"

        ),

        (

            "What is your refund policy?",

            "customer_registration",

            "refund"

        ),

        (

            "I want to create a support ticket",

            "customer_update",

            "support_ticket"

        ),

        (

            "John Smith",

            "customer_registration",

            None

        ),

        (

            "john@example.com",

            "customer_registration",

            None

        ),

        (

            "427193",

            "customer_lookup",

            None

        ),

        (

            "Yes confirm",

            "support_ticket",

            None

        ),

        (

            "No",

            "customer_update",

            None

        ),

        (

            "I want to book an appointment",

            "support_ticket",

            "business_request"

        )

    ]

    passed = 0

    for message, current_intent, expected in tests:

        actual = detect_context_switch(

            message,

            current_intent

        )

        success = actual == expected

        if success:

            passed += 1

        print(

            "PASS" if success else "FAIL",

            "|",

            message,

            "| Expected:", expected,

            "| Actual:", actual

        )

    print(f"\nPassed: {passed}/{len(tests)}")