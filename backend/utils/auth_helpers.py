"""
Trash2Cash — JWT Auth Helpers
Provides token generation, decoding, and route-protection decorators.
"""
import jwt
import bcrypt
from functools import wraps
from datetime import datetime, timedelta, timezone
from flask import request, jsonify, current_app


# ── Token Generation ─────────────────────────────────────────────────────────

def generate_token(user_id: int, role: str = "user") -> str:
    """Create a signed JWT with expiry."""
    expiry = datetime.now(timezone.utc) + timedelta(
        hours=current_app.config["JWT_EXPIRY_HOURS"]
    )
    payload = {"sub": user_id, "role": role, "exp": expiry}
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def decode_token(token: str) -> dict:
    """Decode and verify a JWT. Raises jwt exceptions on failure."""
    return jwt.decode(
        token, current_app.config["SECRET_KEY"], algorithms=["HS256"]
    )


# ── Password Helpers ─────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def check_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ── Auth Decorators ───────────────────────────────────────────────────────────

def _extract_token():
    """Pull Bearer token from Authorization header."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return None


def require_auth(f):
    """Decorator: protect user routes — injects current_user_id into kwargs."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = _extract_token()
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        try:
            payload = decode_token(token)
            if payload.get("role") not in ("user", "admin"):
                return jsonify({"error": "Forbidden"}), 403
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired, please login again"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        kwargs["current_user_id"] = payload["sub"]
        return f(*args, **kwargs)
    return decorated


def require_vendor(f):
    """Decorator: protect vendor routes — injects current_vendor_id into kwargs."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = _extract_token()
        if not token:
            return jsonify({"error": "Vendor authentication required"}), 401
        try:
            payload = decode_token(token)
            if payload.get("role") != "vendor":
                return jsonify({"error": "Vendor access only"}), 403
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        kwargs["current_vendor_id"] = payload["sub"]
        return f(*args, **kwargs)
    return decorated


# ── Validation Helpers ────────────────────────────────────────────────────────

def validate_email(email: str) -> bool:
    return "@" in email and "." in email.split("@")[-1]


def allowed_file(filename: str, allowed: set) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed
