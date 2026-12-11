"""SQLite persistence for analyses, PDF lessons and chat messages."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self._lock = threading.RLock()
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=20)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def initialize(self) -> None:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS analyses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        created_at TEXT NOT NULL,
                        pair TEXT NOT NULL,
                        timeframe TEXT NOT NULL,
                        image_path TEXT,
                        decision TEXT NOT NULL,
                        direction TEXT,
                        confidence INTEGER,
                        entry_low REAL,
                        entry_high REAL,
                        stop_loss REAL,
                        tp1 REAL,
                        tp2 REAL,
                        tp3 REAL,
                        risk_reward REAL,
                        risk_pct REAL,
                        explanation TEXT,
                        payload_json TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS pdfs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        title TEXT NOT NULL,
                        category TEXT NOT NULL DEFAULT 'Général',
                        path TEXT NOT NULL,
                        added_at TEXT NOT NULL,
                        pages INTEGER DEFAULT 0,
                        text_content TEXT DEFAULT '',
                        sha256 TEXT
                    );

                    CREATE TABLE IF NOT EXISTS chat_messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        analysis_id INTEGER,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS app_settings (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_analyses_created
                        ON analyses(created_at DESC);
                    CREATE INDEX IF NOT EXISTS idx_pdfs_category
                        ON pdfs(category);
                    CREATE INDEX IF NOT EXISTS idx_chat_analysis
                        ON chat_messages(analysis_id, created_at);
                    """
                )

    # ------------------------------------------------------------------ analyses
    def add_analysis(self, record: Dict[str, Any]) -> int:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    INSERT INTO analyses (
                        created_at, pair, timeframe, image_path, decision,
                        direction, confidence, entry_low, entry_high,
                        stop_loss, tp1, tp2, tp3, risk_reward, risk_pct,
                        explanation, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.get("created_at") or utc_now(),
                        record.get("pair", ""),
                        record.get("timeframe", ""),
                        record.get("image_path", ""),
                        record.get("decision", "NO_TRADE"),
                        record.get("direction", "UNKNOWN"),
                        int(record.get("confidence") or 0),
                        record.get("entry_low"),
                        record.get("entry_high"),
                        record.get("stop_loss"),
                        record.get("tp1"),
                        record.get("tp2"),
                        record.get("tp3"),
                        record.get("risk_reward"),
                        record.get("risk_pct"),
                        record.get("explanation", ""),
                        json.dumps(record.get("payload", {}), ensure_ascii=False),
                    ),
                )
                return int(cursor.lastrowid)

    def list_analyses(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock, closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (int(limit),)
            ).fetchall()
        return [self._analysis_row(row) for row in rows]

    def get_analysis(self, analysis_id: int) -> Optional[Dict[str, Any]]:
        with self._lock, closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM analyses WHERE id = ?", (int(analysis_id),)
            ).fetchone()
        return self._analysis_row(row) if row else None

    def delete_analysis(self, analysis_id: int) -> None:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                connection.execute("DELETE FROM analyses WHERE id = ?", (int(analysis_id),))

    def clear_analyses(self) -> None:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                connection.execute("DELETE FROM analyses")

    def count_analyses(self) -> int:
        with self._lock, closing(self._connect()) as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM analyses").fetchone()
        return int(row["total"] if row else 0)

    @staticmethod
    def _analysis_row(row: sqlite3.Row) -> Dict[str, Any]:
        data = dict(row)
        try:
            data["payload"] = json.loads(data.get("payload_json") or "{}")
        except ValueError:
            data["payload"] = {}
        return data

    # ------------------------------------------------------------------ pdfs
    def add_pdf(
        self,
        title: str,
        category: str,
        path: str,
        pages: int,
        text_content: str,
        sha256: str = "",
    ) -> int:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    INSERT INTO pdfs (title, category, path, added_at, pages, text_content, sha256)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (title, category, path, utc_now(), int(pages), text_content, sha256),
                )
                return int(cursor.lastrowid)

    def list_pdfs(self, category: Optional[str] = None, query: str = "") -> List[Dict[str, Any]]:
        sql = "SELECT * FROM pdfs"
        clauses: List[str] = []
        params: List[Any] = []
        if category and category != "Toutes":
            clauses.append("category = ?")
            params.append(category)
        if query:
            clauses.append("(title LIKE ? OR category LIKE ? OR text_content LIKE ?)")
            like = f"%{query}%"
            params.extend([like, like, like])
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id DESC"
        with self._lock, closing(self._connect()) as connection:
            rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def get_pdf(self, pdf_id: int) -> Optional[Dict[str, Any]]:
        with self._lock, closing(self._connect()) as connection:
            row = connection.execute("SELECT * FROM pdfs WHERE id = ?", (int(pdf_id),)).fetchone()
        return dict(row) if row else None

    def delete_pdf(self, pdf_id: int) -> None:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                connection.execute("DELETE FROM pdfs WHERE id = ?", (int(pdf_id),))

    def clear_pdfs(self) -> None:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                connection.execute("DELETE FROM pdfs")

    def count_pdfs(self) -> int:
        with self._lock, closing(self._connect()) as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM pdfs").fetchone()
        return int(row["total"] if row else 0)

    def pdf_categories(self) -> List[str]:
        with self._lock, closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT DISTINCT category FROM pdfs ORDER BY category"
            ).fetchall()
        return [row["category"] for row in rows]

    # ------------------------------------------------------------------ chat
    def add_chat(self, analysis_id: Optional[int], role: str, content: str) -> int:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO chat_messages (analysis_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                    (analysis_id, role, content, utc_now()),
                )
                return int(cursor.lastrowid)

    def list_chat(self, analysis_id: Optional[int] = None, limit: int = 100) -> List[Dict[str, Any]]:
        if analysis_id is None:
            sql = "SELECT * FROM chat_messages WHERE analysis_id IS NULL ORDER BY id ASC LIMIT ?"
            params: List[Any] = [int(limit)]
        else:
            sql = "SELECT * FROM chat_messages WHERE analysis_id = ? ORDER BY id ASC LIMIT ?"
            params = [int(analysis_id), int(limit)]
        with self._lock, closing(self._connect()) as connection:
            rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def clear_chat(self, analysis_id: Optional[int] = None) -> None:
        with self._lock, closing(self._connect()) as connection:
            with connection:
                if analysis_id is None:
                    connection.execute("DELETE FROM chat_messages WHERE analysis_id IS NULL")
                else:
                    connection.execute("DELETE FROM chat_messages WHERE analysis_id = ?", (analysis_id,))

    # ------------------------------------------------------------------ misc
    def stats(self) -> Dict[str, Any]:
        with self._lock, closing(self._connect()) as connection:
            analyses = connection.execute("SELECT COUNT(*) AS n FROM analyses").fetchone()["n"]
            pdfs = connection.execute("SELECT COUNT(*) AS n FROM pdfs").fetchone()["n"]
            last = connection.execute(
                "SELECT decision, pair, timeframe, created_at FROM analyses ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return {
            "analyses": int(analyses),
            "pdfs": int(pdfs),
            "last": dict(last) if last else None,
        }
