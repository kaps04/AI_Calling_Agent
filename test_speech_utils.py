
# ===================================
# 1. IMPORT NORMALIZATION FUNCTIONS
# ===================================

from speech_utils import (
    normalize_email,
    normalize_phone_number,
    normalize_customer_id
)


# ===================================
# 2. DEFINE EMAIL TEST CASES
# ===================================

email_tests = [

    (
        "alex at example dot com",
        "alex@example.com"
    ),

    (
        "John dot Smith at gmail dot com",
        "john.smith@gmail.com"
    ),

    (
        "john underscore smith at gmail dot com",
        "john_smith@gmail.com"
    ),

    (
        "john one two three at gmail dot com",
        "john123@gmail.com"
    ),

    (
        "My email is alex@example.com",
        "alex@example.com"
    ),

    (
        "this is not an email",
        None
    )

]


# ===================================
# 3. DEFINE PHONE NUMBER TEST CASES
# ===================================

phone_tests = [

    (
        "nine eight zero one two three four five six seven",
        "9801234567"
    ),

    (
        "plus nine seven seven nine eight zero one two three four five six seven",
        "+9779801234567"
    ),

    (
        "+1 (202) 555-0142",
        "+12025550142"
    ),

    (
        "nine eight double zero one two three four five six",
        "9800123456"
    ),

    (
        "I don't have a phone number",
        None
    )

]


# ===================================
# 4. DEFINE CUSTOMER ID TEST CASES
# ===================================

customer_id_tests = [

    (
        "CUS-101",
        "CUS-101"
    ),

    (
        "one zero two",
        "CUS-102"
    ),

    (
        "C U S one hundred and five",
        "CUS-105"
    ),

    (
        "I need help",
        None
    )

]


# ===================================
# 5. CREATE REUSABLE TEST FUNCTION
# ===================================

def run_tests(title, function, test_cases):

    passed = 0

    print("\n" + "=" * 60)

    print(title)

    print("=" * 60)

    for text, expected in test_cases:

        # Execute the normalization function.

        result = function(text)

        # Compare actual and expected results.

        if result == expected:

            passed += 1

            print("[PASS]")

        else:

            print("[FAIL]")

        print("Input:   ", text)

        print("Expected:", expected)

        print("Result:  ", result)

        print("-" * 60)

    print(
        f"Tests passed: {passed}/{len(test_cases)}"
    )

    return passed


# ===================================
# 6. EXECUTE ALL AUTOMATED TESTS
# ===================================

if __name__ == "__main__":

    # Test email normalization.

    email_passed = run_tests(

        "EMAIL NORMALIZATION TESTS",

        normalize_email,

        email_tests

    )

    # Test phone number normalization.

    phone_passed = run_tests(

        "PHONE NUMBER NORMALIZATION TESTS",

        normalize_phone_number,

        phone_tests

    )

    # Test customer ID normalization.

    customer_id_passed = run_tests(

        "CUSTOMER ID NORMALIZATION TESTS",

        normalize_customer_id,

        customer_id_tests

    )


    # ===================================
    # 7. DISPLAY FINAL TEST SUMMARY
    # ===================================

    total_passed = (

        email_passed

        + phone_passed

        + customer_id_passed

    )

    total_tests = (

        len(email_tests)

        + len(phone_tests)

        + len(customer_id_tests)

    )

    print("\n" + "=" * 60)

    print("FINAL TEST SUMMARY")

    print("=" * 60)

    print(
        f"Email tests: {email_passed}/{len(email_tests)}"
    )

    print(
        f"Phone tests: {phone_passed}/{len(phone_tests)}"
    )

    print(
        f"Customer ID tests: {customer_id_passed}/{len(customer_id_tests)}"
    )

    print(
        f"Total tests: {total_passed}/{total_tests}"
    )

    print(
        f"Success rate: {total_passed / total_tests * 100:.2f}%"
    )

    if total_passed == total_tests:

        print("[SUCCESS] All tests passed.")

    else:

        print("[WARNING] Some tests failed.")

    print("=" * 60)

    # Return a nonzero exit code if tests fail.

    raise SystemExit(
        0 if total_passed == total_tests else 1
    )
