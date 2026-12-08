# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import os
import re
import subprocess

from threading import Lock


# ===================================
# 2. CONFIGURATION
# ===================================

VM_NAME = os.getenv(
    "ASTERISK_VM_NAME",
    "asterisk-vm"
)

ALLOWED_EXTENSIONS = {"1001"}

AI_EXTENSION = "6000"

OUTBOUND_CONTEXT = "ai-outbound"

CALL_LOCK = Lock()


# ===================================
# 3. EXECUTE ASTERISK COMMAND
# ===================================

def execute_asterisk_command(command):

    # Execute commands inside the Ubuntu VM.

    arguments = [
        "multipass",
        "exec",
        VM_NAME,
        "--",
        "sudo",
        "-n",
        "asterisk",
        "-rx",
        command
    ]

    try:

        result = subprocess.run(
            arguments,
            capture_output=True,
            text=True,
            timeout=45
        )

    except subprocess.TimeoutExpired:

        raise RuntimeError(
            "Asterisk command timed out."
        )

    except FileNotFoundError:

        raise RuntimeError(
            "Multipass is not installed or accessible."
        )

    output = result.stdout.strip()

    error = result.stderr.strip()

    if result.returncode != 0:

        raise RuntimeError(
            error or output or "Command failed."
        )

    if re.search(
        r"No such command|"
        r"Unable to connect|"
        r"Command .* failed",
        output + "\n" + error,
        re.IGNORECASE
    ):

        raise RuntimeError(output or error)

    return output


# ===================================
# 4. ASTERISK HEALTH
# ===================================

def get_telephony_health():

    try:

        version = execute_asterisk_command(
            "core show version"
        )

        return {
            "online": True,
            "version": version,
            "vm": VM_NAME,
            "transport": "SIP/UDP"
        }

    except Exception as error:

        print(
            "[TELEPHONY ERROR]",
            str(error)
        )

        return {
            "online": False,
            "version": None,
            "vm": VM_NAME,
            "transport": "SIP/UDP"
        }


# ===================================
# 5. ACTIVE CALL MONITORING
# ===================================

def get_active_calls():

    output = execute_asterisk_command(
        "core show channels"
    )

    calls = re.search(
        r"(\d+)\s+active calls?",
        output
    )

    channels = re.search(
        r"(\d+)\s+active channels?",
        output
    )

    processed = re.search(
        r"(\d+)\s+calls? processed",
        output
    )

    if not calls:

        raise RuntimeError(
            "Unable to determine active call count."
        )

    return {
        "active_calls": int(calls.group(1)),
        "active_channels": (
            int(channels.group(1))
            if channels else None
        ),
        "processed_calls": (
            int(processed.group(1))
            if processed else None
        ),
        "details": output
    }


# ===================================
# 6. REGISTERED SIP CONTACTS
# ===================================

def get_registered_contacts():

    output = execute_asterisk_command(
        "pjsip show contacts"
    )

    extensions = sorted(set(
        re.findall(
            r"Contact:\s+(\d+)/",
            output
        )
    ))

    return {
        "registered_extensions": extensions,
        "total_registered": len(extensions),
        "contacts": output
    }


# ===================================
# 7. TELEPHONY STATUS
# ===================================

def get_telephony_status():

    health = get_telephony_health()

    if not health["online"]:

        return {
            **health,
            "active_calls": None,
            "registered_extensions": [],
            "total_registered": None
        }

    calls = get_active_calls()

    contacts = get_registered_contacts()

    return {
        **health,
        **calls,
        **contacts
    }


# ===================================
# 8. OUTBOUND CALL
# ===================================

def originate_call(extension, confirmed=False):

    if not confirmed:

        raise ValueError(
            "Explicit call authorization is required."
        )

    if extension not in ALLOWED_EXTENSIONS:

        raise ValueError(
            "Telephone extension is not authorized."
        )

    with CALL_LOCK:

        # Prevent starting another call when
        # Asterisk reports an active call.

        calls = get_active_calls()

        if calls["active_calls"] > 0:

            raise ValueError(
                "Another telephone call is active."
            )

        # Ensure the destination is registered.

        contacts = get_registered_contacts()

        if extension not in contacts[
            "registered_extensions"
        ]:

            raise ValueError(
                "The telephone is not registered."
            )

        # Construct an authorized outbound command.

        command = (
            f"channel originate PJSIP/{extension} "
            f"extension "
            f"{AI_EXTENSION}@{OUTBOUND_CONTEXT}"
        )

        print(
            "[TELEPHONY] Calling extension:",
            extension
        )

        execute_asterisk_command(command)

    return {
        "success": True,
        "extension": extension,
        "direction": "outbound",
        "status": "origination_requested",
        "message": "Outbound call request submitted."
    }


# ===================================
# 9. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    import json

    try:

        status = get_telephony_status()

        print(
            json.dumps(
                status,
                indent=4
            )
        )

    except Exception as error:

        print(
            "[ERROR]",
            str(error)
        )