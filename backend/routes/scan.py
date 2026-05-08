"""
Trash2Cash — Scan Routes
POST /api/scan   Accept image + classification result, save to DB, return JSON
"""
import os, uuid
from flask import Blueprint, request, jsonify, current_app
from database.db import get_connection
from utils.auth_helpers import require_auth, allowed_file

scan_bp = Blueprint("scan", __name__)

# ── Waste pricing map ──────────────────────────────────────────────────────────
CATEGORY_PRICES = {
    "Plastic":         5,
    "Glass":           3,
    "Paper":           2,
    "Metal":          10,
    "E-Waste":        15,
    "Non-recyclable":  0,
}

RECYCLABLE_CATEGORIES = {"Plastic", "Glass", "Paper", "Metal", "E-Waste"}


@scan_bp.route("/scan", methods=["POST"])
@require_auth
def scan_item(current_user_id):
    """
    Expects multipart/form-data OR JSON:
      - image (file, optional)
      - item_name (str)
      - category  (str)
      - confidence (float 0-100)
    Returns detection result and saves to scanned_items table.
    """
    # ── Parse inputs ────────────────────────────────────────────────────
    if request.content_type and "multipart" in request.content_type:
        item_name  = request.form.get("item_name", "Unknown Item")
        category   = request.form.get("category", "Non-recyclable")
        confidence = float(request.form.get("confidence", 50))
    else:
        data       = request.get_json(silent=True) or {}
        item_name  = data.get("item_name", "Unknown Item")
        category   = data.get("category", "Non-recyclable")
        confidence = float(data.get("confidence", 50))

    # ── Validate category ────────────────────────────────────────────────
    if category not in CATEGORY_PRICES:
        category = "Non-recyclable"

    price      = CATEGORY_PRICES[category]
    recyclable = category in RECYCLABLE_CATEGORIES
    image_path = None

    # ── Handle image upload (optional) ───────────────────────────────────
    if "image" in request.files:
        file = request.files["image"]
        if file and file.filename and allowed_file(
            file.filename, current_app.config["ALLOWED_EXTENSIONS"]
        ):
            ext       = file.filename.rsplit(".", 1)[1].lower()
            filename  = f"{uuid.uuid4().hex}.{ext}"
            save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
            os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
            file.save(save_path)
            image_path = f"uploads/{filename}"

    # ── Save to DB ───────────────────────────────────────────────────────
    db = get_connection(current_app.config["DB_PATH"])
    try:
        cur = db.execute(
            """INSERT INTO scanned_items
               (user_id, item_name, category, recyclable, confidence, price, image_path)
               VALUES (?,?,?,?,?,?,?)""",
            (current_user_id, item_name, category,
             1 if recyclable else 0, confidence, price, image_path),
        )
        db.commit()
        item_id = cur.lastrowid
    finally:
        db.close()

    return jsonify({
        "id":         item_id,
        "itemName":   item_name,
        "category":   category,
        "recyclable": recyclable,
        "confidence": round(confidence, 1),
        "price":      price,
        "image_path": image_path,
        "message":    f"Detected {item_name} — ₹{price} added to scan history"
    }), 201
