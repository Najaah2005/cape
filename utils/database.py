"""
utils/database.py
-----------------
SQLite database layer for Relief Valve.

Tables:
  - users          : admin & customer accounts (hashed passwords)
  - customers      : profile & contact info
  - tickets        : every ticket transaction (boarding, drop, fare, vehicle)
  - drivers        : registered driver fleet
  - rides          : private ride bookings (car / auto / bike)
  - spikes         : demand-spike event log
  - system_config  : key-value config store
"""

import sqlite3
import hashlib
import os
import random
from datetime import datetime
from pathlib import Path

def get_previous_stop_occupancy(current_stop_name, bus_id):
    """Calculate occupancy from the stop immediately preceding the current one in the route sequence."""
    from utils.state import BUS_STOPS
    order_map = {s["name"]: s["order"] for s in BUS_STOPS}
    if current_stop_name not in order_map:
        return 0, "Unknown"
    
    current_order = order_map[current_stop_name]
    prev_stops = [s["name"] for s in BUS_STOPS if s["order"] == current_order - 1]
    
    if not prev_stops:
        return 0, "Initial Stop"
    
    prev_stop = prev_stops[0]
    conn = get_conn()
    ticket = conn.execute("""
        SELECT current_occupancy, occupancy_level 
        FROM tickets 
        WHERE boarding_stop = ? AND bus_id = ? 
        ORDER BY timestamp DESC LIMIT 1
    """, (prev_stop, bus_id)).fetchone()
    conn.close()
    
    if ticket:
        return ticket["current_occupancy"], ticket["occupancy_level"]
    return 0, "No Previous Data"

def get_market_price_est(pickup, drop):
    """Mock a private ride market price for comparison (approx 3-5x the relief fare)."""
    # Simple logic: higher distance, higher diff
    return random.randint(150, 450) # Representative of Kanyakumari private rides

# ── DB file lives next to this script ───────────────────────────────────────
DB_PATH = Path(__file__).parent.parent / "relief_valve.db"


# ────────────────────────────────────────────────────────────────────────────
# Connection helper
# ────────────────────────────────────────────────────────────────────────────

def get_conn():
    """Return a SQLite connection with Row factory enabled."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


# ────────────────────────────────────────────────────────────────────────────
# Password hashing
# ────────────────────────────────────────────────────────────────────────────

def _hash_pw(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


# ────────────────────────────────────────────────────────────────────────────
# Schema creation
# ────────────────────────────────────────────────────────────────────────────

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    UNIQUE NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'customer',   -- 'admin' | 'customer' | 'driver'
    full_name     TEXT,
    phone         TEXT,
    email         TEXT,
    aadhaar       TEXT,
    gender        TEXT    DEFAULT 'Unspecified',  -- 'Male' | 'Female' | 'Other' | 'Unspecified'
    created_at    TEXT    DEFAULT (datetime('now','localtime')),
    is_active     INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS customers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER REFERENCES users(id),
    preferred_pickup TEXT,
    preferred_drop   TEXT,
    total_trips     INTEGER DEFAULT 0,
    total_spent     REAL    DEFAULT 0,
    loyalty_points  INTEGER DEFAULT 0,
    created_at      TEXT    DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS tickets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id       TEXT    UNIQUE NOT NULL,
    user_id         INTEGER REFERENCES users(id),
    bus_id          TEXT,
    route           TEXT,
    boarding_stop   TEXT    NOT NULL,
    drop_stop       TEXT    NOT NULL,
    passenger_count INTEGER DEFAULT 1,
    ticket_type     TEXT    DEFAULT 'Adult',   -- Adult | Student | Senior
    fare            REAL    NOT NULL,
    payment_mode    TEXT    DEFAULT 'Cash',    -- Cash | UPI | Card
    current_occupancy INTEGER,
    occupancy_level TEXT,
    timestamp       TEXT    DEFAULT (datetime('now','localtime')),
    status          TEXT    DEFAULT 'Active'   -- Active | Completed | Cancelled
);

CREATE TABLE IF NOT EXISTS drivers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER REFERENCES users(id),
    driver_id     TEXT    UNIQUE NOT NULL,
    name          TEXT    NOT NULL,
    phone         TEXT,
    vehicle_type  TEXT,                         -- Van | Car | Auto | Bike
    vehicle_plate TEXT,
    seats         INTEGER DEFAULT 4,
    rating        REAL    DEFAULT 4.0,
    tier          TEXT    DEFAULT 'Bronze',     -- Bronze | Silver | Gold
    aadhaar_verified INTEGER DEFAULT 0,
    is_online     INTEGER DEFAULT 0,
    lat           REAL,
    lon           REAL,
    total_rides   INTEGER DEFAULT 0,
    total_earnings REAL   DEFAULT 0,
    created_at    TEXT    DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS rides (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ride_id        TEXT    UNIQUE NOT NULL,
    user_id        INTEGER REFERENCES users(id),
    driver_id      TEXT    REFERENCES drivers(driver_id),
    vehicle_type   TEXT,
    pickup_location TEXT   NOT NULL,
    drop_location   TEXT   NOT NULL,
    pickup_lat     REAL,
    pickup_lon     REAL,
    drop_lat       REAL,
    drop_lon       REAL,
    distance_km    REAL,
    fare           REAL,
    payment_mode   TEXT    DEFAULT 'Cash',
    status         TEXT    DEFAULT 'Requested',  -- Requested | Accepted | In Progress | Completed | Cancelled
    passenger_count INTEGER DEFAULT 1,
    booked_at      TEXT    DEFAULT (datetime('now','localtime')),
    completed_at   TEXT,
    rating         INTEGER,
    driver_rating  INTEGER
);

CREATE TABLE IF NOT EXISTS spikes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    stop_name   TEXT    NOT NULL,
    reports     INTEGER DEFAULT 0,
    full_prob   REAL    DEFAULT 0.5,
    status      TEXT    DEFAULT 'ACTIVE',        -- ACTIVE | DISPATCHED | RESOLVED
    lat         REAL,
    lon         REAL,
    triggered_at TEXT   DEFAULT (datetime('now','localtime')),
    resolved_at  TEXT
);

CREATE TABLE IF NOT EXISTS system_config (
    key         TEXT PRIMARY KEY,
    value       TEXT,
    description TEXT,
    updated_at  TEXT DEFAULT (datetime('now','localtime'))
);
"""


