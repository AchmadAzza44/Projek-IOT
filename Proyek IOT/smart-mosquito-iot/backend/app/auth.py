import base64
import hashlib
import hmac
import json
import secrets
import time
from fastapi import Depends, Header, HTTPException, status
from app.config import settings
from app.schemas import AuthUser

TOKEN_TTL_SECONDS = 60 * 60 * 12  # 12 hours


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_access_token(username: str) -> str:
    payload = {
        "sub": username,
        "role": "admin",
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(
        settings.auth_secret.encode("utf-8"),
        body.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{body}.{_b64url_encode(signature)}"


def verify_access_token(token: str) -> AuthUser:
    try:
        body_part, sig_part = token.split(".", 1)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization token format",
        ) from exc

    expected_sig = hmac.new(
        settings.auth_secret.encode("utf-8"),
        body_part.encode("ascii"),
        hashlib.sha256,
    ).digest()

    try:
        provided_sig = _b64url_decode(sig_part)
        payload = json.loads(_b64url_decode(body_part).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed authorization token",
        ) from exc

    if not secrets.compare_digest(expected_sig, provided_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token signature",
        )

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired, please sign in again",
        )

    username = payload.get("sub")
    if not isinstance(username, str) or not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        )

    return AuthUser(username=username, role="admin")


def verify_admin_credentials(username: str, password: str) -> bool:
    user_ok = secrets.compare_digest(username.strip(), settings.admin_username)
    pass_ok = secrets.compare_digest(password, settings.admin_password)
    return user_ok and pass_ok


def require_admin(authorization: str | None = Header(default=None)) -> AuthUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required",
        )
    token = authorization.split(" ", 1)[1].strip()
    return verify_access_token(token)


def verify_esp32_token(x_device_token: str | None = Header(default=None)) -> None:
    if not settings.esp32_token:
        return
    if not x_device_token or not secrets.compare_digest(
        x_device_token, settings.esp32_token
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Device-Token",
        )


AdminDep = Depends(require_admin)
Esp32AuthDep = Depends(verify_esp32_token)

