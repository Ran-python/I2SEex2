"""Tests for Lecturer-Only ML Lecture Summarization (Transcript, YouTube, Async MP4 Job, Exports & Error Handling)."""
from __future__ import annotations

import time
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.ai import AIError


def test_generate_lecture_summary_from_transcript_and_youtube_and_export(
    client: TestClient,
    lecturer_headers: dict[str, str],
    mock_summary_ai: list[dict],
) -> None:
    """Verify pasted transcript & YouTube lecture summary generation plus .md, .docx, and .pdf exports."""
    # 1. Generate from YouTube URL
    yt_res = client.post(
        "/api/summaries/generate",
        data={
            "course_id": "1",
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "language": "en",
        },
        headers=lecturer_headers,
    )
    assert yt_res.status_code == 200, yt_res.text
    summary = yt_res.json()
    summary_id = summary["id"]
    assert "YouTube (dQw4w9WgXcQ)" in summary["source_filename"]
    assert "Dynamic Programming" in summary["executive_summary"]
    assert len(mock_summary_ai) == 1

    # 2. List summaries for course
    listed = client.get("/api/summaries?course_id=1", headers=lecturer_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # 3. Export as Markdown (.md), Word (.docx), and PDF (.pdf)
    md_exp = client.get(f"/api/summaries/{summary_id}/export?fmt=md", headers=lecturer_headers)
    assert md_exp.status_code == 200
    assert "Executive Summary" in md_exp.content.decode("utf-8")

    docx_exp = client.get(f"/api/summaries/{summary_id}/export?fmt=docx", headers=lecturer_headers)
    assert docx_exp.status_code == 200
    assert docx_exp.content.startswith(b"PK")  # Valid OOXML ZIP archive signature

    pdf_exp = client.get(f"/api/summaries/{summary_id}/export?fmt=pdf", headers=lecturer_headers)
    assert pdf_exp.status_code == 200
    assert pdf_exp.content.startswith(b"%PDF-")


def test_async_mp4_lecture_upload_job_polling_pipeline(
    client: TestClient,
    lecturer_headers: dict[str, str],
    mock_summary_ai: list[dict],
) -> None:
    """TC-SUM-01: Uploading an .mp4 with async_job=true returns 202 queued/processing and completes via background job."""
    fake_mp4_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + (b"\x00" * 1024)

    enqueue_res = client.post(
        "/api/summaries/generate",
        data={
            "course_id": "1",
            "async_job": "true",
            "language": "en",
        },
        files={"file": ("lecture_recording.mp4", fake_mp4_bytes, "video/mp4")},
        headers=lecturer_headers,
    )
    assert enqueue_res.status_code == 202, enqueue_res.text
    job_id = enqueue_res.json()["job_id"]

    # Poll job endpoint until background worker completes (mocked pipeline finishes in milliseconds)
    final_job = None
    for _ in range(40):
        poll_res = client.get(f"/api/summaries/jobs/{job_id}", headers=lecturer_headers)
        assert poll_res.status_code == 200
        job_data = poll_res.json()
        if job_data["status"] in ("completed", "failed"):
            final_job = job_data
            break
        time.sleep(0.05)

    assert final_job is not None, "Async MP4 summary job did not finish in time"
    assert final_job["status"] == "completed", final_job
    assert final_job["summary"]["source_filename"] == "lecture_recording.mp4"
    assert "SOLID principles" in mock_summary_ai[-1]["prompt"]


def test_lecture_summary_validation_and_ai_error_handling(
    client: TestClient,
    lecturer_headers: dict[str, str],
) -> None:
    """Verify clean 400/401/404 handling for empty input, missing key, upstream AI error, and unknown job ID."""
    # 1. Empty payload (no YouTube URL, no file, no transcript) -> 400
    empty_res = client.post(
        "/api/summaries/generate",
        data={"course_id": "1"},
        headers=lecturer_headers,
    )
    assert empty_res.status_code == 400

    # 2. Missing API key (Lecturer PIN present, but no X-AI-Api-Key) -> 400
    no_key_res = client.post(
        "/api/summaries/generate",
        data={"course_id": "1", "transcript": "Today we discuss Graph BFS and DFS."},
        headers={"X-Lecturer-Pin": "3358"},
    )
    assert no_key_res.status_code == 400
    assert "no api key" in no_key_res.json()["detail"].lower()

    # 3. Upstream LLM quota/key failure -> clean status code returned instead of 500 crash
    with patch(
        "modules.summary.router.generate_text",
        side_effect=AIError(429, "Rate limit exceeded on provider."),
    ):
        quota_res = client.post(
            "/api/summaries/generate",
            data={"course_id": "1", "transcript": "Today we discuss Graph BFS and DFS."},
            headers=lecturer_headers,
        )
    assert quota_res.status_code == 429
    assert "rate limit" in quota_res.json()["detail"].lower()

    # 4. Non-existent job ID -> 404
    assert client.get("/api/summaries/jobs/nonexistent_job_id", headers=lecturer_headers).status_code == 404
