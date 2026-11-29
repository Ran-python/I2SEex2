"""Assignments, Deadline-Enforced Submissions & Assignment-Scoped AI Review API."""
from __future__ import annotations

import io
import json
import re
import urllib.request
import zipfile
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import config
from core.ai import AIError, extract_ai_config, extract_json_object, generate_text
from core.database import SessionLocal, get_db
from modules.homework.models import Assignment, HomeworkSubmission, ensure_utc, now_utc
from modules.roster.service import clean_text, resolve_course

router = APIRouter(tags=["homework"])

CODE_EXTENSIONS = (
    ".py", ".java", ".c", ".cpp", ".cc", ".h", ".hpp", ".cs", ".js", ".jsx",
    ".ts", ".tsx", ".go", ".rs", ".rb", ".php", ".kt", ".swift", ".sql",
    ".html", ".css", ".json", ".yaml", ".yml", ".md", ".txt", ".sh",
)


class AssignmentCreateRequest(BaseModel):
    course_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    due_date: datetime


class AssignmentUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    due_date: datetime | None = None


class CompareAssignmentRequest(BaseModel):
    assignment_id: int


def _is_lecturer_request(request: Request) -> bool:
    role_hint = (
        request.headers.get("x-user-role")
        or request.query_params.get("view_role")
        or ""
    ).strip().lower()
    if role_hint == "student":
        return False
    pin = (request.headers.get("x-lecturer-pin") or request.query_params.get("pin") or "").strip()
    return pin == config.LECTURER_PIN


def require_lecturer_assignment_access(request: Request) -> None:
    """Enforce Lecturer-only access (reject student or unauthenticated requests with 403)."""
    if not _is_lecturer_request(request):
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Only lecturers can create or manage assignments.",
        )


def _matches_student(
    sub: HomeworkSubmission,
    student_id: int | None,
    student_name: str | None,
) -> bool:
    if student_id is not None and sub.student_id is not None and sub.student_id == student_id:
        return True
    s_name = (student_name or "").strip().lower()
    if s_name and sub.student_name.strip().lower() == s_name:
        return True
    return False


def _extract_zip_bytes(raw_bytes: bytes, max_chars: int = 35000) -> str:
    parts = []
    total_len = 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            for info in zf.infolist():
                if info.is_dir() or info.file_size > 250_000:
                    continue
                lower = info.filename.lower()
                if any(skip in lower for skip in ("node_modules/", ".git/", "__pycache__/", ".venv/", "dist/", "build/")):
                    continue
                if not lower.endswith(CODE_EXTENSIONS):
                    continue
                try:
                    text = zf.read(info.filename).decode("utf-8", errors="replace").strip()
                except Exception:
                    continue
                if not text:
                    continue
                snippet = f"// --- File: {info.filename} ---\n{text}\n"
                parts.append(snippet)
                total_len += len(snippet)
                if total_len >= max_chars:
                    break
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read ZIP archive: {exc}") from exc
    return "\n".join(parts)[:max_chars]


def _extract_pdf_fallback(raw_bytes: bytes, max_chars: int = 25000) -> str:
    """Extract readable ASCII/UTF-8 text strings from a PDF buffer without heavy external binaries."""
    text_chunks = re.findall(rb"[\x20-\x7e\r\n\t]{4,}", raw_bytes)
    joined = b"\n".join(text_chunks).decode("latin-1", errors="ignore")
    return joined[:max_chars]


