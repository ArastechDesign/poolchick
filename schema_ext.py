# PoolChick Asset & Cash Models Extension

def add_tables(conn):
    conn.executescript("""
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
            reference_type TEXT,
            reference_id INTEGER,
            recorded_by INTEGER NOT NULL,
            photo_path TEXT,
            date_incurred DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups_(id),
            FOREIGN KEY (batch_id) REFERENCES batches(id),
            FOREIGN KEY (recorded_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS task_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER,
            feed_id INTEGER,
            mortality_id INTEGER,
            expense_id INTEGER,
            asset_id INTEGER,
            batch_id INTEGER,
            photo_path TEXT NOT NULL,
            caption TEXT,
            uploaded_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (uploaded_by) REFERENCES users(id)
        );
    """)
    conn.commit()
