"""Tests for On-the-Spot Polls (Duplicate & Closed Vote Guards) and Live/Offline Comments (Anonymous & Private Scoping)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from modules.roster.models import Student


def test_create_vote_prevent_duplicate_and_close_poll(
    client: TestClient,
    lecturer_headers: dict[str, str],
    seeded_roster: list[Student],
) -> None:
    """TC-POL-01 & TC-POL-02: Create poll, render QR, record votes, block duplicate votes (409), and block closed poll votes (410)."""
    dana, alice, _bob = seeded_roster

    # Lecturer creates a 3-option poll
    create_res = client.post(
        "/api/polls",
        json={
            "course_id": 1,
            "question": "Which design pattern best decouples payment gateways?",
            "options": ["Singleton", "Strategy", "Builder"],
        },
        headers=lecturer_headers,
    )
    assert create_res.status_code == 200, create_res.text
    poll = create_res.json()
    poll_id = poll["id"]
    assert poll["is_active"] is True

    # Poll QR code PNG renders
    qr_res = client.get(f"/api/polls/{poll_id}/qr.png")
    assert qr_res.status_code == 200
    assert qr_res.content.startswith(b"\x89PNG")

    # Dana votes for option 1 ("Strategy")
    vote1 = client.post(
        f"/api/polls/{poll_id}/vote",
        json={"option_index": 1, "student_id": dana.id},
        headers={"X-Device-Fingerprint": "fp-dana-poll-01"},
    )
    assert vote1.status_code == 200
    assert vote1.json()["total_votes"] == 1
    assert vote1.json()["my_vote"] == 1

    # TC-POL-01: Dana attempts to vote a second time (same student_id) -> 409 Conflict
    dup_by_student = client.post(
        f"/api/polls/{poll_id}/vote",
        json={"option_index": 0, "student_id": dana.id},
        headers={"X-Device-Fingerprint": "fp-different-browser-99"},
    )
    assert dup_by_student.status_code == 409

    # QR-scanned voter without student_id votes once -> 200 OK, then second attempt on same fingerprint -> 409 Conflict
    qr_vote = client.post(
        f"/api/polls/{poll_id}/vote",
        json={"option_index": 1},
        headers={"X-Device-Fingerprint": "fp-qr-phone-02"},
    )
    assert qr_vote.status_code == 200
    assert qr_vote.json()["total_votes"] == 2
    strategy_row = next(r for r in qr_vote.json()["results"] if r["index"] == 1)
    assert strategy_row["votes"] == 2
    assert strategy_row["percentage"] == 100

    dup_by_fp = client.post(
        f"/api/polls/{poll_id}/vote",
        json={"option_index": 2},
        headers={"X-Device-Fingerprint": "fp-qr-phone-02"},
    )
    assert dup_by_fp.status_code == 409

    # TC-POL-02: Lecturer closes poll -> subsequent student vote is rejected with 410 Gone
    closed = client.patch(
        f"/api/polls/{poll_id}/toggle",
        json={"is_active": False},
        headers=lecturer_headers,
    )
    assert closed.status_code == 200
    assert closed.json()["is_active"] is False

    late_vote = client.post(
        f"/api/polls/{poll_id}/vote",
        json={"option_index": 0},
        headers={"X-Device-Fingerprint": "fp-bob-poll-03"},
    )
    assert late_vote.status_code == 410


def test_public_private_and_anonymous_comments_visibility_and_replies(
    client: TestClient,
    lecturer_headers: dict[str, str],
    student_headers: dict[str, str],
    seeded_roster: list[Student],
) -> None:
    """TC-COM-01: Public comments show to all; private + anonymous comments preserve author ownership while masking identity."""
    dana, alice, _bob = seeded_roster

    # 1. Alice posts a public named question
    pub_res = client.post(
        "/api/comments",
        json={
            "course_id": 1,
            "student_id": alice.id,
            "author_name": alice.full_name,
            "is_anonymous": False,
            "visibility": "public",
            "content": "Will Dependency Injection be on the midterm?",
        },
        headers=student_headers,
    )
    assert pub_res.status_code == 200

    # 2. Dana posts an ANONYMOUS + PRIVATE (Lecturer-Only) question
    priv_res = client.post(
        "/api/comments",
        json={
            "course_id": 1,
            "student_id": dana.id,
            "author_name": dana.full_name,
            "is_anonymous": True,
            "visibility": "private",
            "content": "Could you slow down slightly during the recursion proof?",
        },
        headers=student_headers,
    )
    assert priv_res.status_code == 200
    priv_id = priv_res.json()["id"]
    assert priv_res.json()["author_name"] == "Anonymous Student (You)"
    assert priv_res.json()["is_mine"] is True

    # 3. Lecturer views all comments: sees both, but Dana's anonymous identity is masked as "Anonymous Student"
    lec_feed = client.get(
        "/api/comments?course_id=1&view_role=lecturer",
        headers=lecturer_headers,
    ).json()
    assert len(lec_feed) == 2
    lec_priv = next(c for c in lec_feed if c["id"] == priv_id)
    assert lec_priv["author_name"] == "Anonymous Student"
    assert lec_priv["student_id"] is None

    # Lecturer replies and marks resolved
    reply_res = client.patch(
        f"/api/comments/{priv_id}",
        json={"lecturer_reply": "Thank you for flagging! I will recap the base case next slide.", "resolved": True},
        headers=lecturer_headers,
    )
    assert reply_res.status_code == 200
    assert reply_res.json()["resolved"] is True

    # 4. Alice (another student) queries comments -> sees ONLY the public comment, NEVER Dana's private comment
    alice_feed = client.get(
        f"/api/comments?course_id=1&view_role=student&student_id={alice.id}",
        headers=student_headers,
    ).json()
    assert len(alice_feed) == 1
    assert alice_feed[0]["content"] == "Will Dependency Injection be on the midterm?"

    # 5. Dana (the anonymous author) queries comments -> sees BOTH the public comment AND her own private thread + lecturer reply!
    dana_feed = client.get(
        f"/api/comments?course_id=1&view_role=student&student_id={dana.id}",
        headers=student_headers,
    ).json()
    assert len(dana_feed) == 2
    dana_priv = next(c for c in dana_feed if c["id"] == priv_id)
    assert dana_priv["author_name"] == "Anonymous Student (You)"
    assert dana_priv["lecturer_reply"] == "Thank you for flagging! I will recap the base case next slide."
