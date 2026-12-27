from app.tools.normalizer import (
    detect_cancellation_confirmation,
    detect_language,
    is_cancellation_confirmation_question,
    normalize_order_id,
    normalize_phone_last_four,
)


def test_normalize_order_id_english_and_hindi():
    assert normalize_order_id("ORD-101") == "ORD-101"
    assert normalize_order_id("ord 103") == "ORD-103"
    assert normalize_order_id("order one zero three") == "ORD-103"
    assert normalize_order_id("ऑर्डर एक शून्य पांच") == "ORD-105"
    assert normalize_order_id("my order number is 106") == "ORD-106"
    assert normalize_order_id("no order here") is None


def test_normalize_phone_last_four_english_and_hindi():
    assert normalize_phone_last_four("4321") == "4321"
    assert normalize_phone_last_four("four three two one") == "4321"
    assert normalize_phone_last_four("double one seven seven") == "1177"
    assert normalize_phone_last_four("chaar teen do ek") == "4321"
    assert normalize_phone_last_four("११७७") == "1177"
    assert normalize_phone_last_four("12") is None


def test_cancellation_confirmation_classifier():
    assert detect_cancellation_confirmation("Yes, please cancel it") == "confirmed"
    assert detect_cancellation_confirmation("Haan ji kar do") == "confirmed"
    assert detect_cancellation_confirmation("हाँ कर दीजिए") == "confirmed"
    assert detect_cancellation_confirmation("No, wait, don't cancel") == "denied"
    assert detect_cancellation_confirmation("Nahi rehne do") == "denied"
    assert detect_cancellation_confirmation("Maybe, let me think") == "unclear"


def test_confirmation_question_detector():
    assert is_cancellation_confirmation_question(
        "Would you like me to confirm cancelling order ORD-103?", "ORD-103"
    )
    assert is_cancellation_confirmation_question(
        "Kya main aapka order ORD-103 cancel kar doon?", "ORD-103"
    )
    assert not is_cancellation_confirmation_question(
        "Your order ORD-103 is currently Processing.", "ORD-103"
    )
    assert not is_cancellation_confirmation_question(
        "Are you sure you want to cancel?", "ORD-103"
    )


def test_detect_language_multilingual():
    assert detect_language("Where is my Vitamin C Serum order?") == "English"
    assert detect_language("मेरा ऑर्डर कब आएगा?") == "Hindi"
    assert detect_language("Mera order ORD-101 kab milega bhai?") == "Hinglish"
