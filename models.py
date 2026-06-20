"""PoolChick Database Models"""
import sqlite3
import os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "poolchick.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS groups_ (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            admin_id INTEGER NOT NULL,
            invite_code TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (admin_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS group_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT DEFAULT 'member',
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(group_id, user_id)
        );

        CREATE TABLE IF NOT EXISTS investment_pools (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            batch_name TEXT NOT NULL,
            description TEXT,
            target_amount REAL,
            total_amount REAL DEFAULT 0,
            status TEXT DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id)
        );

        CREATE TABLE IF NOT EXISTS investments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pool_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            share_pct REAL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (pool_id) REFERENCES investment_pools(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            pool_id INTEGER,
            name TEXT NOT NULL,
            doc_count INTEGER DEFAULT 0,
            start_date DATE,
            harvest_date DATE,
            status TEXT DEFAULT 'active',
            feed_total_kg REAL DEFAULT 0,
            mortality_count INTEGER DEFAULT 0,
            harvest_weight_kg REAL DEFAULT 0,
            harvest_revenue REAL DEFAULT 0,
            total_cost REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (pool_id) REFERENCES investment_pools(id)
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            batch_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            assignee_id INTEGER,
            due_date DATE,
            priority TEXT DEFAULT 'normal',
            status TEXT DEFAULT 'pending',
            created_by INTEGER NOT NULL,
            approved_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (batch_id) REFERENCES batches(id),
            FOREIGN KEY (assignee_id) REFERENCES users(id),
            FOREIGN KEY (created_by) REFERENCES users(id),
            FOREIGN KEY (approved_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS rotations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            batch_id INTEGER,
            user_id INTEGER NOT NULL,
            shift_type TEXT NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (batch_id) REFERENCES batches(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            batch_id INTEGER,
            category TEXT NOT NULL,
            description TEXT,
            amount REAL NOT NULL,
            paid_by INTEGER NOT NULL,
            date_incurred DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (batch_id) REFERENCES batches(id),
            FOREIGN KEY (paid_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS feed_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            recorded_by INTEGER NOT NULL,
            feed_type TEXT,
            quantity_kg REAL NOT NULL,
            cost REAL DEFAULT 0,
            record_date DATE,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (batch_id) REFERENCES batches(id),
            FOREIGN KEY (recorded_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS mortality_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            recorded_by INTEGER NOT NULL,
            count INTEGER NOT NULL,
            cause TEXT,
            record_date DATE,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (batch_id) REFERENCES batches(id),
            FOREIGN KEY (recorded_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            purchase_price REAL DEFAULT 0,
            purchase_date DATE,
            quantity INTEGER DEFAULT 1,
            condition_status TEXT DEFAULT 'good',
            photo_path TEXT,
            created_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS cash_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            batch_id INTEGER,
            type TEXT NOT NULL CHECK(type IN ('in', 'out')),
            category TEXT NOT NULL,
            description TEXT,
            amount REAL NOT NULL,
            balance_after REAL,
            recorded_by INTEGER NOT NULL,
            photo_path TEXT,
            date_incurred DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (recorded_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS media_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            batch_id INTEGER,
            task_id INTEGER,
            asset_id INTEGER,
            photo_path TEXT NOT NULL,
            caption TEXT,
            uploaded_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (uploaded_by) REFERENCES users(id)
        );
    """)
    conn.commit()
    conn.close()

def seed_demo():
    conn = get_db()
    # Check if demo user exists
    existing = conn.execute("SELECT id FROM users WHERE username='demo'").fetchone()
    if existing:
        conn.close()
        return
    
    # Create demo users
    demo_users = [
        ('demo', 'demo123', 'Arastech', '+60123456789'),
        ('ali', 'ali123', 'Ali', '+60123456780'),
        ('amin', 'amin123', 'Amin', '+60123456781'),
        ('azman', 'azman123', 'Azman', '+60123456782'),
    ]
    
    for u, p, n, ph in demo_users:
        conn.execute(
            "INSERT INTO users (username, password_hash, full_name, phone) VALUES (?, ?, ?, ?)",
            (u, generate_password_hash(p), n, ph)
        )
    conn.commit()
    
    # Create demo group
    admin = conn.execute("SELECT id FROM users WHERE username='demo'").fetchone()
    from secrets import token_hex
    code = token_hex(6)
    conn.execute(
        "INSERT INTO groups_ (name, description, admin_id, invite_code) VALUES (?, ?, ?, ?)",
        ('Gerobok Ayam Gombak', 'Kumpulan penternakan ayam Gombak - 5 orang pool', admin['id'], code)
    )
    conn.commit()
    
    group_id = conn.execute("SELECT id FROM groups_ WHERE name='Gerobok Ayam Gombak'").fetchone()['id']
    
    # Add members
    for username in ['ali', 'amin', 'azman']:
        uid = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        conn.execute("INSERT INTO group_members (group_id, user_id, role) VALUES (?, ?, 'member')", (group_id, uid['id']))
    conn.commit()
    
    # Create investment pool
    conn.execute(
        "INSERT INTO investment_pools (group_id, batch_name, description, target_amount, total_amount) VALUES (?, ?, ?, ?, ?)",
        (group_id, 'Pusingan 1 - Jun 2026', 'Pusingan pertama ternakan ayam 3000 ekor', 50000, 50000)
    )
    conn.commit()
    
    pool_id = conn.execute("SELECT id FROM investment_pools WHERE batch_name='Pusingan 1 - Jun 2026'").fetchone()['id']
    
    # Create investments
    members = conn.execute("SELECT user_id FROM group_members WHERE group_id=?", (group_id,)).fetchall()
    shares = [
        ('demo', 20000),
        ('ali', 10000),
        ('amin', 10000),
        ('azman', 10000),
    ]
    for i, (uname, amt) in enumerate(shares):
        uid = conn.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone()
        conn.execute(
            "INSERT INTO investments (pool_id, user_id, amount, share_pct) VALUES (?, ?, ?, ?)",
            (pool_id, uid['id'], amt, amt/50000*100)
        )
    conn.commit()
    
    # Create batch
    conn.execute(
        "INSERT INTO batches (group_id, pool_id, name, doc_count, start_date, status) VALUES (?, ?, ?, ?, ?, 'active')",
        (group_id, pool_id, 'Pusingan 1 - 3000 DOC', 3000, datetime.now().strftime('%Y-%m-%d'))
    )
    conn.commit()
    
    batch_id = conn.execute("SELECT id FROM batches ORDER BY id DESC LIMIT 1").fetchone()['id']
    
    # Create sample tasks
    tasks = [
        ('Bagi makan pagi - Jenis A', 'Bagi 50kg feed jenis A utk reban 1', 'amin', (datetime.now()).strftime('%Y-%m-%d')),
        ('Check suhu reban', 'Pastikan suhu 32-34°C untuk DOC hari 1-7', 'ali', (datetime.now()).strftime('%Y-%m-%d')),
        ('Record mortality harian', 'Catat jumlah ayam mati setiap hari', 'azman', (datetime.now()).strftime('%Y-%m-%d')),
        ('Bersihkan tempat minum', 'Tukar air & bersihkan drinker', 'azman', (datetime.now()).strftime('%Y-%m-%d')),
    ]
    for title, desc, assigned, due in tasks:
        uid = conn.execute("SELECT id FROM users WHERE username=?", (assigned,)).fetchone()
        conn.execute(
            "INSERT INTO tasks (group_id, batch_id, title, description, assignee_id, due_date, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (group_id, batch_id, title, desc, uid['id'], due, admin['id'])
        )
    conn.commit()
    
    # Create rotation schedule for current week
    today = datetime.now()
    users_rot = ['ali', 'amin', 'azman']
    shifts = ['Pagi (6am-2pm)', 'Petang (2pm-10pm)', 'Malam (10pm-6am)']
    for i, uname in enumerate(users_rot):
        uid = conn.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone()
        conn.execute(
            "INSERT INTO rotations (group_id, batch_id, user_id, shift_type, start_date, end_date) VALUES (?, ?, ?, ?, ?, ?)",
            (group_id, batch_id, uid['id'], shifts[i], today.strftime('%Y-%m-%d'), 
             today.strftime('%Y-%m-%d'))
        )
    conn.commit()
    
    conn.close()
    print(f"✅ Demo data seeded! Group code: {code}")
    return code