def _fetch_github_repo(url: str) -> tuple[str, str]:
    cleaned = url.strip().rstrip("/")
    match = re.search(r"github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)", cleaned)
    if not match:
        raise HTTPException(
            status_code=422,
            detail="Invalid GitHub repository URL. Expected format: https://github.com/owner/repo",
        )
    owner, repo = match.group(1), match.group(2).removesuffix(".git")
    zip_url = f"https://api.github.com/repos/{owner}/{repo}/zipball"
    req = urllib.request.Request(
        zip_url,
        headers={"User-Agent": "ClassPulse-HomeworkReviewer/2.0", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw_zip = resp.read()
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not download GitHub repository '{owner}/{repo}' (make sure it is public): {exc}",
        ) from exc

    extracted = _extract_zip_bytes(raw_zip)
    if not extracted:
        raise HTTPException(
            status_code=400,
            detail=f"No readable source code files found in GitHub repository '{owner}/{repo}'.",
        )
    return f"github.com/{owner}/{repo}", extracted


HOMEWORK_REVIEW_SYSTEM_PROMPT = """You are a senior Software Engineering & OOP professor reviewing a university student's homework submission.
You are given the assignment's instructions/rubric (if provided), the student's submitted code/document, AND an anonymized summary of other peer submissions in the exact same assignment.

Return ONLY a valid JSON object with the exact following keys:
{
  "score_estimate": <integer 0-100>,
  "architecture_pattern": "<short description of architecture/design pattern used, e.g. 'Modular MVC / Clean OOP' or 'Monolithic Script'>",
  "strengths": ["<strength 1>", "<strength 2>", "<strength 3>"],
  "improvements": ["<improvement 1>", "<improvement 2>", "<improvement 3>"],
  "student_review_md": "Comprehensive Markdown review addressed to the student covering: (1) Correctness & Completeness against the assignment instructions, (2) OOP & Software Engineering Design Principles (SOLID, modularity, encapsulation), (3) Code Quality & Edge Cases, and (4) Constructive Anonymized Comparison to Class Peers in this specific assignment (how their approach, complexity, and structure compare to other submissions for this assignment without revealing any peer names or raw peer code).",
  "lecturer_audit_md": "Detailed technical audit for the lecturer covering: (1) Grading Rubric Breakdown, (2) Architectural Strengths & Weaknesses, (3) Comparison against specific peer submissions in this assignment, and (4) Any notable implementation choices or similarity observations."
}"""


# ==============================================================================
# Assignments Endpoints (mounted under both /api/homework/assignments & /api/assignments)
# ==============================================================================
@router.post(
    "/api/homework/assignments",
    status_code=201,
    dependencies=[Depends(require_lecturer_assignment_access)],
)
@router.post(
    "/api/assignments",
    status_code=201,
    dependencies=[Depends(require_lecturer_assignment_access)],
    include_in_schema=False,
)
def create_assignment(
    payload: AssignmentCreateRequest,
    db: Session = Depends(get_db),
):
    course = resolve_course(db, payload.course_id)
    title = clean_text(payload.title)
    if not title:
        raise HTTPException(status_code=422, detail="Assignment title is required.")

    due_utc = ensure_utc(payload.due_date)
    if due_utc is None:
        raise HTTPException(status_code=422, detail="Valid assignment due_date is required.")

    desc = (payload.description or "").strip() or None

    assignment = Assignment(
        course_id=course.id,
        title=title,
        description=desc,
        due_date=due_utc,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment.to_dict(submission_count=0, average_score=None, my_submission=None)


@router.get("/api/homework/assignments")
@router.get("/api/assignments", include_in_schema=False)
def list_assignments(
    request: Request,
    course_id: int | None = Query(default=None),
    student_id: int | None = Query(default=None),
    student_name: str | None = Query(default=None),
    view_role: str = Query(default="student"),
    db: Session = Depends(get_db),
):
    course = resolve_course(db, course_id)
    is_lecturer = _is_lecturer_request(request) and view_role == "lecturer"

    assignments = db.scalars(
        select(Assignment)
        .where(Assignment.course_id == course.id)
        .order_by(Assignment.due_date.asc(), Assignment.id.desc())
    ).all()

    assignment_ids = [a.id for a in assignments]
    subs_by_assignment: dict[int, list[HomeworkSubmission]] = {aid: [] for aid in assignment_ids}
    if assignment_ids:
        all_subs = db.scalars(
            select(HomeworkSubmission)
            .where(HomeworkSubmission.assignment_id.in_(assignment_ids))
            .order_by(HomeworkSubmission.created_at.desc(), HomeworkSubmission.id.desc())
        ).all()
        for sub in all_subs:
            subs_by_assignment.setdefault(sub.assignment_id, []).append(sub)

    items = []
    for a in assignments:
        subs = subs_by_assignment.get(a.id, [])
        my_sub_obj = next(
            (s for s in subs if _matches_student(s, student_id, student_name)),
            None,
        )
        my_sub_dict = my_sub_obj.to_dict(include_code_and_audit=False) if my_sub_obj else None

        if is_lecturer:
            scores = [s.score_estimate for s in subs if s.score_estimate is not None]
            avg = round(sum(scores) / len(scores)) if scores else None
            items.append(
                a.to_dict(
                    submission_count=len(subs),
                    average_score=avg,
                    my_submission=my_sub_dict,
                )
            )
        else:
            items.append(a.to_dict(my_submission=my_sub_dict))

    # Sort open assignments first (soonest deadline first), then closed assignments (most recent first)
    open_items = [item for item in items if item["is_open"]]
    closed_items = [item for item in reversed(items) if not item["is_open"]]

    return {
        "course": course.to_dict(),
        "assignments": open_items + closed_items,
    }


@router.patch(
    "/api/homework/assignments/{assignment_id}",
    dependencies=[Depends(require_lecturer_assignment_access)],
)
@router.patch(
    "/api/assignments/{assignment_id}",
    dependencies=[Depends(require_lecturer_assignment_access)],
    include_in_schema=False,
)
def update_assignment(
    assignment_id: int,
    payload: AssignmentUpdateRequest,
    db: Session = Depends(get_db),
):
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")

    if payload.title is not None:
        cleaned_title = clean_text(payload.title)
        if not cleaned_title:
            raise HTTPException(status_code=422, detail="Assignment title cannot be empty.")
        assignment.title = cleaned_title
    if payload.description is not None:
        assignment.description = payload.description.strip() or None
    if payload.due_date is not None:
        due_utc = ensure_utc(payload.due_date)
        if due_utc is None:
            raise HTTPException(status_code=422, detail="Invalid due_date.")
        assignment.due_date = due_utc

    db.commit()
    db.refresh(assignment)

    subs = db.scalars(
        select(HomeworkSubmission).where(HomeworkSubmission.assignment_id == assignment.id)
    ).all()
    scores = [s.score_estimate for s in subs if s.score_estimate is not None]
    avg = round(sum(scores) / len(scores)) if scores else None
    return assignment.to_dict(submission_count=len(subs), average_score=avg)


@router.delete(
    "/api/homework/assignments/{assignment_id}",
    dependencies=[Depends(require_lecturer_assignment_access)],
)
@router.delete(
    "/api/assignments/{assignment_id}",
    dependencies=[Depends(require_lecturer_assignment_access)],
    include_in_schema=False,
)
def delete_assignment(assignment_id: int, db: Session = Depends(get_db)):
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    db.delete(assignment)
    db.commit()
    return {"ok": True}


# ==============================================================================
# Submissions & Assignment-Scoped AI Grading / Peer Comparison
# ==============================================================================
@router.get("/api/homework/submissions")
def list_submissions(
    request: Request,
    course_id: int | None = Query(default=None),
    assignment_id: int | None = Query(default=None),
    student_name: str | None = Query(default=None),
    student_id: int | None = Query(default=None),
    view_role: str = Query(default="student"),
    db: Session = Depends(get_db),
):
    course = resolve_course(db, course_id)
    is_lecturer = _is_lecturer_request(request) and view_role == "lecturer"

    stmt = select(HomeworkSubmission).where(HomeworkSubmission.course_id == course.id)
    selected_assignment: Assignment | None = None
    if assignment_id is not None:
        selected_assignment = db.get(Assignment, assignment_id)
        if selected_assignment is None or selected_assignment.course_id != course.id:
            raise HTTPException(status_code=404, detail="Assignment not found.")
        stmt = stmt.where(HomeworkSubmission.assignment_id == assignment_id)

    filtered = db.scalars(
        stmt.order_by(HomeworkSubmission.created_at.desc(), HomeworkSubmission.id.desc())
    ).all()

    scores = [s.score_estimate for s in filtered if s.score_estimate is not None]
    avg_score = round(sum(scores) / len(scores)) if scores else None

    if is_lecturer:
        visible = [s.to_dict(include_code_and_audit=True) for s in filtered]
    else:
        # Students only see their own submission(s) — never other students' code or lecturer audits
        visible = [
            s.to_dict(include_code_and_audit=False)
            for s in filtered
            if _matches_student(s, student_id, student_name)
        ]

    return {
        "course": course.to_dict(),
        "assignment": (
            selected_assignment.to_dict(
                submission_count=len(filtered) if is_lecturer else None,
                average_score=avg_score if is_lecturer else None,
            )
            if selected_assignment
            else None
        ),
        "class_stats": {
            "total_submissions": len(filtered) if is_lecturer else len(visible),
            "average_score": avg_score if is_lecturer else None,
        },
        "submissions": visible,
    }


@router.post("/api/homework/submit")
def submit_homework(
    request: Request,
    assignment_id: int = Form(...),
    student_name: str = Form(...),
    student_id: int | None = Form(default=None),
    github_url: str | None = Form(default=None),
    code_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
):
    s_name = clean_text(student_name)
    if not s_name or len(s_name) < 2:
        raise HTTPException(status_code=422, detail="Please enter the student's name.")

    # 1. Validate assignment & enforce deadline in a short-lived DB session
    with SessionLocal() as db:
        assignment = db.get(Assignment, assignment_id)
        if assignment is None:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        due_utc = ensure_utc(assignment.due_date)
        if due_utc is None or now_utc() > due_utc:
            raise HTTPException(status_code=400, detail="Submission deadline has passed.")

        course_id = assignment.course_id
        course_name = assignment.course.name if assignment.course else "Course"
        assign_title = assignment.title
        assign_description = assignment.description or ""

        # Strictly query ONLY peer submissions belonging to this exact assignment_id
        same_assignment_subs = db.scalars(
            select(HomeworkSubmission)
            .where(HomeworkSubmission.assignment_id == assignment.id)
            .order_by(HomeworkSubmission.id.desc())
            .limit(12)
        ).all()

        peer_context_lines = []
        for peer in same_assignment_subs:
            if _matches_student(peer, student_id, s_name):
                continue
            metrics = peer.design_metrics
            arch = metrics.get("architecture_pattern") or "Standard implementation"
            peer_snippet = peer.extracted_content[:1200]
            peer_idx = len(peer_context_lines) + 1
            peer_context_lines.append(
                f"--- Peer Submission #{peer_idx} (Score: {peer.score_estimate or 'N/A'}, Architecture: {arch}) ---\n"
                f"{peer_snippet}\n"
            )
            if len(peer_context_lines) >= 8:
                break

    # 2. Extract submitted code/content outside of any open DB transaction
    submission_type = "code"
    source_label = "Pasted Code"
    extracted_content = (code_text or "").strip()

    if github_url and github_url.strip():
        submission_type = "github"
        source_label, gh_code = _fetch_github_repo(github_url.strip())
        extracted_content = f"{extracted_content}\n\n{gh_code}".strip()
    elif file is not None and file.filename:
        submission_type = "file"
        source_label = file.filename
        raw_bytes = file.file.read()
        lower = file.filename.lower()
        if lower.endswith(".zip"):
            file_code = _extract_zip_bytes(raw_bytes)
        elif lower.endswith(".pdf"):
            file_code = _extract_pdf_fallback(raw_bytes)
        else:
            file_code = raw_bytes.decode("utf-8", errors="replace").strip()
        extracted_content = f"{extracted_content}\n\n{file_code}".strip()

    if not extracted_content or len(extracted_content) < 10:
        raise HTTPException(
            status_code=422,
            detail="Please upload a code/ZIP/text file, enter a public GitHub repository URL, or paste your code.",
        )

    peer_block = (
        "\n".join(peer_context_lines)
        if peer_context_lines
        else "No other student submissions exist for this specific assignment yet (this is the first submission for this assignment)."
    )
    instructions_block = (
        f"Assignment Instructions / Rubric:\n{assign_description}\n\n"
        if assign_description
        else ""
    )

    user_prompt = (
        f"Course: {course_name}\n"
        f"Assignment: {assign_title} (ID: {assignment_id})\n"
        f"{instructions_block}"
        f"Student: {s_name}\n"
        f"Source: {source_label}\n\n"
        f"=== THIS STUDENT'S SUBMISSION ===\n{extracted_content[:30000]}\n\n"
        f"=== ANONYMIZED PEER SUBMISSIONS FOR THIS EXACT ASSIGNMENT ({len(peer_context_lines)} peers) ===\n{peer_block}\n\n"
        "Analyze this submission thoroughly against the assignment requirements, compare it strictly against peers in this assignment, and return the JSON object."
    )

    try:
        ai_cfg = extract_ai_config(request)
        raw_reply, model_used = generate_text(
            ai_cfg,
            prompt=user_prompt,
            system_prompt=HOMEWORK_REVIEW_SYSTEM_PROMPT,
            max_tokens=4096,
        )
    except AIError as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    parsed = extract_json_object(raw_reply)
    raw_score = parsed.get("score_estimate")
    try:
        score = max(0, min(100, int(raw_score))) if raw_score is not None else 88
    except Exception:
        score = 88

    student_md = str(parsed.get("student_review_md") or raw_reply).strip()
    lecturer_md = str(parsed.get("lecturer_audit_md") or student_md).strip()
    metrics = {
        "architecture_pattern": str(parsed.get("architecture_pattern") or "Modular Design"),
        "strengths": parsed.get("strengths") if isinstance(parsed.get("strengths"), list) else [],
        "improvements": parsed.get("improvements") if isinstance(parsed.get("improvements"), list) else [],
        "ai_model": f"{ai_cfg.provider.upper()} ({model_used})",
        "peers_compared": len(peer_context_lines),
    }

    # 3. Persist (insert or update existing submission before deadline) in a fresh short-lived DB session
    with SessionLocal() as db:
        assignment = db.get(Assignment, assignment_id)
        if assignment is None:
            raise HTTPException(status_code=404, detail="Assignment not found.")
        due_utc = ensure_utc(assignment.due_date)
        if due_utc is None or now_utc() > due_utc:
            raise HTTPException(status_code=400, detail="Submission deadline has passed.")

        existing_subs = db.scalars(
            select(HomeworkSubmission).where(HomeworkSubmission.assignment_id == assignment.id)
        ).all()
        existing = next((s for s in existing_subs if _matches_student(s, student_id, s_name)), None)

        if existing is not None:
            existing.student_id = student_id if student_id is not None else existing.student_id
            existing.student_name = s_name
            existing.submission_type = submission_type
            existing.source_label = source_label
            existing.extracted_content = extracted_content[:40000]
            existing.score_estimate = score
            existing.student_review_md = student_md
            existing.lecturer_audit_md = lecturer_md
            existing.design_metrics_json = json.dumps(metrics, ensure_ascii=False)
            existing.created_at = now_utc()
            submission = existing
        else:
            submission = HomeworkSubmission(
                course_id=course_id,
                assignment_id=assignment.id,
                student_id=student_id,
                student_name=s_name,
                submission_type=submission_type,
                source_label=source_label,
                extracted_content=extracted_content[:40000],
                score_estimate=score,
                student_review_md=student_md,
                lecturer_audit_md=lecturer_md,
                design_metrics_json=json.dumps(metrics, ensure_ascii=False),
            )
            db.add(submission)

        db.commit()
        db.refresh(submission)
        return submission.to_dict(include_code_and_audit=_is_lecturer_request(request))


@router.post(
    "/api/homework/compare",
    dependencies=[Depends(require_lecturer_assignment_access)],
)
def compare_all_submissions(
    payload: CompareAssignmentRequest,
    request: Request,
):
    """Lecturer-only Cross-Student Comparison Matrix strictly scoped to a single assignment_id."""
    with SessionLocal() as db:
        assignment = db.get(Assignment, payload.assignment_id)
        if assignment is None:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        course_id = assignment.course_id
        course_name = assignment.course.name if assignment.course else "Course"
        assign_title = assignment.title
        assign_desc = assignment.description or ""

        subs = db.scalars(
            select(HomeworkSubmission)
            .where(HomeworkSubmission.assignment_id == assignment.id)
            .order_by(HomeworkSubmission.id.asc())
        ).all()

        if len(subs) < 2:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"At least 2 submissions for '{assign_title}' are required to generate a "
                    f"Cross-Student Comparison Matrix (currently {len(subs)})."
                ),
            )

        sub_count = len(subs)
        digest_parts = []
        for s in subs[:15]:
            m = s.design_metrics
            digest_parts.append(
                f"### Student: {s.student_name} (Source: {s.source_label}, Est. Score: {s.score_estimate})\n"
                f"Architecture: {m.get('architecture_pattern', 'N/A')}\n"
                f"Code Excerpt:\n```\n{s.extracted_content[:2000]}\n```\n"
            )

    system_prompt = (
        "You are a Software Engineering course lead conducting a Cross-Student Homework Comparison Audit "
        "strictly for a single course assignment. Produce a structured Markdown report containing:\n"
        "1. **Cross-Student Comparison Matrix** (Markdown table comparing each student's Architecture, OOP Design Quality, Strengths, Weaknesses, and Score)\n"
        "2. **Standout Implementations & Best Practices in Class**\n"
        "3. **Common Class-Wide Mistakes & Misconceptions**\n"
        "4. **Code Similarity / Originality Check** (noting whether submissions use distinct designs or share suspicious structural/naming overlap)."
    )
    rubric_line = f"Assignment Description / Rubric:\n{assign_desc}\n\n" if assign_desc else ""
    user_prompt = (
        f"Course: {course_name}\n"
        f"Assignment: {assign_title} (ID: {payload.assignment_id})\n"
        f"{rubric_line}"
        f"Total Submissions for This Assignment: {sub_count}\n\n"
        + "\n".join(digest_parts)
    )

    try:
        ai_cfg = extract_ai_config(request)
        report_md, model_used = generate_text(
            ai_cfg,
            prompt=user_prompt,
            system_prompt=system_prompt,
            max_tokens=4096,
        )
    except AIError as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    return {
        "course_id": course_id,
        "course_name": course_name,
        "assignment_id": payload.assignment_id,
        "assignment_title": assign_title,
        "submission_count": sub_count,
        "ai_model": f"{ai_cfg.provider.upper()} ({model_used})",
        "comparison_markdown": report_md,
    }


@router.delete(
    "/api/homework/submissions/{submission_id}",
    dependencies=[Depends(require_lecturer_assignment_access)],
)
def delete_submission(submission_id: int, db: Session = Depends(get_db)):
    sub = db.get(HomeworkSubmission, submission_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Submission not found.")
    db.delete(sub)
    db.commit()
    return {"ok": True}
