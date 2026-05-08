"""
Trash2Cash — Application Configuration
All settings loaded from .env with sensible defaults.
"""
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # ── Security ─────────────────────────────────────────────────────────
    SECRET_KEY = os.getenv('SECRET_KEY', 'trash2cash_dev_secret_2025')
    JWT_EXPIRY_HOURS = int(os.getenv('JWT_EXPIRY_HOURS', 24))

    # ── Database ─────────────────────────────────────────────────────────
    _base = os.path.dirname(__file__)
    DB_PATH = os.getenv('DB_PATH', os.path.join(_base, 'database', 'trash2cash.db'))

    # ── File Uploads ─────────────────────────────────────────────────────
    UPLOAD_FOLDER = os.getenv(
        'UPLOAD_FOLDER', os.path.join(_base, 'uploads')
    )
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_MB', 16)) * 1024 * 1024
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

    # ── Waste Pricing (₹ per scanned item) ───────────────────────────────
    WASTE_PRICES = {
        'Plastic':        5,
        'Glass':          3,
        'Paper':          2,
        'Metal':         10,
        'E-Waste':       15,
        'Non-recyclable': 0,
    }
