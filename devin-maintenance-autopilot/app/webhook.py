"""GitHub webhook signature verification (X-Hub-Signature-256)."""

from __future__ import annotations

import hashlib
import hmac


def verify_signature(payload_body: bytes, signature_header: str | None, secret: str) -> bool:
    """Validate a GitHub HMAC-SHA256 webhook signature.

    GitHub sends `X-Hub-Signature-256: sha256=<hexdigest>`. We recompute the
    HMAC of the raw body with the shared secret and compare in constant time.

    If no secret is configured we treat the request as valid (dev/demo mode);
    callers should warn loudly in that case.
    """
    if not secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False

    expected = hmac.new(
        secret.encode("utf-8"), payload_body, hashlib.sha256
    ).hexdigest()
    provided = signature_header.split("=", 1)[1]
    return hmac.compare_digest(expected, provided)
