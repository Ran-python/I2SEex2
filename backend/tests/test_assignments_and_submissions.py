"""Tests for Assignment Creation, Deadline Enforcement, Resubmissions, Privacy Redaction, and Schema Migration."""
from __future__ import annotations

import io
import sqlite3
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from core import database as db_module
from modules.homework.models import Assignment, ensure_utc, now_utc
from modules.roster.models import Student


def test_timezone_normalization_and_assignment_is_open_unit() -> None:
    """Unit test ensure_utc() on naive and offset-aware datetimes and Assignment.is_open."""
    naive = datetime(2030, 5, 1, 12, 0, 0)
    aware = ensure_utc(naive)
    assert aware is not None and aware.tzinfo == timezone.utc

    plus_two = timezone(timedelta(hours=2))
    local_dt = datetime(2030, 5, 1, 14, 0, 0, tzinfo=plus_two)
    assert ensure_utc(local_dt) == aware

    open_assign = Assignment(course_id=1, title="Open HW", due_date=now_utc() + timedelta(hours=5))
    closed_assign = Assignment(course_id=1, title="Closed HW", due_date=now_utc() - timedelta(minutes=1))
    assert open_assign.is_open is True
    assert closed_assign.is_open is False


def test_lecturer_creates_updates_and_lists_assignments_by_role(
    client: TestClient,
    lecturer_headers: dict[str, str],
    student_headers: dict[str, str],
) -> None:
    """TC-HW-02: Lecturer creates open & closed assignments; Student and Lecturer receive accurate role-scoped metadata."""
    open_due = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    past_due = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()

    r_open = client.post(
        "/api/homework/assignments",
        json={
            "course_id": 1,
            "title": "Homework 1: Dynamic Programming",
            "description": "Implement O(n*W) knapsack with memoization.",
            "due_date": open_due,
        },
        headers=lecturer_headers,
    )
    assert r_open.status_code == 201
    a_open = r_open.json()
    assert a_open["is_open"] is True
    assert a_open["submission_count"] == 0

    r_closed = client.post(
        "/api/homework/assignments",
        json={
            "course_id": 1,
            "title": "Homework 0: Warmup",
            "description": "Initial setup exercise.",
            "due_date": past_due,
        },
        headers=lecturer_headers,
    )
    assert r_closed.status_code == 201
    assert r_closed.json()["is_open"] is False

    # Student listing shows open assignment first, student_status='open' vs 'closed', and omits lecturer submission_count
    stu_list = client.get(
        "/api/homework/assignments?course_id=1&view_role=student&student_name=Dana+Cohen",
        headers=student_headers,
    ).json()["assignments"]
    assert len(stu_list) == 2
    assert stu_list[0]["id"] == a_open["id"]
    assert stu_list[0]["student_status"] == "open"
    assert "submission_count" not in stu_list[0]
    assert stu_list[1]["student_status"] == "closed"

    # Lecturer can update title & deadline via PATCH
    patched = client.patch(
        f"/api/homework/assignments/{a_open['id']}",
        json={"title": "Homework 1: DP & Memoization (Updated)"},
        headers=lecturer_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Homework 1: DP & Memoization (Updated)"


def test_student_submits_before_deadline_and_updates_on_resubmit(
    client: TestClient,
    lecturer_headers: dict[str, str],
    student_headers: dict[str, str],
    seeded_roster: list[Student],
    mock_homework_ai: list[dict],
) -> None:
    """TC-HW-06 & TC-HW-07: Student submits ZIP archive before deadline, resubmits update, and privacy redaction holds."""
    dana, alice, _bob = seeded_roster
    due = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    assign = client.post(
        "/api/homework/assignments",
        json={"course_id": 1, "title": "HW2: Strategy Pattern", "due_date": due},
        headers=lecturer_headers,
    ).json()

    # Build an in-memory .zip containing valid .py code + ignored node_modules file
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("src/solver.py", "class StrategySolver:\n    def execute(self, data):\n        return sorted(data)\n")
        zf.writestr("node_modules/pkg/index.js", "console.log('MUST_BE_IGNORED');")

    sub_res = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(assign["id"]),
            "student_name": dana.full_name,
            "student_id": str(dana.id),
        },
        files={"file": ("solution.zip", zip_buf.getvalue(), "application/zip")},
        headers=student_headers,
    )
    assert sub_res.status_code == 200, sub_res.text
    sub_json = sub_res.json()
    assert sub_json["assignment_id"] == assign["id"]
    assert sub_json["score_estimate"] == 92
    assert "lecturer_audit_md" not in sub_json  # Redacted for student caller
    assert "MUST_BE_IGNORED" not in mock_homework_ai[-1]["prompt"]
    assert "StrategySolver" in mock_homework_ai[-1]["prompt"]

    # Pre-deadline resubmission by Dana updates her existing submission ID rather than creating duplicates
    resub = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(assign["id"]),
            "student_name": dana.full_name,
            "student_id": str(dana.id),
            "code_text": "class OptimizedStrategySolver:\n    def execute(self, items):\n        return list(reversed(sorted(items)))\n",
        },
        headers=student_headers,
    )
    assert resub.status_code == 200
    assert resub.json()["id"] == sub_json["id"]

    # Student assignment list now reports student_status == 'submitted'
    stu_assigns = client.get(
        f"/api/homework/assignments?course_id=1&view_role=student&student_id={dana.id}",
        headers=student_headers,
    ).json()["assignments"]
    assert stu_assigns[0]["student_status"] == "submitted"
    assert stu_assigns[0]["my_submission"]["score_estimate"] == 92

    # Alice cannot see Dana's submission in Student view (TC-HW-07)
    alice_subs = client.get(
        f"/api/homework/submissions?course_id=1&assignment_id={assign['id']}&view_role=student&student_id={alice.id}&student_name=Alice+Mizrahi",
        headers=student_headers,
    ).json()["submissions"]
    assert alice_subs == []

    # Lecturer sees all submissions including lecturer_audit_md & extracted_content
    lec_subs = client.get(
        f"/api/homework/submissions?course_id=1&assignment_id={assign['id']}&view_role=lecturer",
        headers=lecturer_headers,
    ).json()["submissions"]
    assert len(lec_subs) == 1
    assert "lecturer_audit_md" in lec_subs[0]
    assert "OptimizedStrategySolver" in lec_subs[0]["extracted_content"]


