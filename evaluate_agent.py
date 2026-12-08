# ===================================
# 1. IMPORT LIBRARIES
# ===================================

import csv
import time

from intent import classify_intent

from speech_utils import normalize_customer_message


# ===================================
# 2. INTENT TEST DATASET
# ===================================

INTENT_TESTS = [
    ("Where is my order?", "order_status"),
    ("Track my order", "order_status"),
    ("What is your refund policy?", "refund"),
    ("What are your business hours?", "business_hours"),
    ("Hello", "chitchat"),
    ("I want to register as a new customer", "customer_registration"),
    ("I want to check my account", "customer_lookup"),
    ("I want to update my phone number", "customer_update"),
    ("I want to create a support ticket", "support_ticket"),
    ("I want to book an appointment", "business_request"),
    ("I want to speak with a human representative", "human_support")
]


# ===================================
# 3. NORMALIZATION TEST DATASET
# ===================================

NORMALIZATION_TESTS = [
    ("one zero one", "ORD-101"),
    ("one zero two", "ORD-102"),
    ("one hundred and three", "ORD-103"),
    ("one oh four", "ORD-104"),
    ("105", "ORD-105"),
    ("ORD-101", "ORD-101"),
    ("My order number is one zero one", "ORD-101")
]


# ===================================
# 4. EVALUATION FUNCTION
# ===================================

def evaluate(category, cases, function):

    results = []

    for message, expected in cases:

        start = time.perf_counter()

        try:
            actual = function(message)
        except Exception as error:
            actual = f"ERROR: {error}"

        latency = time.perf_counter() - start

        passed = actual == expected

        results.append({
            "category": category,
            "input": message,
            "expected": expected,
            "actual": actual,
            "passed": passed,
            "latency_seconds": round(latency, 4)
        })

        print(
            "PASS" if passed else "FAIL",
            "|", message,
            "| Expected:", expected,
            "| Actual:", actual
        )

    return results


# ===================================
# 5. PERFORMANCE REPORT
# ===================================

def report(results):

    total = len(results)

    passed = sum(
        record["passed"] for record in results
    )

    average_latency = sum(
        record["latency_seconds"]
        for record in results
    ) / total if total else 0

    print("\nTotal tests:", total)
    print("Passed:", passed)
    print("Failed:", total - passed)

    accuracy = passed / total * 100 if total else 0

    print(f"Accuracy: {accuracy:.2f}%")
    print(f"Average latency: {average_latency:.4f}s")


# ===================================
# 6. EXPORT RESULTS
# ===================================

def export_results(results):

    with open(
        "evaluation_results.csv",
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "category",
                "input",
                "expected",
                "actual",
                "passed",
                "latency_seconds"
            ]
        )

        writer.writeheader()
        writer.writerows(results)


# ===================================
# 7. MAIN EXECUTION
# ===================================

if __name__ == "__main__":

    print("\nINTENT EVALUATION")

    intent_results = evaluate(
        "intent",
        INTENT_TESTS,
        classify_intent
    )

    report(intent_results)

    print("\nSPEECH NORMALIZATION EVALUATION")

    normalization_results = evaluate(
        "normalization",
        NORMALIZATION_TESTS,
        lambda message: normalize_customer_message(
            message,
            awaiting_order_id=True
        )
    )

    report(normalization_results)

    export_results(
        intent_results + normalization_results
    )

    print("\nResults saved to evaluation_results.csv")
