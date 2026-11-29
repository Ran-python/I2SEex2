"""Tests for Geolocated QR Attendance, Expiration, Anti-Proxy Device Locks, Duplicate Prevention, and YOLOv8 Headcount."""
from __future__ import annotations

import io
from datetime import timedelta

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from core.database import utcnow
from modules.attendance.models import Lesson
from modules.attendance.service import calculate_distance_meters
from modules.roster.models import Student

CLASSROOM_LAT = 32.104500
CLASSROOM_LNG = 35.207800


def _open_test_session(
    client: TestClient,
    lecturer_headers: dict[str, str],
    *,
    radius_meters: float = 60.0,
    title: str = "Lesson 1: SOLID Principles",
) -> dict:
    res = client.post(
        "/api/attendance/sessions/open",
        json={
            "course_id": 1,
            "title": title,
            "latitude": CLASSROOM_LAT,
            "longitude": CLASSROOM_LNG,
            "radius_meters": radius_meters,
        },
        headers=lecturer_headers,
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_haversine_distance_and_lesson_active_helpers() -> None:
    """Unit test Haversine great-circle distance and Lesson expiration state."""
    assert calculate_distance_meters(CLASSROOM_LAT, CLASSROOM_LNG, CLASSROOM_LAT, CLASSROOM_LNG) == 0.0
    near_m = calculate_distance_meters(CLASSROOM_LAT, CLASSROOM_LNG, 32.104600, 35.207900)
    assert 10.0 <= near_m <= 20.0
    far_m = calculate_distance_meters(CLASSROOM_LAT, CLASSROOM_LNG, 32.110000, 35.215000)
    assert far_m > 800.0

    now = utcnow()
    active_lesson = Lesson(
        course_id=1,
        lesson_number=1,
        title="Test",
        status="open",
        opened_at=now,
        expires_at=now + timedelta(minutes=10),
        qr_token="tok_valid_12345",
        checkin_url="http://localhost:5173/attendance/checkin?token=tok_valid_12345",
        radius_meters=50.0,
    )
    assert active_lesson.is_active(now) is True
    assert active_lesson.seconds_remaining(now) == 600
    assert active_lesson.is_active(now + timedelta(minutes=11)) is False
    assert active_lesson.seconds_remaining(now + timedelta(minutes=11)) == 0


def test_valid_student_qr_checkin_and_qr_png(
    client: TestClient,
    lecturer_headers: dict[str, str],
    seeded_roster: list[Student],
) -> None:
    """TC-ATT-01: Enrolled student checks in inside classroom GPS radius with active QR token."""
    lesson = _open_test_session(client, lecturer_headers, radius_meters=60.0)
    token = lesson["qr_token"]

    # QR PNG image renders cleanly
    qr_res = client.get(f"/api/attendance/sessions/{lesson['id']}/qr.png", headers=lecturer_headers)
    assert qr_res.status_code == 200
    assert qr_res.headers["content-type"] == "image/png"
    assert qr_res.content.startswith(b"\x89PNG")

    # Student checks status then checks in ~14m away from lecturer pin
    status_res = client.get(f"/api/attendance/status?token={token}")
    assert status_res.status_code == 200
    assert status_res.json()["active"] is True
    assert status_res.json()["token_valid"] is True

    checkin_res = client.post(
        "/api/attendance/checkin",
        json={
            "token": token,
            "full_name": "Dana Cohen",
            "id_number": "301112223",
            "latitude": 32.104600,
            "longitude": 35.207900,
            "fingerprint": "fp-dana-phone-00001",
            "device_id": "dev-dana-1",
        },
    )
    assert checkin_res.status_code == 200, checkin_res.text
    body = checkin_res.json()
    assert body["ok"] is True
    assert body["status"] == "present"
    assert body["unlisted"] is False
    assert body["distance_meters"] <= 60.0
    assert "device_lock_token" in checkin_res.cookies


def test_reject_invalid_token_and_expired_qr_session(
    client: TestClient,
    db_session: Session,
    lecturer_headers: dict[str, str],
    seeded_roster: list[Student],
) -> None:
    """TC-ATT-02: Invalid tokens and expired 15-minute QR sessions are rejected with 410 Gone."""
    lesson_data = _open_test_session(client, lecturer_headers)

    # 1. Invalid / non-existent token -> 410 Gone
    bad_tok = client.post(
        "/api/attendance/checkin",
        json={
            "token": "nonexistent_invalid_token_999",
            "full_name": "Dana Cohen",
            "latitude": CLASSROOM_LAT,
            "longitude": CLASSROOM_LNG,
            "fingerprint": "fp-device-invalid-tok",
        },
    )
    assert bad_tok.status_code == 410

    # 2. Expire the session in the database (simulate 15-minute timer elapsed)
    lesson_obj = db_session.get(Lesson, lesson_data["id"])
    assert lesson_obj is not None
    lesson_obj.expires_at = utcnow() - timedelta(seconds=15)
    db_session.commit()

    expired_res = client.post(
        "/api/attendance/checkin",
        json={
            "token": lesson_data["qr_token"],
            "full_name": "Dana Cohen",
            "latitude": CLASSROOM_LAT,
            "longitude": CLASSROOM_LNG,
            "fingerprint": "fp-device-expired-tok",
        },
    )
    assert expired_res.status_code == 410
    assert "expired" in expired_res.json()["detail"].lower() or "closed" in expired_res.json()["detail"].lower()


def test_reject_outside_gps_radius_and_missing_coordinates(
    client: TestClient,
    lecturer_headers: dict[str, str],
    seeded_roster: list[Student],
) -> None:
    """TC-ATT-03: Check-ins outside allowed GPS radius (403) or without GPS coordinates (400) are blocked."""
    lesson = _open_test_session(client, lecturer_headers, radius_meters=50.0)

    # Missing coordinates -> 400
    no_gps = client.post(
        "/api/attendance/checkin",
        json={
            "token": lesson["qr_token"],
            "full_name": "Dana Cohen",
            "fingerprint": "fp-no-gps-device-01",
        },
    )
    assert no_gps.status_code == 400

    # ~900m away from classroom -> 403 Forbidden
    far_res = client.post(
        "/api/attendance/checkin",
        json={
            "token": lesson["qr_token"],
            "full_name": "Dana Cohen",
            "latitude": 32.111500,
            "longitude": 35.213000,
            "fingerprint": "fp-far-away-device-01",
        },
    )
    assert far_res.status_code == 403
    assert "outside the allowed classroom radius" in far_res.json()["detail"].lower()


def test_prevent_duplicate_student_checkin_and_proxy_device_lock(
    client: TestClient,
    lecturer_headers: dict[str, str],
    seeded_roster: list[Student],
) -> None:
    """TC-ATT-04: Prevent both proxy check-ins from the same device (429) and duplicate check-ins by the same student (409)."""
    lesson = _open_test_session(client, lecturer_headers, radius_meters=80.0)
    token = lesson["qr_token"]

    # Alice checks in on Phone #1 -> 200 OK
    first = client.post(
        "/api/attendance/checkin",
        json={
            "token": token,
            "full_name": "Alice Mizrahi",
            "latitude": CLASSROOM_LAT,
            "longitude": CLASSROOM_LNG,
            "fingerprint": "fp-shared-phone-xyz12345",
            "device_id": "dev-shared-1",
        },
    )
    assert first.status_code == 200

    # Bob tries to check in on Alice's Phone #1 (even after clearing cookies, fingerprint still locks!) -> 429
    client.cookies.clear()
    proxy_attempt = client.post(
        "/api/attendance/checkin",
        json={
            "token": token,
            "full_name": "Bob Levy",
            "latitude": CLASSROOM_LAT,
            "longitude": CLASSROOM_LNG,
            "fingerprint": "fp-shared-phone-xyz12345",
            "device_id": "dev-shared-1",
        },
    )
    assert proxy_attempt.status_code == 429
    assert "Retry-After" in proxy_attempt.headers

    # Alice tries to check in a second time to the same lesson from a brand-new Phone #2 -> 409 Conflict
    dup_student = client.post(
        "/api/attendance/checkin",
        json={
            "token": token,
            "full_name": "Alice Mizrahi",
            "latitude": CLASSROOM_LAT,
            "longitude": CLASSROOM_LNG,
            "fingerprint": "fp-alice-second-tablet-999",
            "device_id": "dev-tablet-2",
        },
    )
    assert dup_student.status_code == 409
    assert "already checked in" in dup_student.json()["detail"].lower()


def test_unlisted_student_alert_and_yolov8_headcount_discrepancy(
    client: TestClient,
    lecturer_headers: dict[str, str],
    seeded_roster: list[Student],
    mock_yolo_vision,
) -> None:
    """TC-ATT-05 & TC-ATT-06: Unlisted QR student raises alert; YOLOv8 photo headcount runs without AI key and flags discrepancy."""
    lesson = _open_test_session(client, lecturer_headers, radius_meters=80.0)
    token = lesson["qr_token"]

    # 3 check-ins on 3 separate devices (2 enrolled + 1 unlisted student)
    for idx, name in enumerate(["Dana Cohen", "Alice Mizrahi", "New Unlisted Visitor"], start=1):
        client.cookies.clear()
        res = client.post(
            "/api/attendance/checkin",
            json={
                "token": token,
                "full_name": name,
                "latitude": CLASSROOM_LAT,
                "longitude": CLASSROOM_LNG,
                "fingerprint": f"fp-unique-phone-{idx:04d}",
                "device_id": f"dev-{idx}",
            },
        )
        assert res.status_code == 200
        if name == "New Unlisted Visitor":
            assert res.json()["unlisted"] is True
            assert res.json()["status"] == "unlisted"

    # Dashboard shows 1 unlisted AttendanceAlert
    dash = client.get("/api/attendance/dashboard?course_id=1", headers=lecturer_headers).json()
    assert len(dash["alerts"]) == 1
    assert dash["alerts"][0]["full_name"] == "New Unlisted Visitor"

    # Upload classroom photo WITHOUT any AI API key (YOLOv8 runs locally; mocked headcount=2 vs registered=3 -> discrepancy!)
    img_buf = io.BytesIO()
    Image.new("RGB", (160, 120), color=(100, 120, 140)).save(img_buf, format="JPEG")
    photo_res = client.post(
        f"/api/attendance/lessons/{lesson['id']}/photo-headcount",
        files={"file": ("classroom.jpg", img_buf.getvalue(), "image/jpeg")},
        headers={"X-Lecturer-Pin": "3358"},
    )
    assert photo_res.status_code == 200, photo_res.text
    p_json = photo_res.json()
    assert p_json["photo_headcount"] == 2
    assert p_json["registered_count"] == 3
    assert p_json["discrepancy"] == 1
    assert p_json["discrepancy_alert"] is True
    assert p_json["model_used"] == "YOLOv8n (person)"

    # Annotated JPEG endpoint serves stored image
    ann_res = client.get(
        f"/api/attendance/lessons/{lesson['id']}/photo-annotated.jpg",
        headers={"X-Lecturer-Pin": "3358"},
    )
    assert ann_res.status_code == 200
    assert ann_res.headers["content-type"] == "image/jpeg"

    # CSV export succeeds
    exp_res = client.get(f"/api/attendance/export?fmt=csv&lesson_id={lesson['id']}", headers=lecturer_headers)
    assert exp_res.status_code == 200
    assert "Dana Cohen" in exp_res.content.decode("utf-8-sig")
