"""
Trash2Cash — Cart Routes
GET    /api/cart        List user's cart items (with weight, qty, pickup info)
POST   /api/cart        Add item to cart (accepts waste details form payload)
DELETE /api/cart/<id>   Remove specific item
DELETE /api/cart        Clear entire cart

Dynamic Pricing:
  total_price = base_price + (weight * price_per_kg)
"""
from flask import Blueprint, request, jsonify, current_app
from database.db import get_connection, PRICE_PER_KG
from utils.auth_helpers import require_auth

cart_bp = Blueprint("cart", __name__)


def _compute_total_price(base_price: float, weight: float, price_per_kg: float) -> float:
    """Compute total item value: base + weight-based premium."""
    return round(base_price + (weight * price_per_kg), 2)


@cart_bp.route("/cart", methods=["GET"])
@require_auth
def get_cart(current_user_id):
    db = get_connection(current_app.config["DB_PATH"])
    try:
        rows = db.execute(
            "SELECT * FROM cart WHERE user_id=? ORDER BY added_at DESC",
            (current_user_id,)
        ).fetchall()
        items = []
        for r in rows:
            item = dict(r)
            # Recompute live total price for display
            item["total_price"] = _compute_total_price(
                item.get("price", 0),
                item.get("weight", 0),
                item.get("price_per_kg", 0),
            )
            # Attach price_per_kg label for UI
            item["price_per_kg_label"] = PRICE_PER_KG.get(item.get("category", ""), 0)
            items.append(item)

        total         = sum(i["total_price"] for i in items)
        total_weight  = sum(i.get("weight", 0) for i in items)
        return jsonify({
            "items":        items,
            "total":        round(total, 2),
            "total_weight": round(total_weight, 2),
            "count":        len(items),
        })
    finally:
        db.close()


@cart_bp.route("/cart", methods=["POST"])
@require_auth
def add_to_cart(current_user_id):
    data = request.get_json(silent=True) or {}

    # ── Core AI detection fields ─────────────────────────────────────────
    item_name  = (data.get("item_name")  or "").strip()
    category   = (data.get("category")   or "Non-recyclable").strip()
    recyclable = int(data.get("recyclable", 1))
    confidence = float(data.get("confidence", 0))
    image_path = data.get("image_path")

    # ── Waste details form fields ────────────────────────────────────────
    weight      = float(data.get("weight",   0))
    quantity    = int(data.get("quantity",   1))
    pickup_date = (data.get("pickup_date") or "").strip()
    pickup_time = (data.get("pickup_time") or "").strip()
    address     = (data.get("address")    or "").strip()
    landmark    = (data.get("landmark")   or "").strip()
    notes       = (data.get("notes")      or "").strip()

    # ── Dynamic pricing ───────────────────────────────────────────────────
    # price_per_kg: use from request (allow override) or look up from map
    price_per_kg = float(data.get("price_per_kg", PRICE_PER_KG.get(category, 0)))
    base_price   = float(data.get("price", 0))
    total_price  = _compute_total_price(base_price, weight, price_per_kg)

    if not item_name:
        return jsonify({"error": "item_name is required"}), 400
    if weight < 0:
        return jsonify({"error": "weight must be 0 or positive"}), 400
    if quantity < 1:
        return jsonify({"error": "quantity must be at least 1"}), 400

    db = get_connection(current_app.config["DB_PATH"])
    try:
        cur = db.execute(
            """INSERT INTO cart
               (user_id, item_name, category, price, price_per_kg,
                weight, quantity, recyclable, confidence, image_path,
                pickup_date, pickup_time, address, landmark, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (current_user_id, item_name, category, total_price, price_per_kg,
             weight, quantity, recyclable, confidence, image_path,
             pickup_date, pickup_time, address, landmark, notes),
        )
        db.commit()

        # Compute updated cart totals
        rows = db.execute(
            "SELECT price, weight FROM cart WHERE user_id=?",
            (current_user_id,)
        ).fetchall()
        cart_total  = round(sum(r["price"] for r in rows), 2)
        cart_weight = round(sum(r["weight"] or 0 for r in rows), 2)

        return jsonify({
            "id":           cur.lastrowid,
            "message":      f"✅ {item_name} added to cart",
            "total_price":  total_price,
            "price_per_kg": price_per_kg,
            "cart_total":   cart_total,
            "cart_weight":  cart_weight,
            "cart_count":   len(rows),
        }), 201
    finally:
        db.close()


@cart_bp.route("/cart/<int:item_id>", methods=["DELETE"])
@require_auth
def remove_from_cart(item_id, current_user_id):
    db = get_connection(current_app.config["DB_PATH"])
    try:
        row = db.execute(
            "SELECT id FROM cart WHERE id=? AND user_id=?",
            (item_id, current_user_id)
        ).fetchone()
        if not row:
            return jsonify({"error": "Item not found in your cart"}), 404
        db.execute("DELETE FROM cart WHERE id=?", (item_id,))
        db.commit()
        return jsonify({"message": "Item removed from cart"})
    finally:
        db.close()


@cart_bp.route("/cart", methods=["DELETE"])
@require_auth
def clear_cart(current_user_id):
    db = get_connection(current_app.config["DB_PATH"])
    try:
        db.execute("DELETE FROM cart WHERE user_id=?", (current_user_id,))
        db.commit()
        return jsonify({"message": "Cart cleared"})
    finally:
        db.close()
