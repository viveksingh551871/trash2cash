"""
Trash2Cash — Pickup Routes
POST  /api/pickup        Request a pickup (from cart items)
GET   /api/pickup        List user's pickups
PATCH /api/pickup/<id>   Update pickup status (user cancel)

Enhancements:
  - Accepts separate pickup_date + pickup_time fields
  - Stores total_weight, landmark, priority from cart items
  - Computes priority based on total weight (>10kg = high)
  - scheduled_at is derived from pickup_date + pickup_time for compatibility
"""
from flask import Blueprint, request, jsonify, current_app
from database.db import get_connection
from utils.auth_helpers import require_auth

pickup_bp = Blueprint("pickup", __name__)


def _determine_priority(total_weight: float) -> str:
    """Weight-based pickup priority for vendor routing."""
    if total_weight >= 15:
        return "high"
    if total_weight >= 5:
        return "normal"
    return "low"


@pickup_bp.route("/pickup", methods=["POST"])
@require_auth
def request_pickup(current_user_id):
    data = request.get_json(silent=True) or {}

    # Support both legacy scheduled_at and new split date/time
    address     = (data.get("address")     or "").strip()
    landmark    = (data.get("landmark")    or "").strip()
    pickup_date = (data.get("pickup_date") or "").strip()
    pickup_time = (data.get("pickup_time") or "").strip()
    notes       = (data.get("notes")       or "").strip()

    # Legacy field support (cart.html still sends this as fallback)
    sched = (data.get("scheduled_at") or "").strip()

    # Resolve pickup_date / pickup_time from legacy scheduled_at if needed
    if sched and not pickup_date:
        parts = sched.split("T")
        pickup_date = parts[0]
        pickup_time = parts[1][:5] if len(parts) > 1 else "09:00"

    if not address:
        return jsonify({"error": "address is required"}), 400
    if not pickup_date or not pickup_time:
        return jsonify({"error": "pickup_date and pickup_time are required"}), 400

    scheduled_at = f"{pickup_date}T{pickup_time}"

    db = get_connection(current_app.config["DB_PATH"])
    try:
        # Pull everything from the user's current cart
        cart_rows = db.execute(
            """SELECT item_name, category, price, weight, quantity,
                      price_per_kg, address, landmark, notes
               FROM cart WHERE user_id=?""",
            (current_user_id,)
        ).fetchall()

        if not cart_rows:
            return jsonify({"error": "Your cart is empty"}), 400

        total_amount  = sum(r["price"] for r in cart_rows)
        total_weight  = sum((r["weight"] or 0) for r in cart_rows)
        items_count   = len(cart_rows)

        # Use address from form or fall back to first item's stored address
        if not address:
            address = cart_rows[0]["address"] or ""

        priority = _determine_priority(total_weight)

        cur = db.execute(
            """INSERT INTO pickups
               (user_id, address, landmark, pickup_date, pickup_time,
                scheduled_at, total_amount, total_weight, items_count,
                notes, priority)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (current_user_id, address, landmark or (cart_rows[0]["landmark"] or ""),
             pickup_date, pickup_time, scheduled_at,
             round(total_amount, 2), round(total_weight, 2),
             items_count, notes, priority),
        )
        pickup_id = cur.lastrowid

        # Credit wallet + record transaction
        db.execute(
            "UPDATE users SET wallet_balance = wallet_balance + ? WHERE id=?",
            (round(total_amount, 2), current_user_id),
        )
        db.execute(
            """INSERT INTO wallet_transactions (user_id, amount, type, description)
               VALUES (?,?,?,?)""",
            (current_user_id, round(total_amount, 2), "credit",
             f"Pickup #{pickup_id} — {items_count} items · {round(total_weight,1)} kg"),
        )

        # Clear cart after pickup confirmed
        db.execute("DELETE FROM cart WHERE user_id=?", (current_user_id,))
        db.commit()

        return jsonify({
            "id":           pickup_id,
            "total_amount": round(total_amount, 2),
            "total_weight": round(total_weight, 2),
            "items_count":  items_count,
            "priority":     priority,
            "status":       "pending",
            "pickup_date":  pickup_date,
            "pickup_time":  pickup_time,
            "message":      (
                f"✅ Pickup scheduled for {pickup_date} at {pickup_time}! "
                f"₹{round(total_amount,2)} will be credited on completion."
            ),
        }), 201
    finally:
        db.close()


@pickup_bp.route("/pickup", methods=["GET"])
@require_auth
def list_pickups(current_user_id):
    db = get_connection(current_app.config["DB_PATH"])
    try:
        rows = db.execute(
            """SELECT p.*, v.business_name AS vendor_name
               FROM pickups p
               LEFT JOIN vendors v ON p.vendor_id = v.id
               WHERE p.user_id=?
               ORDER BY p.created_at DESC""",
            (current_user_id,)
        ).fetchall()
        return jsonify({"pickups": [dict(r) for r in rows]})
    finally:
        db.close()


@pickup_bp.route("/pickup/<int:pickup_id>", methods=["PATCH"])
@require_auth
def update_pickup(pickup_id, current_user_id):
    data   = request.get_json(silent=True) or {}
    status = data.get("status", "")
    if status not in ("cancelled",):
        return jsonify({"error": "Users can only cancel pickups"}), 400

    db = get_connection(current_app.config["DB_PATH"])
    try:
        row = db.execute(
            "SELECT id, status FROM pickups WHERE id=? AND user_id=?",
            (pickup_id, current_user_id)
        ).fetchone()
        if not row:
            return jsonify({"error": "Pickup not found"}), 404
        if row["status"] != "pending":
            return jsonify({"error": "Only pending pickups can be cancelled"}), 400
        db.execute("UPDATE pickups SET status=? WHERE id=?", (status, pickup_id))
        db.commit()
        return jsonify({"message": "Pickup cancelled"})
    finally:
        db.close()