def test_block_late_submission_after_deadline_and_nonexistent_assignment(
    client: TestClient,
    lecturer_headers: dict[str, str],
    student_headers: dict[str, str],
    mock_homework_ai: list[dict],
) -> None:
    """TC-HW-03: Backend rejects submissions after due_date (400) and submissions to non-existent assignment_id (404)."""
    past_due = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    expired_assign = client.post(
        "/api/homework/assignments",
        json={"course_id": 1, "title": "Expired Assignment", "due_date": past_due},
        headers=lecturer_headers,
    ).json()

    late_res = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(expired_assign["id"]),
            "student_name": "Dana Cohen",
            "code_text": "def solve(): return 12345",
        },
        headers=student_headers,
    )
    assert late_res.status_code in (400, 403)
    assert "deadline has passed" in late_res.json()["detail"].lower()
    assert len(mock_homework_ai) == 0  # LLM must never be invoked for expired assignments

    missing_res = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": "999999",
            "student_name": "Dana Cohen",
            "code_text": "def solve(): return 12345",
        },
        headers=student_headers,
    )
    assert missing_res.status_code == 404


def test_legacy_sqlite_homework_schema_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """TC-HW-09: Pre-existing SQLite DB with legacy assignment_name column migrates cleanly to Assignment + assignment_id."""
    legacy_db = tmp_path / "legacy_hw.db"
    raw = sqlite3.connect(str(legacy_db))
    cur = raw.cursor()
    cur.execute("CREATE TABLE courses (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(200) NOT NULL, created_at DATETIME NOT NULL)")
    cur.execute("INSERT INTO courses (id, name, created_at) VALUES (1, 'Legacy Course', '2026-10-01 10:00:00')")
    cur.execute(
        """
        CREATE TABLE homework_submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            assignment_name VARCHAR(120) NOT NULL,
            student_id INTEGER,
            student_name VARCHAR(200) NOT NULL,
            submission_type VARCHAR(32) NOT NULL,
            source_label VARCHAR(300) NOT NULL,
            extracted_content TEXT NOT NULL,
            score_estimate INTEGER,
            student_review_md TEXT NOT NULL,
            lecturer_audit_md TEXT NOT NULL,
            design_metrics_json TEXT,
            created_at DATETIME NOT NULL
        )
        """
    )
    cur.execute(
        """
        INSERT INTO homework_submissions
        (course_id, assignment_name, student_name, submission_type, source_label, extracted_content, score_estimate, student_review_md, lecturer_audit_md, design_metrics_json, created_at)
        VALUES (1, 'Ex1 Legacy', 'Dana Cohen', 'code', 'Pasted Code', 'print(42)', 90, 'Good', 'Audit', '{}', '2026-10-02 12:00:00')
        """
    )
    raw.commit()
    raw.close()

    mig_engine = create_engine(f"sqlite:///{legacy_db.as_posix()}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(db_module, "engine", mig_engine)
    try:
        db_module.init_db()
        with mig_engine.connect() as conn:
            assign_row = conn.execute(text("SELECT id, title FROM assignments")).fetchone()
            assert assign_row is not None
            assert assign_row[1] == "Ex1 Legacy"
            sub_row = conn.execute(text("SELECT assignment_id, student_name FROM homework_submissions")).fetchone()
            assert sub_row is not None
            assert sub_row[0] == assign_row[0]
            assert sub_row[1] == "Dana Cohen"
    finally:
        mig_engine.dispose()
