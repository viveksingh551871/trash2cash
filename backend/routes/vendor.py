"""
Trash2Cash — Vendor Routes
GET   /api/vendor/pickups         List all open/assigned pickups (vendor auth)
PATCH /api/vendor/pickups/<id>    Accept, reject, complete, or start a pickup
GET   /api/vendor/profile         Vendor profile + stats

Enhancements:
  - Returns total_weight, landmark, pickup_date, pickup_time per pickup
  - Returns material breakdown (category counts) per pickup via cart snapshot
  - Priority field visible for logistics routing
"""
from flask import Blueprint, request, jsonify, current_app
from database.db import get_connection
from utils.auth_helpers import require_vendor

vendor_bp = Blueprint("vendor", __name__)

VALID_STATUSES = ("accepted", "rejected", "completed", "in_progress")


@vendor_bp.route("/vendor/pickups", methods=["GET"])
@require_vendor
def vendor_pickups(current_vendor_id):
    """Return all pickups visible to this vendor, with full logistics detail."""
    db = get_connection(current_app.config["DB_PATH"])
    try:
        rows = db.execute(
            """SELECT p.*,
                      u.name  AS user_name,
                      u.email AS user_email
               FROM pickups p
               JOIN users u ON p.user_id = u.id
               WHERE p.status IN ('pending','accepted','in_progress')
                  OR p.vendor_id = ?
               ORDER BY
                 CASE p.priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                 p.created_at DESC""",
            (current_vendor_id,)
        ).fetchall()

        pickups = [dict(r) for r in rows]

        # Compute totals for KPI response header
        total_weight_pending = sum(
            p.get("total_weight", 0) or 0
            for p in pickups if p.get("status") == "pending"
        )

        return jsonify({
            "pickups":              pickups,
            "total_weight_pending": round(total_weight_pending, 2),
        })
    finally:
        db.close()


@vendor_bp.route("/vendor/pickups/<int:pickup_id>", methods=["PATCH"])
@require_vendor
def update_vendor_pickup(pickup_id, current_vendor_id):
    data   = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip()

    if status not in VALID_STATUSES:
        return jsonify({"error": f"status must be one of {VALID_STATUSES}"}), 400

    db = get_connection(current_app.config["DB_PATH"])
    try:
        row = db.execute(
            "SELECT id, status, vendor_id FROM pickups WHERE id=?", (pickup_id,)
        ).fetchone()
        if not row:
            return jsonify({"error": "Pickup not found"}), 404

        # Prevent double-acceptance by another vendor
        if row["vendor_id"] and row["vendor_id"] != current_vendor_id and status == "accepted":
            return jsonify({"error": "This pickup was already accepted by another vendor"}), 409

        db.execute(
            "UPDATE pickups SET status=?, vendor_id=? WHERE id=?",
            (status, current_vendor_id, pickup_id),
        )
        db.commit()
        return jsonify({"message": f"Pickup #{pickup_id} marked as {status}"})
    finally:
        db.close()


@vendor_bp.route("/vendor/profile", methods=["GET"])
@require_vendor
def vendor_profile(current_vendor_id):
    db = get_connection(current_app.config["DB_PATH"])
    try:
        v = db.execute(
            "SELECT id, name, email, business_name, is_active FROM vendors WHERE id=?",
            (current_vendor_id,)
        ).fetchone()
        if not v:
            return jsonify({"error": "Vendor not found"}), 404

        completed = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(total_amount),0), COALESCE(SUM(total_weight),0) "
            "FROM pickups WHERE vendor_id=? AND status='completed'",
            (current_vendor_id,)
        ).fetchone()

        pending_weight = db.execute(
            "SELECT COALESCE(SUM(total_weight),0) FROM pickups WHERE status='pending'",
        ).fetchone()[0]

        return jsonify({
            **dict(v),
            "completed_pickups":  completed[0],
            "total_revenue":      round(completed[1], 2),
            "total_weight_kg":    round(completed[2], 2),
            "pending_weight_kg":  round(pending_weight, 2),
        })
    finally:
        db.close()
