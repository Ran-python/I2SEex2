"""Assignments & Homework Submissions models with timezone-aware deadlines."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base
from modules.roster.models import Course


def now_utc() -> datetime:
    """Timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime | None) -> datetime | None:
    """Normalize naive or offset-aware datetimes to timezone-aware UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def iso_tz(value: datetime | None) -> str | None:
    """Format a datetime as an ISO-8601 UTC timestamp string (e.g. 2026-12-05T23:59:00Z)."""
    utc_val = ensure_utc(value)
    if utc_val is None:
        return None
    return utc_val.strftime("%Y-%m-%dT%H:%M:%SZ")


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_utc
    )

    course: Mapped[Course] = relationship(lazy="joined")

    @property
    def is_open(self) -> bool:
        due = ensure_utc(self.due_date)
        if due is None:
            return False
        return now_utc() <= due

    def to_dict(
        self,
        *,
        submission_count: int | None = None,
        average_score: int | None = None,
        my_submission: dict | None = None,
    ) -> dict:
        open_now = self.is_open
        if my_submission is not None:
            student_status = "submitted"
        elif open_now:
            student_status = "open"
        else:
            student_status = "closed"

        data: dict = {
            "id": self.id,
            "course_id": self.course_id,
            "course_name": self.course.name if self.course else "Course",
            "title": self.title,
            "description": self.description or "",
            "due_date": iso_tz(self.due_date),
            "created_at": iso_tz(self.created_at),
            "is_open": open_now,
            "student_status": student_status,
            "my_submission": my_submission,
        }
        if submission_count is not None:
            data["submission_count"] = submission_count
        if average_score is not None or submission_count is not None:
            data["average_score"] = average_score
        return data


class HomeworkSubmission(Base):
    __tablename__ = "homework_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), nullable=True
    )
    student_name: Mapped[str] = mapped_column(String(200), nullable=False)
    submission_type: Mapped[str] = mapped_column(String(32), nullable=False, default="file")
    source_label: Mapped[str] = mapped_column(String(300), nullable=False)
    extracted_content: Mapped[str] = mapped_column(Text, nullable=False)
    score_estimate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    student_review_md: Mapped[str] = mapped_column(Text, nullable=False)
    lecturer_audit_md: Mapped[str] = mapped_column(Text, nullable=False)
    design_metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_utc
    )

    course: Mapped[Course] = relationship(lazy="joined")
    assignment: Mapped[Assignment] = relationship(lazy="joined")

    @property
    def design_metrics(self) -> dict:
        if not self.design_metrics_json:
            return {}
        try:
            data = json.loads(self.design_metrics_json)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def to_dict(self, include_code_and_audit: bool = False) -> dict:
        assign_title = self.assignment.title if self.assignment else f"Assignment #{self.assignment_id}"
        data = {
            "id": self.id,
            "course_id": self.course_id,
            "course_name": self.course.name if self.course else "Course",
            "assignment_id": self.assignment_id,
            "assignment_title": assign_title,
            "assignment_due_date": iso_tz(self.assignment.due_date) if self.assignment else None,
            "assignment_is_open": self.assignment.is_open if self.assignment else False,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "submission_type": self.submission_type,
            "source_label": self.source_label,
            "score_estimate": self.score_estimate,
            "student_review_md": self.student_review_md,
            "design_metrics": self.design_metrics,
            "created_at": iso_tz(self.created_at),
        }
        if include_code_and_audit:
            data["lecturer_audit_md"] = self.lecturer_audit_md
            data["extracted_content"] = self.extracted_content[:15000]
        return data
