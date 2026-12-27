import hashlib
import hmac
import re
import secrets
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from fastapi import Header, HTTPException, Request, status

from app.core.config import get_settings

WORKSPACE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{12,64}$")

# Matches standalone 4-digit phone verification sequences in transcripts/logs
_VERIFICATION_DIGIT_CONTEXT_RE = re.compile(
    r"(?i)(\b(?:last\s+(?:four|4)\s*(?:digits?)?|phone|number|digits?|pin|ending\s+(?:in|with)|akhiri|aakhiri|chaar|char)\b[\s:is\-]*(?:are\s+)?)"
    r"(\d[\s\-]*\d[\s\-]*\d[\s\-]*\d\b)"
)
_BARE_FOUR_DIGITS_RE = re.compile(r"\b(\d{4})\b")
_YEAR_LIKE_RE = re.compile(r"^(19|20)\d{2}$")


def generate_workspace_credentials() -> Tuple[str, str]:
    workspace_id = f"ws_{secrets.token_hex(12)}"
    token = sign_workspace_id(workspace_id)
    return workspace_id, token


def sign_workspace_id(workspace_id: str) -> str:
    secret = get_settings().workspace_secret.encode("utf-8")
    digest = hmac.new(secret, workspace_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return digest


def verify_workspace_token(workspace_id: Optional[str], token: Optional[str]) -> bool:
    if not workspace_id or not token:
        return False
    if not WORKSPACE_ID_RE.match(workspace_id):
        return False
    expected = sign_workspace_id(workspace_id)
    return hmac.compare_digest(expected, token)


def require_workspace(
    x_workspace_id: Optional[str] = Header(default=None, alias="X-Workspace-Id"),
    x_workspace_token: Optional[str] = Header(default=None, alias="X-Workspace-Token"),
) -> str:
    if not verify_workspace_token(x_workspace_id, x_workspace_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing workspace credentials. Refresh the page to initialize your isolated demo workspace.",
        )
    assert x_workspace_id is not None
    return x_workspace_id


def redact_phone_digits(text: str, known_digits: Optional[set[str]] = None) -> str:
    """
    Redact phone verification digits from persistent transcripts, summaries, and logs.
    Preserves order IDs (ORD-101), prices (₹699, ₹2,500), tracking numbers (BD-982103),
    and years (2026).
    """
    if not text:
        return text

    result = text
    # First redact any exact known verification digits seen in this session
    if known_digits:
        for digits in known_digits:
            if digits and len(digits) == 4 and digits.isdigit():
                # Exact match and spaced/hyphenated spoken match (e.g. "4 3 2 1" or "4-3-2-1")
                spaced = r"[\s\-]*".join(digits)
                result = re.sub(rf"(?<![A-Za-z0-9\-]){spaced}(?![A-Za-z0-9])", "****", result)

    # Redact digits appearing in phone/verification context
    result = _VERIFICATION_DIGIT_CONTEXT_RE.sub(r"\1****", result)

    # Redact standalone 4-digit numbers that are not prices, years, tracking/order IDs
    def _replace_bare(match: re.Match[str]) -> str:
        val = match.group(1)
        start = match.start()
        end = match.end()
        prefix = result[max(0, start - 3) : start]
        suffix = result[end : end + 2]
        if _YEAR_LIKE_RE.match(val):
            return val
        if "₹" in prefix or "Rs" in prefix or "INR" in prefix or "-" in prefix or "BD" in prefix or "DL" in prefix:
            return val
        if suffix.startswith(("0", "%")):
            return val
        if start > 0 and result[start - 1] in ("₹", "-", ",", "."):
            return val
        # Keep numbers right after ORD/BD/DL or currency words
        wider_prefix = result[max(0, start - 10) : start].lower()
        if any(tok in wider_prefix for tok in ("rupee", "rs.", "inr", "₹", "ord-", "bd-", "dl-", "tracking")):
            return val
        # Likely a bare 4-digit verification code
        return "****"

    result = _BARE_FOUR_DIGITS_RE.sub(_replace_bare, result)
    return result


class SlidingWindowRateLimiter:
    """Lightweight in-memory per-key sliding-window rate limiter for zero-cost hosting."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> Tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
            return False, retry_after
        bucket.append(now)
        return True, 0

    def reset(self) -> None:
        self._hits.clear()


rate_limiter = SlidingWindowRateLimiter(
    max_requests=get_settings().rate_limit_requests_per_minute,
    window_seconds=60,
)


def client_key_from_request(request: Request) -> str:
    ws = request.headers.get("X-Workspace-Id")
    if ws and WORKSPACE_ID_RE.match(ws):
        return f"ws:{ws}"
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    host = forwarded or (request.client.host if request.client else "unknown")
    return f"ip:{host}"
