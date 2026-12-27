import re
from typing import Optional

# Devanagari digits to ASCII
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# English + Hindi/Hinglish spoken number words
_WORD_TO_DIGIT = {
    "zero": "0",
    "oh": "0",
    "o": "0",
    "shunya": "0",
    "sunya": "0",
    "sifar": "0",
    "one": "1",
    "ek": "1",
    "two": "2",
    "do": "2",
    "three": "3",
    "teen": "3",
    "tin": "3",
    "four": "4",
    "char": "4",
    "chaar": "4",
    "five": "5",
    "panch": "5",
    "paanch": "5",
    "six": "6",
    "chhe": "6",
    "che": "6",
    "chah": "6",
    "seven": "7",
    "saat": "7",
    "sat": "7",
    "eight": "8",
    "aath": "8",
    "ath": "8",
    "nine": "9",
    "nau": "9",
    "no": "9",  # caution: handled only when inside digit context
}

_MULTIPLIER_WORDS = {"double": 2, "triple": 3}

# Hindi Devanagari word map
_DEVANAGARI_WORDS = {
    "शून्य": "0",
    "जीरो": "0",
    "एक": "1",
    "दो": "2",
    "तीन": "3",
    "चार": "4",
    "पांच": "5",
    "पाँच": "5",
    "छह": "6",
    "छे": "6",
    "सात": "7",
    "आठ": "8",
    "नौ": "9",
}


def _replace_spoken_digits(text: str) -> str:
    """Convert Devanagari digits and spoken EN/HI number words into digits."""
    s = (text or "").translate(_DEVANAGARI_DIGITS)
    for word, digit in _DEVANAGARI_WORDS.items():
        s = s.replace(word, f" {digit} ")

    tokens = re.findall(r"[A-Za-z0-9\-]+", s.lower())
    out: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in _MULTIPLIER_WORDS and i + 1 < len(tokens):
            nxt = tokens[i + 1]
            rep = _MULTIPLIER_WORDS[tok]
            if nxt.isdigit() and len(nxt) == 1:
                out.append(nxt * rep)
                i += 2
                continue
            if nxt in _WORD_TO_DIGIT and nxt != "no":
                out.append(_WORD_TO_DIGIT[nxt] * rep)
                i += 2
                continue
        if tok in _WORD_TO_DIGIT:
            # Avoid converting ordinary English word "no" unless adjacent to digits/order words
            if tok == "no":
                prev_is_digit = bool(out and out[-1].isdigit())
                nxt_is_digit = bool(i + 1 < len(tokens) and (tokens[i + 1].isdigit() or tokens[i + 1] in _WORD_TO_DIGIT))
                if not (prev_is_digit or nxt_is_digit):
                    out.append(tok)
                    i += 1
                    continue
            out.append(_WORD_TO_DIGIT[tok])
        else:
            out.append(tok)
        i += 1
    return " ".join(out)


def normalize_order_id(raw: Optional[str]) -> Optional[str]:
    """
    Normalize order IDs from text or speech in English/Hindi/Hinglish.
    Examples:
      'ord 101' -> 'ORD-101'
      'ORD-103' -> 'ORD-103'
      'order one zero three' -> 'ORD-103'
      'ऑर्डर एक शून्य तीन' -> 'ORD-103'
      '105' -> 'ORD-105'
    """
    if not raw:
        return None
    converted = _replace_spoken_digits(str(raw))
    # Direct pattern like ord-101 or ord 1 0 1 or order 101
    m = re.search(r"(?i)\b(?:o\s*r\s*d|ord|order)[\s\-:]*(\d)[\s\-]*(\d)[\s\-]*(\d)\b", converted)
    if m:
        return f"ORD-{m.group(1)}{m.group(2)}{m.group(3)}"
    m2 = re.search(r"(?i)\b(?:ord|order)?[\s\-:]*(\d{3})\b", converted)
    if m2:
        return f"ORD-{m2.group(1)}"
    # Fallback: collapse all digits if length == 3
    digits = re.sub(r"\D", "", converted)
    if len(digits) == 3:
        return f"ORD-{digits}"
    return None


def normalize_phone_last_four(raw: Optional[str]) -> Optional[str]:
    """
    Normalize 4-digit phone verification suffix from text or speech in English/Hindi.
    Examples:
      '4321' -> '4321'
      'four three two one' -> '4321'
      'double one seven seven' -> '1177'
      'char teen do ek' -> '4321'
      '११७७' -> '1177'
    """
    if not raw:
        return None
    converted = _replace_spoken_digits(str(raw))
    # Look for exactly 4 consecutive digits after stripping spaces/hyphens inside numeric run
    compact = re.sub(r"(\d)[\s\-]+(?=\d)", r"\1", converted)
    matches = re.findall(r"\b\d{4}\b", compact)
    if matches:
        return matches[-1]
    digits = re.sub(r"\D", "", converted)
    if len(digits) == 4:
        return digits
    return None


