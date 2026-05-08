"""
Trash2Cash — Wallet Routes
GET  /api/wallet           Balance + transaction history
POST /api/wallet/withdraw  Request a withdrawal (marks debit)
"""
from flask import Blueprint, request, jsonify, current_app
from database.db import get_connection
from utils.auth_helpers import require_auth

wallet_bp = Blueprint("wallet", __name__)


@wallet_bp.route("/wallet", methods=["GET"])
@require_auth
def get_wallet(current_user_id):
    db = get_connection(current_app.config["DB_PATH"])
    try:
        user = db.execute(
            "SELECT wallet_balance FROM users WHERE id=?", (current_user_id,)
        ).fetchone()
        if not user:
            return jsonify({"error": "User not found"}), 404

        txs = db.execute(
            """SELECT id, amount, type, description, created_at
               FROM wallet_transactions
               WHERE user_id=?
               ORDER BY created_at DESC
               LIMIT 50""",
            (current_user_id,)
        ).fetchall()

        total_earned  = sum(t["amount"] for t in txs if t["type"] == "credit")
        total_debited = sum(t["amount"] for t in txs if t["type"] == "debit")

        return jsonify({
            "balance":       round(user["wallet_balance"], 2),
            "total_earned":  round(total_earned, 2),
            "total_debited": round(total_debited, 2),
            "transactions":  [dict(t) for t in txs]
        })
    finally:
        db.close()


@wallet_bp.route("/wallet/withdraw", methods=["POST"])
@require_auth
def withdraw(current_user_id):
    data   = request.get_json(silent=True) or {}
    amount = float(data.get("amount", 0))
    method = (data.get("method") or "UPI").strip()

    if amount <= 0:
        return jsonify({"error": "Withdrawal amount must be greater than 0"}), 400

    db = get_connection(current_app.config["DB_PATH"])
    try:
        user = db.execute(
            "SELECT wallet_balance FROM users WHERE id=?", (current_user_id,)
        ).fetchone()
        if not user or user["wallet_balance"] < amount:
            return jsonify({"error": "Insufficient wallet balance"}), 400

        db.execute(
            "UPDATE users SET wallet_balance = wallet_balance - ? WHERE id=?",
            (amount, current_user_id),
        )
        db.execute(
            """INSERT INTO wallet_transactions (user_id, amount, type, description)
               VALUES (?,?,?,?)""",
            (current_user_id, amount, "debit", f"Withdrawal via {method}"),
        )
        db.commit()
        new_balance = user["wallet_balance"] - amount
        return jsonify({
            "message":     f"✅ ₹{amount:.2f} withdrawal initiated via {method}",
            "new_balance": round(new_balance, 2)
        })
    finally:
        db.close()