def init_db():
    """Create all tables and seed default data if this is a first run."""
    conn = get_conn()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    _seed_defaults(conn)
    conn.close()


def _seed_defaults(conn):
    """Insert default admin, sample customers, drivers, tickets, and config."""

    # ── Default admin user ───────────────────────────────────────────────────
    exists = conn.execute("SELECT 1 FROM users WHERE username='admin'").fetchone()
    if not exists:
        conn.execute("""
            INSERT INTO users (username, password_hash, role, full_name, phone, email, gender)
            VALUES (?, ?, 'admin', 'System Administrator', '98765-00000', 'admin@reliefvalve.in', 'Other')
        """, ("admin", _hash_pw("admin123")))

    # ── Sample customers ─────────────────────────────────────────────────────
    sample_users = [
        ("priya_k",   "pass123", "customer", "Priya Krishnan",    "94561-21345", "priya@example.com", "Female"),
        ("rajan_s",   "pass123", "customer", "Rajan Selvam",      "87432-56789", "rajan@example.com", "Male"),
        ("meena_a",   "pass123", "customer", "Meena Annamalai",   "76543-98765", "meena@example.com", "Female"),
        ("suresh_p",  "pass123", "customer", "Suresh Pandian",    "65432-12345", "suresh@example.com", "Male"),
    ]
    for u in sample_users:
        ex = conn.execute("SELECT 1 FROM users WHERE username=?", (u[0],)).fetchone()
        if not ex:
            conn.execute("""
                INSERT INTO users (username, password_hash, role, full_name, phone, email, gender)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (u[0], _hash_pw(u[1]), u[2], u[3], u[4], u[5], u[6]))

    # ── Link customers table ─────────────────────────────────────────────────
    for row in conn.execute("SELECT id FROM users WHERE role='customer'").fetchall():
        ex = conn.execute("SELECT 1 FROM customers WHERE user_id=?", (row["id"],)).fetchone()
        if not ex:
            conn.execute("""
                INSERT INTO customers (user_id, preferred_pickup, preferred_drop,
                                       total_trips, total_spent, loyalty_points)
                VALUES (?, 'Vadasery', 'Kanyakumari Beach', ?, ?, ?)
            """, (row["id"],
                  __import__("random").randint(5, 50),
                  __import__("random").uniform(300, 4000).__round__(2),
                  __import__("random").randint(10, 200)))

    # ── Sample drivers ───────────────────────────────────────────────────────
    sample_drivers = [
        ("D001", "Rajan Kumar",    "98765-43210", "Van",  "TN74 AB1234", 7, 4.8, "Gold",   1, 1, 8.1950, 77.4317),
        ("D002", "Murugan S",      "87654-32109", "Van",  "TN74 CD5678", 6, 4.6, "Silver", 1, 1, 8.1817, 77.4342),
        ("D003", "Priya Lakshmi",  "76543-21098", "Auto", "TN74 EF9012", 3, 4.9, "Gold",   1, 1, 8.0823, 77.5432),
        ("D004", "Selvam P",       "65432-10987", "Van",  "TN74 GH3456", 8, 4.3, "Bronze", 1, 0, 8.3039, 77.2233),
        ("D005", "Kavitha R",      "54321-09876", "Car",  "TN74 IJ7890", 4, 4.7, "Silver", 1, 1, 8.2458, 77.3156),
        ("D006", "Anand M",        "43210-98765", "Bike", "TN74 KL2345", 1, 4.5, "Bronze", 0, 1, 8.1550, 77.4830),
    ]
    for d in sample_drivers:
        # Create user account for driver first
        uname = f"driver_{d[0].lower()}"
        ex_u = conn.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone()
        if not ex_u:
            cur = conn.execute("""
                INSERT INTO users (username, password_hash, role, full_name, phone, gender)
                VALUES (?, ?, 'driver', ?, ?, ?)
            """, (uname, _hash_pw("pass123"), d[1], d[2], 'Female' if "Priya" in d[1] or "Kavitha" in d[1] else 'Male'))
            uid = cur.lastrowid
        else:
            uid = ex_u["id"]

        ex = conn.execute("SELECT 1 FROM drivers WHERE driver_id=?", (d[0],)).fetchone()
        if not ex:
            conn.execute("""
                INSERT INTO drivers
                    (user_id, driver_id, name, phone, vehicle_type, vehicle_plate, seats,
                     rating, tier, aadhaar_verified, is_online, lat, lon,
                     total_rides, total_earnings)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (uid, *d, __import__("random").randint(20, 200),
                  __import__("random").uniform(2000, 15000).__round__(2)))

    # ── Sample tickets from ticket.csv data ──────────────────────────────────
    sample_tickets = [
        ("TXN001", 1, "BUS101", "Vadasery–Suchindram",    "Vadasery",      "Suchindram",    2, "Adult",   40,  "Cash", 10, "Low"),
        ("TXN002", 2, "BUS101", "Vadasery–Suchindram",    "Anna Stand",    "Suchindram",    1, "Student", 15,  "UPI",  11, "Low"),
        ("TXN003", 3, "BUS101", "Vadasery–Suchindram",    "Suchindram",    "Kanyakumari Beach", 3, "Adult",   60,  "Cash", 14, "Medium"),
        ("TXN004", 4, "BUS101", "Vadasery–Suchindram",    "Kanyakumari",   "Vadasery",      2, "Adult",   40,  "UPI",  16, "Medium"),
        ("TXN005", 1, "BUS101", "Vadasery–Suchindram",    "Marthandam",    "Vadasery",      1, "Senior",  10,  "Cash", 17, "High"),
        ("TXN006", 2, "BUS202", "Marthandam–Nagercoil",   "Marthandam",    "Thuckalay",     2, "Adult",   30,  "UPI",   8, "Low"),
        ("TXN007", 3, "BUS202", "Marthandam–Nagercoil",   "Colachel",      "Thuckalay",     4, "Student", 40,  "Cash", 12, "Medium"),
        ("TXN008", 4, "BUS202", "Marthandam–Nagercoil",   "Thuckalay",     "Nagercoil",     3, "Adult",   45,  "UPI",  15, "Medium"),
        ("TXN009", 1, "BUS303", "Nagercoil–Colachel",     "Nagercoil",     "Colachel",      1, "Adult",   25,  "Card",  6, "Low"),
        ("TXN010", 2, "BUS303", "Nagercoil–Colachel",     "Anna Stand",    "Colachel",      2, "Adult",   40,  "Cash",  8, "Low"),
        ("TXN011", 3, "BUS303", "Nagercoil–Colachel",     "Colachel",      "Vadasery",      3, "Student", 30,  "UPI",  11, "Medium"),
        ("TXN012", 1, "BUS404", "Kanyakumari–Nagercoil",  "Kanyakumari Beach", "Vadasery",  5, "Adult",   75,  "Cash", 20, "High"),
        ("TXN013", 2, "BUS404", "Kanyakumari–Nagercoil",  "Suchindram",    "Anna Stand",    2, "Student", 20,  "UPI",  22, "High"),
        ("TXN014", 3, "BUS404", "Kanyakumari–Nagercoil",  "Nagercoil",     "Vadasery",      4, "Adult",   60,  "Card", 26, "High"),
    ]
    for t in sample_tickets:
        ex = conn.execute("SELECT 1 FROM tickets WHERE ticket_id=?", (t[0],)).fetchone()
        if not ex:
            conn.execute("""
                INSERT INTO tickets
                    (ticket_id, user_id, bus_id, route, boarding_stop, drop_stop,
                     passenger_count, ticket_type, fare, payment_mode,
                     current_occupancy, occupancy_level, status)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'Completed')
            """, t)

    # ── Sample rides ─────────────────────────────────────────────────────────
    sample_rides = [
        ("R0001", 1, "D005", "🚗 Car",  "Nagercoil",   "Suchindram",
         8.1817, 77.4342, 8.1550, 77.4830, 8.4, 253, "UPI",       "Completed", 1, 5),
        ("R0002", 2, "D003", "🛺 Auto", "Kanyakumari", "Nagercoil",
         8.0823, 77.5432, 8.1817, 77.4342, 18.1, 294, "Cash",      "Completed", 1, 4),
        ("R0003", 3, "D006", "🛵 Bike", "Marthandam",  "Thuckalay",
         8.3039, 77.2233, 8.2458, 77.3156,  12.8,  144, "UPI",       "Completed", 1, 5),
    ]
    for r in sample_rides:
        ex = conn.execute("SELECT 1 FROM rides WHERE ride_id=?", (r[0],)).fetchone()
        if not ex:
            conn.execute("""
                INSERT INTO rides
                    (ride_id, user_id, driver_id, vehicle_type,
                     pickup_location, drop_location,
                     pickup_lat, pickup_lon, drop_lat, drop_lon,
                     distance_km, fare, payment_mode, status,
                     passenger_count, rating)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, r)

    # ── Default system config ────────────────────────────────────────────────
    default_cfg = [
        ("spike_threshold",       "5",    "No. of reports to trigger a spike"),
        ("spike_window_min",      "3",    "Time window for spike detection (min)"),
        ("dispatch_radius_km",    "2.0",  "Driver dispatch radius in km"),
        ("base_bus_fare",         "15",   "Base bus fare in ₹"),
        ("premium_multiplier",    "1.2",  "Convenience premium multiplier"),
        ("max_alert_latency_sec", "10",   "Max acceptable alert latency (sec)"),
        ("prewarm_threshold_pct", "75",   "Full-bus pre-warm threshold %"),
        ("alert_method",          "Both", "Alert method: Push / SMS / Both"),
    ]
    for key, val, desc in default_cfg:
        ex = conn.execute("SELECT 1 FROM system_config WHERE key=?", (key,)).fetchone()
        if not ex:
            conn.execute("""
                INSERT INTO system_config (key, value, description)
                VALUES (?, ?, ?)
            """, (key, val, desc))

    conn.commit()


# ────────────────────────────────────────────────────────────────────────────
# AUTH
# ────────────────────────────────────────────────────────────────────────────

def authenticate(username: str, password: str):
    """Return user row if credentials match, else None."""
    conn = get_conn()
    row = conn.execute("""
        SELECT * FROM users
        WHERE username = ? AND password_hash = ? AND is_active = 1
    """, (username, _hash_pw(password))).fetchone()
    conn.close()
    return dict(row) if row else None


def register_user(username, password, full_name, phone, email,
                  preferred_pickup="", preferred_drop="", role="customer",
                  gender="Unspecified", driver_id=None, vehicle_type=None, 
                  vehicle_plate=None, seats=4):
    """Register a new user. Returns (True, user_id) or (False, error_message)."""
    conn = get_conn()
    try:
        cur = conn.execute("""
            INSERT INTO users (username, password_hash, role, full_name, phone, email, gender)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (username, _hash_pw(password), role, full_name, phone, email, gender))
        user_id = cur.lastrowid
        
        if role == "customer":
            conn.execute("""
                INSERT INTO customers
                    (user_id, preferred_pickup, preferred_drop)
                VALUES (?, ?, ?)
            """, (user_id, preferred_pickup, preferred_drop))
        elif role == "driver":
            if not driver_id:
                # Generate a simple driver ID if not provided
                driver_id = f"D{user_id:03d}"
            conn.execute("""
                INSERT INTO drivers
                    (user_id, driver_id, name, phone, vehicle_type, vehicle_plate, seats)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, driver_id, full_name, phone, vehicle_type, vehicle_plate, seats))

        conn.commit()
        return True, user_id
    except sqlite3.IntegrityError:
        return False, "Username or Driver ID already exists."
    finally:
        conn.close()


def change_password(user_id: int, old_pw: str, new_pw: str):
    conn = get_conn()
    row = conn.execute(
        "SELECT 1 FROM users WHERE id=? AND password_hash=?",
        (user_id, _hash_pw(old_pw))
    ).fetchone()
    if not row:
        conn.close()
        return False, "Incorrect current password."
    conn.execute(
        "UPDATE users SET password_hash=? WHERE id=?",
        (_hash_pw(new_pw), user_id)
    )
    conn.commit()
    conn.close()
    return True, "Password updated."


# ────────────────────────────────────────────────────────────────────────────
# TICKETS
# ────────────────────────────────────────────────────────────────────────────

def add_ticket(ticket_id, user_id, bus_id, route, boarding, drop,
               pax_count, ticket_type, fare, payment, occupancy, occ_level):
    conn = get_conn()
    conn.execute("""
        INSERT INTO tickets
            (ticket_id, user_id, bus_id, route, boarding_stop, drop_stop,
             passenger_count, ticket_type, fare, payment_mode,
             current_occupancy, occupancy_level)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, (ticket_id, user_id, bus_id, route, boarding, drop,
          pax_count, ticket_type, fare, payment, occupancy, occ_level))
    conn.commit()
    conn.close()


