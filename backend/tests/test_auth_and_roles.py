"""Tests for Authentication, Role Authorization Boundaries (403), and Course/Roster Management."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from modules.roster.importer import parse_roster_file


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"ok": True}


def test_verify_lecturer_pin_valid_and_invalid(client: TestClient) -> None:
    ok_res = client.post("/api/auth/verify-pin", json={"pin": "3358"})
    assert ok_res.status_code == 200
    assert ok_res.json() == {"ok": True}

    bad_res = client.post("/api/auth/verify-pin", json={"pin": "0000"})
    assert bad_res.status_code == 403
    assert "Incorrect Lecturer PIN" in bad_res.json()["detail"]


def test_student_forbidden_from_creating_or_managing_assignments(
    client: TestClient,
    lecturer_headers: dict[str, str],
    student_headers: dict[str, str],
) -> None:
    """TC-HW-01: Students and unauthenticated callers receive 403 Forbidden on assignment write routes."""
    due = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

    # 1. Student headers (X-User-Role: student) -> 403
    res_stu = client.post(
        "/api/homework/assignments",
        json={"course_id": 1, "title": "Unauthorized Assignment", "due_date": due},
        headers=student_headers,
    )
    assert res_stu.status_code == 403

    # 2. Even if valid PIN is accidentally present, explicit student role header is still rejected with 403
    res_role_override = client.post(
        "/api/assignments",
        json={"course_id": 1, "title": "Spoofed Role Assignment", "due_date": due},
        headers={"X-Lecturer-Pin": "3358", "X-User-Role": "student"},
    )
    assert res_role_override.status_code == 403

    # 3. Missing PIN header entirely -> 403
    res_no_pin = client.post(
        "/api/homework/assignments",
        json={"course_id": 1, "title": "No PIN Assignment", "due_date": due},
    )
    assert res_no_pin.status_code == 403

    # Create a legitimate assignment as lecturer, then verify student cannot PATCH, DELETE, or COMPARE
    created = client.post(
        "/api/homework/assignments",
        json={"course_id": 1, "title": "HW1: Clean Architecture", "due_date": due},
        headers=lecturer_headers,
    )
    assert created.status_code == 201
    aid = created.json()["id"]

    assert (
        client.patch(
            f"/api/homework/assignments/{aid}",
            json={"title": "Tampered Title"},
            headers=student_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/homework/assignments/{aid}", headers=student_headers).status_code == 403
    assert (
        client.post(
            "/api/homework/compare",
            json={"assignment_id": aid},
            headers=student_headers,
        ).status_code
        == 403
    )


def test_student_forbidden_from_lecturer_endpoints_across_modules(
    client: TestClient,
    student_headers: dict[str, str],
) -> None:
    """Verify 403 Forbidden across attendance sessions, roster writes, polls, comments moderation, and summaries."""
    # Attendance session creation with non-lecturer PIN
    att_res = client.post(
        "/api/attendance/sessions/open",
        json={"course_id": 1, "latitude": 32.1045, "longitude": 35.2078, "radius_meters": 50},
        headers=student_headers,
    )
    assert att_res.status_code == 403

    # Course & student creation with non-lecturer PIN
    assert client.post("/api/courses", json={"name": "Unauthorized Course"}, headers=student_headers).status_code == 403
    assert (
        client.post(
            "/api/students",
            json={"course_id": 1, "full_name": "Unauthorized Student"},
            headers=student_headers,
        ).status_code
        == 403
    )

    # Polls creation without valid lecturer PIN
    assert (
        client.post(
            "/api/polls",
            json={"course_id": 1, "question": "Is this allowed?", "options": ["Yes", "No"]},
            headers=student_headers,
        ).status_code
        == 403
    )

    # Comment moderation without valid lecturer PIN
    assert (
        client.patch(
            "/api/comments/1",
            json={"lecturer_reply": "Unauthorized reply"},
            headers=student_headers,
        ).status_code
        == 403
    )

    # Lecture summary module is strictly restricted to Lecturer PIN
    assert client.get("/api/summaries", headers=student_headers).status_code == 403
    assert (
        client.post(
            "/api/summaries/generate",
            data={"course_id": "1", "transcript": "Lecture text"},
            headers=student_headers,
        ).status_code
        == 403
    )


def test_bilingual_csv_roster_import_and_course_crud(
    client: TestClient,
    lecturer_headers: dict[str, str],
) -> None:
    """Verify course creation and bilingual Hebrew/English CSV roster parsing & import."""
    # Create a new course
    course_res = client.post(
        "/api/courses",
        json={"name": "Object-Oriented Programming"},
        headers=lecturer_headers,
    )
    assert course_res.status_code == 200
    cid = course_res.json()["id"]

    # Unit check on parse_roster_file with Hebrew column headers
    csv_bytes = (
        "שם מלא,תעודת זהות,אימייל\n"
        "דנה כהן,301112223,dana@example.com\n"
        "יואב לוי,304445556,yoav@example.com\n"
    ).encode("utf-8-sig")
    parsed = parse_roster_file("roster_he.csv", csv_bytes)
    assert len(parsed.rows) == 2
    assert parsed.rows[0]["full_name"] == "דנה כהן"

    # API import check (idempotent upsert)
    imp_res = client.post(
        f"/api/students/import?course_id={cid}",
        files={"file": ("roster_he.csv", csv_bytes, "text/csv")},
        headers=lecturer_headers,
    )
    assert imp_res.status_code == 200
    imp_json = imp_res.json()
    assert imp_json["created"] == 2
    assert imp_json["updated"] == 0

    # Re-importing the exact same file updates existing rows rather than duplicating
    imp_again = client.post(
        f"/api/students/import?course_id={cid}",
        files={"file": ("roster_he.csv", csv_bytes, "text/csv")},
        headers=lecturer_headers,
    )
    assert imp_again.status_code == 200
    assert imp_again.json()["created"] == 0
    assert imp_again.json()["updated"] == 2

    roster = client.get(f"/api/students?course_id={cid}").json()
    assert len(roster) == 2
