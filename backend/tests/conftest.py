"""Shared pytest fixtures: isolated SQLite DB, FastAPI TestClient, role headers, and mocked AI/Vision services."""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Iterator
from unittest.mock import patch

import pytest
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

# 1. Ensure backend/ is importable whether pytest is invoked from repo root or ./backend
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# 2. Force isolated temp SQLite env BEFORE importing backend config/database/app
#    so backend/.env (e.g. Neon PostgreSQL or personal API keys) is NEVER touched!
_BOOTSTRAP_TMP = Path(tempfile.mkdtemp(prefix="classpulse_pytest_boot_"))
_BOOTSTRAP_DB = _BOOTSTRAP_TMP / "bootstrap.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_BOOTSTRAP_DB.as_posix()}"
os.environ["DATABASE_PATH"] = str(_BOOTSTRAP_DB)
os.environ["LECTURER_PIN"] = "3358"
os.environ["GEMINI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

import app as backend_app  # noqa: E402
from core import config  # noqa: E402
from core import database as db_module  # noqa: E402
from core.database import Base, get_db  # noqa: E402
from core.vision import PersonDetectionResult  # noqa: E402
from modules.homework import router as homework_router  # noqa: E402
from modules.roster.models import Course, Student  # noqa: E402
from modules.summary import router as summary_router  # noqa: E402
from modules.summary.audio_pipeline import AudioPipelineResult, TranscriptSegment  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_ai_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Guarantee deterministic Lecturer PIN and zero ambient server API keys unless explicitly set in a test."""
    monkeypatch.setattr(config, "LECTURER_PIN", "3358")
    monkeypatch.setattr(config, "GEMINI_API_KEY", None)
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", None)
    monkeypatch.setattr(config, "OPENAI_API_KEY", None)


@pytest.fixture()
def db_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Session]:
    """Provide a brand-new, isolated SQLite database per test function and wire all app DB references to it."""
    db_file = tmp_path / "isolated_test.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _enable_sqlite_fk(dbapi_conn, _record) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=True, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    # Patch engine & SessionLocal everywhere it was imported so both Depends(get_db)
    # and direct `with SessionLocal() as db:` calls use strictly this isolated test DB.
    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(homework_router, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(summary_router, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(backend_app, "init_db", lambda: None)

    def _override_get_db() -> Iterator[Session]:
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    backend_app.app.dependency_overrides[get_db] = _override_get_db

    # Seed default course
    with TestingSessionLocal() as seed_db:
        seed_db.add(Course(id=1, name="Introduction to Software Engineering"))
        seed_db.commit()

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        backend_app.app.dependency_overrides.clear()
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Iterator[TestClient]:
    """FastAPI TestClient bound to the isolated SQLite test database."""
    with TestClient(backend_app.app) as test_client:
        yield test_client


@pytest.fixture()
def seeded_roster(db_session: Session) -> list[Student]:
    """Seed three enrolled students into Course #1."""
    students = [
        Student(
            course_id=1,
            full_name="Dana Cohen",
            id_number="301112223",
            email="dana@ariel.ac.il",
            in_roster=True,
            is_present=False,
        ),
        Student(
            course_id=1,
            full_name="Alice Mizrahi",
            id_number="302223334",
            email="alice@ariel.ac.il",
            in_roster=True,
            is_present=False,
        ),
        Student(
            course_id=1,
            full_name="Bob Levy",
            id_number="303334445",
            email="bob@ariel.ac.il",
            in_roster=True,
            is_present=False,
        ),
    ]
    db_session.add_all(students)
    db_session.commit()
    for s in students:
        db_session.refresh(s)
    return students


@pytest.fixture()
def lecturer_headers() -> dict[str, str]:
    """Authenticated Lecturer headers (PIN 3358 + BYOK test key)."""
    return {
        "X-Lecturer-Pin": "3358",
        "X-User-Role": "lecturer",
        "X-AI-Provider": "gemini",
        "X-AI-Api-Key": "mock-test-gemini-key",
    }


@pytest.fixture()
def student_headers() -> dict[str, str]:
    """Standard Student headers (non-lecturer PIN/role + unique device identity + BYOK test key)."""
    return {
        "X-Lecturer-Pin": "student-locked",
        "X-User-Role": "student",
        "X-Device-Fingerprint": "fp-student-device-alpha-001",
        "X-Device-Id": "device-alpha-001",
        "X-AI-Provider": "gemini",
        "X-AI-Api-Key": "mock-test-gemini-key",
    }


@pytest.fixture()
def mock_homework_ai():
    """Mock LLM calls in modules.homework.router.generate_text and record prompts for scoping assertions."""
    recorded_calls: list[dict] = []

    def _fake_generate_text(ai_cfg, *, prompt: str, system_prompt: str | None = None, max_tokens: int = 4096):
        recorded_calls.append(
            {
                "provider": ai_cfg.provider,
                "api_key": ai_cfg.api_key,
                "model": ai_cfg.model,
                "prompt": prompt,
                "system_prompt": system_prompt or "",
            }
        )
        # Cross-student comparison matrix call vs. individual submission review call
        if system_prompt and "Cross-Student Homework Comparison Audit" in system_prompt:
            return (
                "## Cross-Student Comparison Matrix\n| Student | Architecture | Score |\n|---|---|---|\n| Alice | Clean OOP | 95 |",
                ai_cfg.model or "gemini-2.5-flash",
            )

        payload = json.dumps(
            {
                "score_estimate": 92,
                "architecture_pattern": "Modular Strategy & Factory OOP",
                "strengths": ["Clean SOLID separation", "Comprehensive edge-case guards"],
                "improvements": ["Add type annotations to helper functions"],
                "student_review_md": "### AI Review\nStrong modular implementation compared against class peers in this assignment.",
                "lecturer_audit_md": "### Lecturer Audit\nMeets rubric specifications with distinct design.",
            }
        )
        return payload, ai_cfg.model or "gemini-2.5-flash"

    with patch("modules.homework.router.generate_text", side_effect=_fake_generate_text):
        yield recorded_calls


@pytest.fixture()
def mock_summary_ai():
    """Mock LLM, YouTube transcript, and FFmpeg MP4 audio pipeline in modules.summary.router."""
    recorded: list[dict] = []

    def _fake_summary_llm(ai_cfg, prompt: str = "", system_prompt: str | None = None, max_tokens: int = 8192):
        recorded.append({"provider": ai_cfg.provider, "prompt": prompt})
        report_json = json.dumps(
            {
                "executive_summary": "Covered Dynamic Programming, optimal substructure, and memoization.",
                "pedagogical_evaluation": "[00:05:00] Clear pacing, strong concrete knapsack trace.",
                "points_to_preserve": "• Step-by-step recurrence derivation on the board.",
                "points_for_improvement": "• Pause for student questions before complexity analysis.",
                "action_items": "1. Practice bottom-up tabulation on Longest Common Subsequence.",
            }
        )
        return report_json, ai_cfg.model or "gemini-2.5-flash"

    def _fake_yt_transcript(url: str):
        return "dQw4w9WgXcQ", "[00:00:10] Welcome to Software Engineering Lecture 4 on Design Patterns."

    def _fake_audio_pipeline(*, input_media_path: Path, original_filename: str, ai_cfg, language=None, progress_callback=None):
        if progress_callback:
            progress_callback("🎵 Mocked FFmpeg 16 kHz mono extraction & STT complete")
        return AudioPipelineResult(
            formatted_transcript=(
                "[00:00:00] Today we study SOLID principles and Dependency Injection.\n"
                "[00:00:30] Notice how interfaces decouple domain services from persistence."
            ),
            plain_transcript=(
                "Today we study SOLID principles and Dependency Injection. "
                "Notice how interfaces decouple domain services from persistence."
            ),
            segments=[
                TranscriptSegment(start_sec=0.0, end_sec=30.0, text="Today we study SOLID principles and Dependency Injection."),
                TranscriptSegment(start_sec=30.0, end_sec=90.0, text="Notice how interfaces decouple domain services from persistence."),
            ],
            duration_sec=180.0,
            extracted_audio_bytes=512_000,
            chunk_count=1,
        )

    with (
        patch("modules.summary.router.generate_text", side_effect=_fake_summary_llm),
        patch("modules.summary.router.fetch_youtube_transcript", side_effect=_fake_yt_transcript),
        patch("modules.summary.router.process_media_file_to_transcript", side_effect=_fake_audio_pipeline),
    ):
        yield recorded


@pytest.fixture()
def mock_yolo_vision():
    """Mock YOLOv8 person detection in core.vision.detect_people_in_photo for instant offline execution."""
    img = Image.new("RGB", (320, 200), color=(24, 32, 48))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    jpeg_bytes = buf.getvalue()
    b64_url = "data:image/jpeg;base64," + base64.b64encode(jpeg_bytes).decode("ascii")

    fake_result = PersonDetectionResult(
        headcount=2,
        avg_confidence=0.91,
        detections=[
            {"index": 1, "confidence": 0.94, "bbox": [20, 30, 110, 180]},
            {"index": 2, "confidence": 0.88, "bbox": [150, 35, 240, 182]},
        ],
        annotated_jpeg_bytes=jpeg_bytes,
        annotated_data_url=b64_url,
        summary="YOLOv8 detected 2 people (average confidence: 91%).",
    )
    with patch("core.vision.detect_people_in_photo", return_value=fake_result) as mocked:
        yield mocked
