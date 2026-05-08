"""
Trash2Cash — Database Layer
Handles SQLite connection, schema initialization, safe migrations, and demo seeding.

Migration Strategy:
  - All new columns use ALTER TABLE ... ADD COLUMN (idempotent: errors are caught)
  - A backup of the existing DB is created before any migration runs
  - No data loss on existing databases
"""
import sys
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import sqlite3, os, shutil, bcrypt
from datetime import datetime

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    email           TEXT    UNIQUE NOT NULL,
    password_hash   TEXT    NOT NULL,
    wallet_balance  REAL    DEFAULT 0.0,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vendors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    email           TEXT    UNIQUE NOT NULL,
    password_hash   TEXT    NOT NULL,
    business_name   TEXT    NOT NULL,
    is_active       INTEGER DEFAULT 1,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS scanned_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    item_name   TEXT    NOT NULL,
    category    TEXT    NOT NULL,
    recyclable  INTEGER DEFAULT 1,
    confidence  REAL    NOT NULL,
    price       REAL    NOT NULL,
    image_path  TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cart (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    item_name       TEXT    NOT NULL,
    category        TEXT    NOT NULL,
    price           REAL    NOT NULL,
    price_per_kg    REAL    DEFAULT 0.0,
    weight          REAL    DEFAULT 0.0,
    quantity        INTEGER DEFAULT 1,
    recyclable      INTEGER DEFAULT 1,
    confidence      REAL    DEFAULT 0.0,
    image_path      TEXT,
    pickup_date     TEXT,
    pickup_time     TEXT,
    address         TEXT,
    landmark        TEXT,
    notes           TEXT,
    added_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS pickups (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    vendor_id       INTEGER,
    address         TEXT    NOT NULL,
    landmark        TEXT,
    pickup_date     TEXT    NOT NULL,
    pickup_time     TEXT    NOT NULL,
    scheduled_at    TEXT,
    status          TEXT    DEFAULT 'pending',
    total_amount    REAL    DEFAULT 0.0,
    total_weight    REAL    DEFAULT 0.0,
    items_count     INTEGER DEFAULT 0,
    notes           TEXT,
    priority        TEXT    DEFAULT 'normal',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)   REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (vendor_id) REFERENCES vendors(id)
);

CREATE TABLE IF NOT EXISTS wallet_transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    amount      REAL    NOT NULL,
    type        TEXT    NOT NULL CHECK(type IN ('credit','debit')),
    description TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
"""

# ── Price-per-kg reference map (used by routes for dynamic pricing) ──────────
PRICE_PER_KG = {
    'Plastic':        8.0,
    'Glass':          4.0,
    'Paper':          3.0,
    'Cardboard':      2.5,
    'Metal':         15.0,
    'E-Waste':       25.0,
    'Battery Waste': 12.0,
    'Food Waste':     0.0,
    'Non-recyclable': 0.0,
}

# ── New columns to add via safe migrations ───────────────────────────────────
# Format: (table, column, column_definition)
MIGRATION_COLUMNS = [
    # cart table
    ("cart", "price_per_kg", "REAL DEFAULT 0.0"),
    ("cart", "weight",       "REAL DEFAULT 0.0"),
    ("cart", "quantity",     "INTEGER DEFAULT 1"),
    ("cart", "recyclable",   "INTEGER DEFAULT 1"),
    ("cart", "pickup_date",  "TEXT"),
    ("cart", "pickup_time",  "TEXT"),
    ("cart", "address",      "TEXT"),
    ("cart", "landmark",     "TEXT"),
    ("cart", "notes",        "TEXT"),
    # pickups table
    ("pickups", "landmark",     "TEXT"),
    ("pickups", "pickup_date",  "TEXT"),
    ("pickups", "pickup_time",  "TEXT"),
    ("pickups", "total_weight", "REAL DEFAULT 0.0"),
    ("pickups", "priority",     "TEXT DEFAULT 'normal'"),
]


def _backup_db(db_path: str):
    """Create a timestamped backup of the existing database before any migration."""
    if not os.path.exists(db_path):
        return
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = f"{db_path}.backup_{ts}"
    shutil.copy2(db_path, backup_path)
    print(f"  [backup] DB backed up → {os.path.basename(backup_path)}")


def _run_migrations(conn: sqlite3.Connection):
    """Idempotent: add new columns to existing tables without data loss."""
    for table, column, definition in MIGRATION_COLUMNS:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            print(f"  [migrate] +{table}.{column}")
        except sqlite3.OperationalError:
            pass   # Column already exists — safe to ignore
    conn.commit()


def get_connection(db_path: str) -> sqlite3.Connection:
    """Return a configured SQLite connection with Row factory."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(db_path: str):
    """Create tables, run safe migrations, and insert seed data."""
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    _backup_db(db_path)
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
        _run_migrations(conn)
        _seed(conn)
        conn.commit()
        print("[OK] Database ready")
    finally:
        conn.close()


def _seed(conn: sqlite3.Connection):
    """Insert demo users and vendors if tables are empty."""
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        pw = bcrypt.hashpw(b"demo1234", bcrypt.gensalt()).decode()
        conn.execute(
            "INSERT INTO users (name, email, password_hash, wallet_balance) VALUES (?,?,?,?)",
            ("Demo User", "demo@trash2cash.com", pw, 250.0),
        )
        conn.execute(
            "INSERT INTO wallet_transactions (user_id, amount, type, description) VALUES (1, 250.0, 'credit', 'Welcome bonus')"
        )
        print("  [+] Demo user -> demo@trash2cash.com / demo1234")

    if conn.execute("SELECT COUNT(*) FROM vendors").fetchone()[0] == 0:
        pw1 = bcrypt.hashpw(b"vendor123", bcrypt.gensalt()).decode()
        pw2 = bcrypt.hashpw(b"vendor123", bcrypt.gensalt()).decode()
        conn.execute(
            "INSERT INTO vendors (name, email, password_hash, business_name) VALUES (?,?,?,?)",
            ("Rahul Kumar", "greencycle@vendor.com", pw1, "GreenCycle Hub"),
        )
        conn.execute(
            "INSERT INTO vendors (name, email, password_hash, business_name) VALUES (?,?,?,?)",
            ("Priya Singh", "ecopickup@vendor.com", pw2, "EcoPickup Delhi"),
        )
        print("  [+] Demo vendors created (password: vendor123)")