def get_tickets(limit=200):
    conn = get_conn()
    rows = conn.execute("""
        SELECT t.*, u.full_name, u.username
        FROM tickets t
        LEFT JOIN users u ON t.user_id = u.id
        ORDER BY t.timestamp DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_tickets_by_user(user_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM tickets WHERE user_id=? ORDER BY timestamp DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ────────────────────────────────────────────────────────────────────────────
# RIDES
# ────────────────────────────────────────────────────────────────────────────

def add_ride(ride_id, user_id, driver_id, vehicle_type,
             pickup, drop, pickup_lat, pickup_lon, drop_lat, drop_lon,
             distance_km, fare, payment, pax_count=1):
    conn = get_conn()
    conn.execute("""
        INSERT INTO rides
            (ride_id, user_id, driver_id, vehicle_type,
             pickup_location, drop_location,
             pickup_lat, pickup_lon, drop_lat, drop_lon,
             distance_km, fare, payment_mode, passenger_count)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (ride_id, user_id, driver_id, vehicle_type,
          pickup, drop, pickup_lat, pickup_lon, drop_lat, drop_lon,
          distance_km, fare, payment, pax_count))
    conn.commit()
    conn.close()


def update_ride_status(ride_id, status, rating=None):
    conn = get_conn()
    if status == "Completed":
        conn.execute("""
            UPDATE rides SET status=?, completed_at=datetime('now','localtime'), rating=?
            WHERE ride_id=?
        """, (status, rating, ride_id))
    else:
        conn.execute("UPDATE rides SET status=? WHERE ride_id=?", (status, ride_id))
    conn.commit()
    conn.close()


