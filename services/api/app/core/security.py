from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.core.config import get_settings

_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def create_token(
    subject: str,
    token_type: str,
    extra_claims: dict[str, Any] | None = None,
    expires_delta: timedelta | None = None,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    if expires_delta is None:
        if token_type == "access":
            expires_delta = timedelta(minutes=settings.jwt_access_token_expire_minutes)
        else:
            expires_delta = timedelta(days=settings.jwt_refresh_token_expire_days)
    exp = now + expires_delta
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, exp


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise ValueError("Invalid or expired token") from exc
    if payload.get("type") != expected_type:
        raise ValueError(f"Expected {expected_type} token")
    if not payload.get("sub"):
        raise ValueError("Token missing subject")
    return payload


def generate_nonce(num_bytes: int = 32) -> str:
    return secrets.token_urlsafe(num_bytes)


def hash_token_value(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _get_fernet() -> Fernet:
    key = get_settings().biometric_encryption_key
    return Fernet(key.encode("utf-8") if isinstance(key, str) else key)


def encrypt_biometric_embedding(embedding: list[float]) -> bytes:
    raw = json.dumps(embedding, separators=(",", ":")).encode("utf-8")
    return _get_fernet().encrypt(raw)


def decrypt_biometric_embedding(ciphertext: bytes) -> list[float]:
    try:
        raw = _get_fernet().decrypt(ciphertext)
    except InvalidToken as exc:
        raise ValueError("Failed to decrypt biometric template") from exc
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, list) or not all(isinstance(x, (int, float)) for x in data):
        raise ValueError("Invalid decrypted biometric template payload")
    return [float(x) for x in data]


def sign_qr_token(
    session_id: str,
    institution_id: str,
    secret_version: int = 1,
    interval_seconds: int = 30,
    now_ts: int | None = None,
) -> tuple[str, int, datetime]:
    settings = get_settings()
    ts = int(time.time()) if now_ts is None else int(now_ts)
    window = ts // max(10, interval_seconds)
    expires_epoch = (window + 1) * max(10, interval_seconds)
    expires_at = datetime.fromtimestamp(expires_epoch, tz=timezone.utc)
    payload_str = f"{institution_id}:{session_id}:{secret_version}:{window}:{interval_seconds}"
    sig = hmac.new(
        settings.qr_signing_secret.encode("utf-8"),
        payload_str.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    raw_token = f"{payload_str}:{sig}"
    encoded = base64.urlsafe_b64encode(raw_token.encode("utf-8")).decode("ascii").rstrip("=")
    return encoded, window, expires_at


def verify_qr_token(
    qr_token: str,
    expected_session_id: str,
    expected_institution_id: str,
    expected_secret_version: int = 1,
    allow_previous_window: bool = True,
    now_ts: int | None = None,
) -> tuple[bool, str, int | None]:
    settings = get_settings()
    try:
        padding = "=" * (-len(qr_token) % 4)
        decoded = base64.urlsafe_b64decode((qr_token + padding).encode("ascii")).decode("utf-8")
        parts = decoded.split(":")
        if len(parts) != 6:
            return False, "QR_MALFORMED", None
        inst_id, sess_id, ver_str, win_str, int_str, provided_sig = parts
        secret_version = int(ver_str)
        window = int(win_str)
        interval_seconds = int(int_str)
    except Exception:
        return False, "QR_MALFORMED", None

    if inst_id != expected_institution_id:
        return False, "QR_TENANT_MISMATCH", None
    if sess_id != expected_session_id:
        return False, "QR_SESSION_MISMATCH", None
    if secret_version != expected_secret_version:
        return False, "QR_KEY_VERSION_INVALID", None

    payload_str = f"{inst_id}:{sess_id}:{ver_str}:{win_str}:{int_str}"
    expected_sig = hmac.new(
        settings.qr_signing_secret.encode("utf-8"),
        payload_str.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    if not hmac.compare_digest(provided_sig, expected_sig):
        return False, "QR_SIGNATURE_INVALID", None

    ts = int(time.time()) if now_ts is None else int(now_ts)
    current_window = ts // max(10, interval_seconds)
    min_window = current_window - (1 if allow_previous_window else 0)
    if window < min_window or window > current_window + 1:
        return False, "QR_EXPIRED", window
    return True, "QR_VALID", window