def detect_cancellation_confirmation(text: str) -> str:
    """
    Classify customer reply when Aria is awaiting explicit cancellation confirmation.
    Returns: 'confirmed' | 'denied' | 'unclear'
    """
    if not text:
        return "unclear"
    s = text.strip().lower()

    # Negative phrases always take priority (e.g. "no wait", "don't cancel", "nahi")
    neg_patterns = [
        r"\b(no|nope|nah|nahi|nahin|mat|don'?t|do\s+not|stop|cancel\s+nahi|wait|hold\s+on|never\s+mind|change\s+my\s+mind|keep\s+it|rehne\s+do|ruko|नहीं|मत|रुको|रहने\s+दो)\b",
    ]
    for p in neg_patterns:
        if re.search(p, s):
            return "denied"

    # Ambiguous hedging
    hedge_patterns = [
        r"\b(maybe|perhaps|not\s+sure|think\s+about|let\s+me\s+check|shayad|pata\s+nahi|soch\s+ke|शायद)\b",
    ]
    for p in hedge_patterns:
        if re.search(p, s):
            return "unclear"

    # Clear affirmative confirmation in English, Hindi, or Hinglish
    pos_patterns = [
        r"\b(yes|yeah|yep|yup|sure|confirm|confirmed|please\s+cancel|go\s+ahead|proceed|do\s+it|definitely|absolutely|haan|han|haa|ji|ji\s+haan|kar\s+do|kardo|kar\s+dijiye|bilkul|pakka|theek\s+hai|thik\s+hai|ok|okay)\b",
        r"(हाँ|हां|जी\s*हाँ|कर\s*दो|कर\s*दीजिए|बिल्कुल|पक्का|ठीक\s*है|जी)",
    ]
    for p in pos_patterns:
        if re.search(p, s):
            return "confirmed"

    return "unclear"


def is_cancellation_confirmation_question(aria_text: str, order_id: str) -> bool:
    """
    Verify on the server side that Aria actually asked an explicit confirmation
    question referencing the specific order ID before permitting cancellation.
    """
    if not aria_text or not order_id:
        return False
    low = aria_text.lower()
    oid_digits = order_id.lower().replace("ord-", "")
    mentions_order = (order_id.lower() in low) or (oid_digits in low)
    asks_confirm = any(
        kw in low
        for kw in (
            "confirm",
            "would you like me to cancel",
            "should i cancel",
            "shall i cancel",
            "are you sure",
            "cancel kar do",
            "cancel kar dun",
            "cancel karu",
            "cancel kar doon",
            "kya main",
            "क्या मैं",
            "पक्का",
            "पुष्टि",
            "कन्फर्म",
        )
    )
    return mentions_order and asks_confirm


def detect_language(text: str) -> str:
    """Detect English, Hindi (Devanagari), or Hinglish from customer text."""
    if not text or not text.strip():
        return "English"
    # Devanagari unicode block
    dev_chars = sum(1 for ch in text if "\u0900" <= ch <= "\u097F")
    if dev_chars >= 3:
        return "Hindi"

    low = text.lower()
    hinglish_markers = {
        "mera", "meri", "mere", "kya", "hai", "hain", "nahi", "nahin", "haan", "han",
        "karna", "kardo", "kar", "do", "mujhe", "aap", "aapka", "batao", "bataiye",
        "kab", "milega", "ayega", "aayega", "hoga", "ho", "gaya", "gayi", "sakta",
        "sakti", "toota", "kharaab", "kharab", "wapas", "wapasi", "paisa", "paise",
        "madad", "dhanyavaad", "shukriya", "theek", "thik", "ji", "bhai", "dost",
        "baat", "karni", "order", "cancel", "refund",
    }
    words = set(re.findall(r"[a-z]+", low))
    hits = words.intersection(hinglish_markers)
    # Require Hindi-specific markers beyond English loanwords ('order', 'cancel', 'refund')
    non_loan_hits = hits - {"order", "cancel", "refund"}
    if len(non_loan_hits) >= 2 or (len(non_loan_hits) >= 1 and len(words) <= 4):
        return "Hinglish"
    return "English"