def get_rides(limit=200):
    conn = get_conn()
    rows = conn.execute("""
        SELECT r.*, u.full_name, u.username
        FROM rides r
        LEFT JOIN users u ON r.user_id = u.id
        ORDER BY r.booked_at DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ────────────────────────────────────────────────────────────────────────────
# DRIVERS
# ────────────────────────────────────────────────────────────────────────────

def get_drivers():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM drivers ORDER BY tier DESC, rating DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_driver_by_user(user_id):
    """Return driver profile linked to user_id."""
    conn = get_conn()
    row = conn.execute("SELECT * FROM drivers WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_driver(driver_id, name, phone, vehicle_type, vehicle_plate,
               seats, aadhaar_verified, lat=8.1817, lon=77.4342):
    conn = get_conn()
    conn.execute("""
        INSERT INTO drivers
            (driver_id, name, phone, vehicle_type, vehicle_plate,
             seats, aadhaar_verified, lat, lon)
        VALUES (?,?,?,?,?,?,?,?,?)
    """, (driver_id, name, phone, vehicle_type, vehicle_plate,
          seats, aadhaar_verified, lat, lon))
    conn.commit()
    conn.close()


def toggle_driver_online(driver_id, is_online):
    conn = get_conn()
    conn.execute("UPDATE drivers SET is_online=? WHERE driver_id=?", (is_online, driver_id))
    conn.commit()
    conn.close()


# ────────────────────────────────────────────────────────────────────────────
# USERS / CUSTOMERS
# ────────────────────────────────────────────────────────────────────────────

def get_all_users():
    conn = get_conn()
    rows = conn.execute("""
        SELECT u.*, c.preferred_pickup, c.preferred_drop,
               c.total_trips, c.total_spent, c.loyalty_points
        FROM users u
        LEFT JOIN customers c ON c.user_id = u.id
        ORDER BY u.created_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_customer_prefs(user_id, preferred_pickup, preferred_drop):
    conn = get_conn()
    conn.execute("""
        UPDATE customers SET preferred_pickup=?, preferred_drop=?
        WHERE user_id=?
    """, (preferred_pickup, preferred_drop, user_id))
    conn.commit()
    conn.close()


def deactivate_user(user_id):
    conn = get_conn()
    conn.execute("UPDATE users SET is_active=0 WHERE id=?", (user_id,))
    conn.commit()
    conn.close()


# ────────────────────────────────────────────────────────────────────────────
# SYSTEM CONFIG
# ────────────────────────────────────────────────────────────────────────────

def get_config():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM system_config ORDER BY key").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def set_config(key, value):
    conn = get_conn()
    conn.execute("""
        INSERT INTO system_config (key, value)
        VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now','localtime')
    """, (key, value))
    conn.commit()
    conn.close()


# ────────────────────────────────────────────────────────────────────────────
# ANALYTICS HELPERS
# ────────────────────────────────────────────────────────────────────────────

def get_dashboard_stats():
    conn = get_conn()
    stats = {}
    stats["total_users"]    = conn.execute("SELECT COUNT(*) FROM users WHERE role='customer'").fetchone()[0]
    stats["total_tickets"]  = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    stats["total_rides"]    = conn.execute("SELECT COUNT(*) FROM rides").fetchone()[0]
    stats["total_fare"]     = conn.execute("SELECT COALESCE(SUM(fare),0) FROM tickets").fetchone()[0]
    stats["total_drivers"]  = conn.execute("SELECT COUNT(*) FROM drivers").fetchone()[0]
    stats["online_drivers"] = conn.execute("SELECT COUNT(*) FROM drivers WHERE is_online=1").fetchone()[0]
    stats["top_routes"] = [dict(r) for r in conn.execute("""
        SELECT route, COUNT(*) as cnt, SUM(fare) as revenue
        FROM tickets GROUP BY route ORDER BY cnt DESC LIMIT 5
    """).fetchall()]
    stats["boarding_freq"] = [dict(r) for r in conn.execute("""
        SELECT boarding_stop, COUNT(*) as cnt
        FROM tickets GROUP BY boarding_stop ORDER BY cnt DESC LIMIT 7
    """).fetchall()]
    stats["drop_freq"] = [dict(r) for r in conn.execute("""
        SELECT drop_stop, COUNT(*) as cnt
        FROM tickets GROUP BY drop_stop ORDER BY cnt DESC LIMIT 7
    """).fetchall()]
    stats["payment_split"] = [dict(r) for r in conn.execute("""
        SELECT payment_mode, COUNT(*) as cnt, SUM(fare) as total
        FROM tickets GROUP BY payment_mode
    """).fetchall()]
    conn.close()
    return stats
