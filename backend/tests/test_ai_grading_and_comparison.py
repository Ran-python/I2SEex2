"""Tests for Assignment-Scoped AI Grading, Strict Peer Comparison Isolation, Cross-Student Matrix, and BYOK Errors."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.ai import AIError


def _create_open_assignment(
    client: TestClient,
    lecturer_headers: dict[str, str],
    *,
    title: str,
    description: str,
) -> dict:
    due = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()
    res = client.post(
        "/api/homework/assignments",
        json={
            "course_id": 1,
            "title": title,
            "description": description,
            "due_date": due,
        },
        headers=lecturer_headers,
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_first_submission_empty_peer_pool_and_strict_assignment_id_isolation(
    client: TestClient,
    lecturer_headers: dict[str, str],
    student_headers: dict[str, str],
    mock_homework_ai: list[dict],
) -> None:
    """TC-HW-04 & TC-HW-05: First submission handles empty peer pool; subsequent comparison is strictly isolated by assignment_id."""
    assign_a = _create_open_assignment(
        client,
        lecturer_headers,
        title="Assignment A: Knapsack Dynamic Programming",
        description="RUBRIC_MARKER_ASSIGNMENT_A: Solve 0/1 Knapsack in O(n*W).",
    )
    assign_b = _create_open_assignment(
        client,
        lecturer_headers,
        title="Assignment B: Dijkstra Shortest Paths",
        description="RUBRIC_MARKER_ASSIGNMENT_B: Implement min-heap Dijkstra.",
    )

    # 1. Bob submits to Assignment B first (contains unique marker CODE_MARKER_BOB_ASSIGN_B)
    res_b = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(assign_b["id"]),
            "student_name": "Bob Levy",
            "code_text": "def CODE_MARKER_BOB_ASSIGN_B(graph, src):\n    return {src: 0}\n",
        },
        headers=student_headers,
    )
    assert res_b.status_code == 200
    assert res_b.json()["design_metrics"]["peers_compared"] == 0

    # 2. TC-HW-04: Alice is the FIRST student submitting to Assignment A -> empty peer pool for Assignment A!
    mock_homework_ai.clear()
    res_a1 = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(assign_a["id"]),
            "student_name": "Alice Mizrahi",
            "code_text": "def CODE_MARKER_ALICE_ASSIGN_A(weights, values, cap):\n    return 100\n",
        },
        headers=student_headers,
    )
    assert res_a1.status_code == 200
    a1_body = res_a1.json()
    assert a1_body["design_metrics"]["peers_compared"] == 0

    prompt_alice = mock_homework_ai[-1]["prompt"]
    assert "RUBRIC_MARKER_ASSIGNMENT_A" in prompt_alice
    assert "No other student submissions exist for this specific assignment yet" in prompt_alice
    # Strict isolation: Bob's Assignment B code & rubric MUST NOT leak into Assignment A!
    assert "CODE_MARKER_BOB_ASSIGN_B" not in prompt_alice
    assert "RUBRIC_MARKER_ASSIGNMENT_B" not in prompt_alice

    # 3. TC-HW-05: Dana submits to Assignment A -> compares strictly against Alice (1 peer in Assignment A), NOT Bob!
    mock_homework_ai.clear()
    res_a2 = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(assign_a["id"]),
            "student_name": "Dana Cohen",
            "code_text": "class DanaKnapsack:\n    def run(self, w, v, c):\n        return 100\n",
        },
        headers=student_headers,
    )
    assert res_a2.status_code == 200
    a2_body = res_a2.json()
    assert a2_body["design_metrics"]["peers_compared"] == 1
    assert "AI Review" in a2_body["student_review_md"]

    prompt_dana = mock_homework_ai[-1]["prompt"]
    assert "CODE_MARKER_ALICE_ASSIGN_A" in prompt_dana
    assert "CODE_MARKER_BOB_ASSIGN_B" not in prompt_dana

    # 4. Dana resubmits to Assignment A -> still compares only against Alice (1 peer), excluding Dana's own prior code!
    mock_homework_ai.clear()
    res_a2_resub = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(assign_a["id"]),
            "student_name": "Dana Cohen",
            "code_text": "class DanaKnapsackV2:\n    def run(self, w, v, c):\n        return 200\n",
        },
        headers=student_headers,
    )
    assert res_a2_resub.status_code == 200
    assert res_a2_resub.json()["design_metrics"]["peers_compared"] == 1
    resub_peers_section = mock_homework_ai[-1]["prompt"].split("=== ANONYMIZED PEER SUBMISSIONS", 1)[1]
    assert "CODE_MARKER_ALICE_ASSIGN_A" in resub_peers_section
    assert "DanaKnapsack:" not in resub_peers_section


def test_lecturer_cross_student_comparison_matrix_threshold_and_scoping(
    client: TestClient,
    lecturer_headers: dict[str, str],
    student_headers: dict[str, str],
    mock_homework_ai: list[dict],
) -> None:
    """TC-HW-08: Cross-student comparison matrix requires >= 2 submissions in that assignment and scopes strictly."""
    assign_a = _create_open_assignment(
        client,
        lecturer_headers,
        title="Matrix Assignment A",
        description="Matrix rubric A",
    )
    assign_b = _create_open_assignment(
        client,
        lecturer_headers,
        title="Matrix Assignment B",
        description="Matrix rubric B",
    )

    # 1 submission in Assignment A and 1 submission in Assignment B
    client.post(
        "/api/homework/submit",
        data={"assignment_id": str(assign_a["id"]), "student_name": "Alice Mizrahi", "code_text": "def alice_a(): pass"},
        headers=student_headers,
    )
    client.post(
        "/api/homework/submit",
        data={"assignment_id": str(assign_b["id"]), "student_name": "Bob Levy", "code_text": "def SECRET_BOB_B(): pass"},
        headers=student_headers,
    )

    # Matrix on Assignment A must fail with 400 because Assignment A only has 1 submission (even though course has 2 total!)
    too_few = client.post(
        "/api/homework/compare",
        json={"assignment_id": assign_a["id"]},
        headers=lecturer_headers,
    )
    assert too_few.status_code == 400
    assert "at least 2 submissions" in too_few.json()["detail"].lower()

    # Add a 2nd submission to Assignment A -> matrix succeeds and excludes Assignment B
    client.post(
        "/api/homework/submit",
        data={"assignment_id": str(assign_a["id"]), "student_name": "Dana Cohen", "code_text": "def dana_a(): pass"},
        headers=student_headers,
    )
    mock_homework_ai.clear()
    matrix_res = client.post(
        "/api/homework/compare",
        json={"assignment_id": assign_a["id"]},
        headers=lecturer_headers,
    )
    assert matrix_res.status_code == 200, matrix_res.text
    m_json = matrix_res.json()
    assert m_json["assignment_id"] == assign_a["id"]
    assert m_json["submission_count"] == 2
    assert "Cross-Student Comparison Matrix" in m_json["comparison_markdown"]
    assert "alice_a" in mock_homework_ai[-1]["prompt"]
    assert "dana_a" in mock_homework_ai[-1]["prompt"]
    assert "SECRET_BOB_B" not in mock_homework_ai[-1]["prompt"]


def test_missing_or_invalid_api_key_returns_clean_handled_error(
    client: TestClient,
    lecturer_headers: dict[str, str],
) -> None:
    """TC-AI-01: Missing or rejected BYOK API key returns clean 400/401 JSON message without crashing (never 500)."""
    assign = _create_open_assignment(
        client,
        lecturer_headers,
        title="Key Error Test Assignment",
        description="Test clean error handling.",
    )

    # 1. Submit homework with NO API key header and no server .env key -> 400 Bad Request
    no_key_res = client.post(
        "/api/homework/submit",
        data={
            "assignment_id": str(assign["id"]),
            "student_name": "Dana Cohen",
            "code_text": "def valid_code_sample():\n    return [1, 2, 3]\n",
        },
        headers={"X-User-Role": "student"},
    )
    assert no_key_res.status_code == 400
    assert "no api key configured" in no_key_res.json()["detail"].lower()

    # 2. Simulate upstream LLM rejecting an invalid API key with AIError(401, ...) -> clean 401 JSON
    with patch(
        "modules.homework.router.generate_text",
        side_effect=AIError(401, "API key not valid. Please pass a valid API key."),
    ):
        bad_key_res = client.post(
            "/api/homework/submit",
            data={
                "assignment_id": str(assign["id"]),
                "student_name": "Dana Cohen",
                "code_text": "def valid_code_sample():\n    return [1, 2, 3]\n",
            },
            headers={
                "X-User-Role": "student",
                "X-AI-Provider": "gemini",
                "X-AI-Api-Key": "AIza-invalid-key",
            },
        )
    assert bad_key_res.status_code == 401
    assert "api key not valid" in bad_key_res.json()["detail"].lower()

    # 3. /api/ai/test without key also returns clean 400 JSON
    test_endpoint_no_key = client.post("/api/ai/test", json={"provider": "openai", "api_key": ""})
    assert test_endpoint_no_key.status_code == 400
