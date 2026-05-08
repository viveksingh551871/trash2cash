"""
Trash2Cash — Auth Routes
POST /api/signup        Register new user
POST /api/login         User login → JWT
POST /api/vendor/login  Vendor login → JWT
POST /api/logout        (client-side — just confirmation)
GET  /api/me            Current user profile
"""
from flask import Blueprint, request, jsonify, current_app
from database.db import get_connection
from utils.auth_helpers import (
    hash_password, check_password, generate_token,
    require_auth, validate_email
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    name  = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    pw    = data.get("password") or ""

    if not name or not email or not pw:
        return jsonify({"error": "name, email and password are required"}), 400
    if not validate_email(email):
        return jsonify({"error": "Invalid email address"}), 400
    if len(pw) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    db = get_connection(current_app.config["DB_PATH"])
    try:
        if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
            return jsonify({"error": "Email already registered"}), 409

        pw_hash = hash_password(pw)
        cur = db.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?,?,?)",
            (name, email, pw_hash),
        )
        db.commit()
        user_id = cur.lastrowid
        token = generate_token(user_id, role="user")
        return jsonify({"message": "Account created!", "token": token,
                        "user": {"id": user_id, "name": name, "email": email}}), 201
    finally:
        db.close()


@auth_bp.route("/login", methods=["POST"])
def login():
    data  = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    pw    = data.get("password") or ""

    if not email or not pw:
        return jsonify({"error": "Email and password required"}), 400

    db = get_connection(current_app.config["DB_PATH"])
    try:
        user = db.execute(
            "SELECT id, name, email, password_hash, wallet_balance FROM users WHERE email=?",
            (email,)
        ).fetchone()
        if not user or not check_password(pw, user["password_hash"]):
            return jsonify({"error": "Invalid email or password"}), 401

        token = generate_token(user["id"], role="user")
        return jsonify({
            "token": token,
            "user": {
                "id": user["id"], "name": user["name"],
                "email": user["email"],
                "wallet_balance": user["wallet_balance"]
            }
        })
    finally:
        db.close()


@auth_bp.route("/vendor/login", methods=["POST"])
def vendor_login():
    data  = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    pw    = data.get("password") or ""

    if not email or not pw:
        return jsonify({"error": "Email and password required"}), 400

    db = get_connection(current_app.config["DB_PATH"])
    try:
        vendor = db.execute(
            "SELECT id, name, email, password_hash, business_name FROM vendors WHERE email=?",
            (email,)
        ).fetchone()
        if not vendor or not check_password(pw, vendor["password_hash"]):
            return jsonify({"error": "Invalid vendor credentials"}), 401

        token = generate_token(vendor["id"], role="vendor")
        return jsonify({
            "token": token,
            "vendor": {
                "id": vendor["id"], "name": vendor["name"],
                "email": vendor["email"], "business_name": vendor["business_name"]
            }
        })
    finally:
        db.close()


@auth_bp.route("/logout", methods=["POST"])
def logout():
    # JWT is stateless — client discards the token
    return jsonify({"message": "Logged out successfully"})


@auth_bp.route("/me", methods=["GET"])
@require_auth
def me(current_user_id):
    db = get_connection(current_app.config["DB_PATH"])
    try:
        user = db.execute(
            "SELECT id, name, email, wallet_balance, created_at FROM users WHERE id=?",
            (current_user_id,)
        ).fetchone()
        if not user:
            return jsonify({"error": "User not found"}), 404
        cart_count = db.execute(
            "SELECT COUNT(*) FROM cart WHERE user_id=?", (current_user_id,)
        ).fetchone()[0]
        return jsonify({
            "id": user["id"], "name": user["name"], "email": user["email"],
            "wallet_balance": user["wallet_balance"],
            "created_at": user["created_at"],
            "cart_count": cart_count
        })
    finally:
        db.close()
