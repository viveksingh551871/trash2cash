"""
Trash2Cash — Flask Application Entry Point
==========================================
Run:  python app.py
API:  http://localhost:5000/api/...
"""
import os
from pathlib import Path
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from config import Config
from database.db import init_db
from routes.auth   import auth_bp
from routes.scan   import scan_bp
from routes.cart   import cart_bp
from routes.pickup import pickup_bp
from routes.vendor import vendor_bp
from routes.wallet import wallet_bp


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    # ── CORS: allow requests from file:// (null origin) and localhost ────
    CORS(app, resources={r"/api/*": {"origins": "*"}}, supports_credentials=False)

    # ── Ensure uploads directory exists ─────────────────────────────────
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ── Bootstrap database ───────────────────────────────────────────────
    init_db(app.config["DB_PATH"])

    # ── Register blueprints ──────────────────────────────────────────────
    for bp in (auth_bp, scan_bp, cart_bp, pickup_bp, vendor_bp, wallet_bp):
        app.register_blueprint(bp, url_prefix="/api")

    # ── Health check ─────────────────────────────────────────────────────
    @app.route("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "Trash2Cash API v1.0"})

    # ── Global error handlers ────────────────────────────────────────────
    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Endpoint not found"}), 404

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"error": "File too large. Maximum 16 MB allowed."}), 413

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Internal server error", "detail": str(e)}), 500

    # ── Serve frontend static files from project root ────────────────────
    FRONTEND_DIR = Path(__file__).parent.parent.resolve()

    @app.route("/")
    def index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.route("/<path:filename>")
    def frontend(filename):
        # Prevent serving backend Python source
        if filename.startswith("backend/"):
            return jsonify({"error": "Forbidden"}), 403
        return send_from_directory(FRONTEND_DIR, filename)

    return app


if __name__ == "__main__":
    app = create_app()
    print("\n[OK] Trash2Cash API -> http://localhost:5000")
    print("[OK] Health check  -> http://localhost:5000/api/health\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
