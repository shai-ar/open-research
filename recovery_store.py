"""Local durable recovery primitives; remote publication requires a separate adapter."""
import json
import sqlite3
from contextlib import closing

class Conflict(RuntimeError):
    pass

class RecoveryStore:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, key TEXT, payload TEXT NOT NULL, PRIMARY KEY(kind,key))")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def put(self, kind, key, payload):
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT payload FROM records WHERE kind=? AND key=?", (kind,key)).fetchone()
            if row is not None:
                if row[0] != encoded:
                    raise Conflict(f"Conflicting {kind} record: {key}")
                return False
            db.execute("INSERT INTO records VALUES (?,?,?)", (kind,key,encoded))
            return True

    def get(self, kind, key):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload FROM records WHERE kind=? AND key=?", (kind,key)).fetchone()
            return json.loads(row[0]) if row else None

    def receipt(self, slot, payload):
        if payload.get("slot") != slot:
            raise ValueError("Receipt slot mismatch")
        return self.put("receipt", slot, payload)

    def enqueue(self, report_key, payload):
        return self.put("report", report_key, payload)
