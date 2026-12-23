"""SQLite database initialization and helper queries."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

from app.config import settings


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_db(db_path: Optional[str] = None) -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection with row_factory configured."""
    conn = sqlite3.connect(db_path or settings.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None) -> None:
    """Create database tables if they do not exist."""
    with get_db(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS resumes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                extracted_text TEXT NOT NULL,
                word_count INTEGER NOT NULL,
                char_count INTEGER NOT NULL,
                page_count INTEGER NOT NULL DEFAULT 1,
                metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                resume_id INTEGER NOT NULL,
                analysis_json TEXT NOT NULL,
                ats_score INTEGER NOT NULL,
                ats_json TEXT NOT NULL,
                analysis_mode TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS job_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                resume_id INTEGER NOT NULL,
                job_title TEXT DEFAULT '',
                company TEXT DEFAULT '',
                job_description TEXT NOT NULL,
                match_score INTEGER NOT NULL,
                match_json TEXT NOT NULL,
                analysis_mode TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                resume_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE
            );
            """
        )


def save_resume(
    filename: str,
    file_type: str,
    file_size: int,
    extracted_text: str,
    word_count: int,
    char_count: int,
    page_count: int,
    metadata: Dict[str, Any],
    db_path: Optional[str] = None,
) -> int:
    with get_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO resumes (
                filename, file_type, file_size, extracted_text,
                word_count, char_count, page_count, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                filename,
                file_type,
                file_size,
                extracted_text,
                word_count,
                char_count,
                page_count,
                json.dumps(metadata),
                _utc_now(),
            ),
        )
        return int(cur.lastrowid)


def get_resume(resume_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    with get_db(db_path) as conn:
        row = conn.execute("SELECT * FROM resumes WHERE id = ?", (resume_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        data["metadata"] = json.loads(data.pop("metadata_json"))
        return data


def list_resumes(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_db(db_path) as conn:
        rows = conn.execute(
            """
            SELECT r.id, r.filename, r.file_type, r.file_size, r.word_count,
                   r.page_count, r.metadata_json, r.created_at,
                   (SELECT ats_score FROM analyses a WHERE a.resume_id = r.id ORDER BY a.id DESC LIMIT 1) AS latest_ats_score
            FROM resumes r
            ORDER BY r.id DESC
            """
        ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json"))
            results.append(item)
        return results


def delete_resume(resume_id: int, db_path: Optional[str] = None) -> bool:
    with get_db(db_path) as conn:
        cur = conn.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
        return cur.rowcount > 0


def save_analysis(
    resume_id: int,
    analysis: Dict[str, Any],
    ats_score: int,
    ats_details: Dict[str, Any],
    analysis_mode: str,
    db_path: Optional[str] = None,
) -> int:
    with get_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO analyses (resume_id, analysis_json, ats_score, ats_json, analysis_mode, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                resume_id,
                json.dumps(analysis),
                ats_score,
                json.dumps(ats_details),
                analysis_mode,
                _utc_now(),
            ),
        )
        return int(cur.lastrowid)


def get_latest_analysis(resume_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    with get_db(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE resume_id = ? ORDER BY id DESC LIMIT 1",
            (resume_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "resume_id": row["resume_id"],
            "analysis": json.loads(row["analysis_json"]),
            "ats_score": row["ats_score"],
            "ats": json.loads(row["ats_json"]),
            "analysis_mode": row["analysis_mode"],
            "created_at": row["created_at"],
        }


def save_job_match(
    resume_id: int,
    job_title: str,
    company: str,
    job_description: str,
    match_score: int,
    match_details: Dict[str, Any],
    analysis_mode: str,
    db_path: Optional[str] = None,
) -> int:
    with get_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO job_matches (
                resume_id, job_title, company, job_description,
                match_score, match_json, analysis_mode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resume_id,
                job_title,
                company,
                job_description,
                match_score,
                json.dumps(match_details),
                analysis_mode,
                _utc_now(),
            ),
        )
        return int(cur.lastrowid)


def get_latest_job_match(resume_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    with get_db(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM job_matches WHERE resume_id = ? ORDER BY id DESC LIMIT 1",
            (resume_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "resume_id": row["resume_id"],
            "job_title": row["job_title"],
            "company": row["company"],
            "job_description": row["job_description"],
            "match_score": row["match_score"],
            "match": json.loads(row["match_json"]),
            "analysis_mode": row["analysis_mode"],
            "created_at": row["created_at"],
        }


def save_chat_message(
    resume_id: int,
    role: str,
    content: str,
    db_path: Optional[str] = None,
) -> int:
    with get_db(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO chat_messages (resume_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (resume_id, role, content, _utc_now()),
        )
        return int(cur.lastrowid)


def get_chat_history(resume_id: int, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT id, resume_id, role, content, created_at FROM chat_messages WHERE resume_id = ? ORDER BY id ASC",
            (resume_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def clear_chat_history(resume_id: int, db_path: Optional[str] = None) -> None:
    with get_db(db_path) as conn:
        conn.execute("DELETE FROM chat_messages WHERE resume_id = ?", (resume_id,))
