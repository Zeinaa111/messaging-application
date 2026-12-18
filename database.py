import os
import sqlite3
import threading


class DatabaseError(Exception):
    pass


class Database:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        directory = os.path.dirname(path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        salt TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE TABLE IF NOT EXISTS messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        sender TEXT NOT NULL,
                        recipient TEXT NOT NULL,
                        body TEXT NOT NULL,
                        msg_type TEXT NOT NULL DEFAULT 'text',
                        timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE TABLE IF NOT EXISTS contacts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        owner TEXT NOT NULL,
                        contact TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'pending',
                        UNIQUE(owner, contact)
                    );
                    """
                )
                conn.commit()
            finally:
                conn.close()

    def create_user(self, username: str, password_hash: str, salt: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO users (username, password_hash, salt) VALUES (?, ?, ?)",
                    (username, password_hash, salt),
                )
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
            finally:
                conn.close()

    def get_user(self, username: str):
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT * FROM users WHERE username = ?", (username,)
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def save_message(self, sender: str, recipient: str, body: str, msg_type: str = "text") -> int:
        with self._lock:
            conn = self._connect()
            try:
                cursor = conn.execute(
                    "INSERT INTO messages (sender, recipient, body, msg_type) VALUES (?, ?, ?, ?)",
                    (sender, recipient, body, msg_type),
                )
                conn.commit()
                return cursor.lastrowid
            finally:
                conn.close()

    def get_history(self, user_a: str, user_b: str, limit: int = 50):
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT sender, recipient, body, msg_type, timestamp
                    FROM messages
                    WHERE (sender = ? AND recipient = ?)
                       OR (sender = ? AND recipient = ?)
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (user_a, user_b, user_b, user_a, limit),
                ).fetchall()
                return [dict(r) for r in reversed(rows)]
            finally:
                conn.close()

    def add_contact(self, owner: str, contact: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR IGNORE INTO contacts (owner, contact, status) VALUES (?, ?, 'pending')",
                    (owner, contact),
                )
                conn.commit()
                return True
            except sqlite3.Error as exc:
                raise DatabaseError(f"add_contact failed: {exc}") from exc
            finally:
                conn.close()

    def list_contacts(self, owner: str):
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT contact AS username, status FROM contacts WHERE owner = ?
                    UNION
                    SELECT owner AS username, status FROM contacts WHERE contact = ?
                    ORDER BY username
                    """,
                    (owner, owner),
                ).fetchall()
                return [{"username": row[0], "status": row[1]} for row in rows]
            finally:
                conn.close()

    def accept_contact(self, owner: str, contact: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cursor = conn.execute(
                    """
                    UPDATE contacts
                    SET status = 'accepted'
                    WHERE (owner = ? AND contact = ?)
                       OR (owner = ? AND contact = ?)
                    """,
                    (owner, contact, contact, owner),
                )
                conn.commit()
                return cursor.rowcount > 0
            finally:
                conn.close()







# What ?
#   I created an entry point to the SQLite database. It builds
#   the users, messages and contacts tables on first run and
#   provides me one method for each action.

# Why ?
#   I put all my SQL in one place so that no other module creates
#   any query. I implemented a threading lock for the write actions
#   since my server processes each client on a different thread and
#   the SQLite connections are not thread-safe.

# Methods ?
#   create_user    - creates a user with a hash and salt
#   get_user       - gets one user record or None
#   save_message   - saves a text or file message record
#   get_history    - gets the messages history between two users
#   add_contact    - creates a contact with a status pending
#   list_contacts  - gets contacts and their status
#   accept_contact - accepts a pending contact request

