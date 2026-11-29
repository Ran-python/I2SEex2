"""SQLAlchemy engine / session setup (Neon PostgreSQL when DATABASE_URL is set, with SQLite fallback)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterator

from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from core.config import DATABASE_PATH, DATABASE_URL, IS_POSTGRES

if IS_POSTGRES:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
        connect_args={"connect_timeout": 10},
    )
else:
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False, "timeout": 15},
    )

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")   # better concurrent reads while polling
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=True, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def utcnow() -> datetime:
    """Naive UTC timestamp."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso_utc(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat(timespec="seconds") + "Z"


def _table_columns(cursor, table: str) -> set[str]:
    cursor.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cursor.fetchall()}


def _table_exists(cursor, table: str) -> bool:
    cursor.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,))
    return cursor.fetchone() is not None


def _migrate_existing_sqlite_schema() -> None:
    """Idempotent migration for local SQLite databases."""
    from modules.roster.models import DEFAULT_COURSE_NAME

    raw_conn = engine.raw_connection()
    try:
        cur = raw_conn.cursor()
        cur.execute("PRAGMA foreign_keys=OFF")

        now_str = utcnow().isoformat(sep=" ", timespec="seconds")
        cur.execute("SELECT id FROM courses ORDER BY id LIMIT 1")
        row = cur.fetchone()
        if row is None:
            cur.execute(
                "INSERT INTO courses (name, created_at) VALUES (?, ?)",
                (DEFAULT_COURSE_NAME, now_str),
            )
            default_course_id = cur.lastrowid
        else:
            default_course_id = row[0]

        student_cols = _table_columns(cur, "students")
        if student_cols and "course_id" not in student_cols:
            cur.execute(
                f"ALTER TABLE students ADD COLUMN course_id INTEGER NOT NULL "
                f"DEFAULT {int(default_course_id)} REFERENCES courses(id) ON DELETE CASCADE"
            )
            cur.execute("CREATE INDEX IF NOT EXISTS ix_students_course_id ON students (course_id)")
        if student_cols and "is_present" not in student_cols:
            cur.execute("ALTER TABLE students ADD COLUMN is_present BOOLEAN NOT NULL DEFAULT 0")

        lesson_cols = _table_columns(cur, "lessons")
        if lesson_cols and "latitude" not in lesson_cols:
            cur.execute("ALTER TABLE lessons ADD COLUMN latitude REAL")
        if lesson_cols and "longitude" not in lesson_cols:
            cur.execute("ALTER TABLE lessons ADD COLUMN longitude REAL")
        if lesson_cols and "radius_meters" not in lesson_cols:
            cur.execute("ALTER TABLE lessons ADD COLUMN radius_meters REAL NOT NULL DEFAULT 50.0")
        if lesson_cols and "photo_headcount" not in lesson_cols:
            cur.execute("ALTER TABLE lessons ADD COLUMN photo_headcount INTEGER")
        if lesson_cols and "photo_analysis" not in lesson_cols:
            cur.execute("ALTER TABLE lessons ADD COLUMN photo_analysis VARCHAR(1000)")
        if lesson_cols and "photo_checked_at" not in lesson_cols:
            cur.execute("ALTER TABLE lessons ADD COLUMN photo_checked_at DATETIME")
        if lesson_cols and "photo_annotated_b64" not in lesson_cols:
            cur.execute("ALTER TABLE lessons ADD COLUMN photo_annotated_b64 TEXT")

        rec_existing_cols = _table_columns(cur, "attendance_records")
        if rec_existing_cols and "student_latitude" not in rec_existing_cols:
            cur.execute("ALTER TABLE attendance_records ADD COLUMN student_latitude REAL")
        if rec_existing_cols and "student_longitude" not in rec_existing_cols:
            cur.execute("ALTER TABLE attendance_records ADD COLUMN student_longitude REAL")
        if rec_existing_cols and "distance_meters" not in rec_existing_cols:
            cur.execute("ALTER TABLE attendance_records ADD COLUMN distance_meters REAL")

        comment_cols = _table_columns(cur, "comments")
        if comment_cols and "author_student_id" not in comment_cols:
            cur.execute("ALTER TABLE comments ADD COLUMN author_student_id INTEGER REFERENCES students(id) ON DELETE SET NULL")
            cur.execute("UPDATE comments SET author_student_id = student_id WHERE author_student_id IS NULL")

        if _table_exists(cur, "attendance_sessions"):
            cur.execute(
                "SELECT id, token, checkin_url, opened_at, expires_at, closed_at "
                "FROM attendance_sessions ORDER BY id"
            )
            legacy_sessions = cur.fetchall()
            cur.execute(
                "SELECT COALESCE(MAX(lesson_number), 0) FROM lessons WHERE course_id=?",
                (default_course_id,),
            )
            next_num = (cur.fetchone()[0] or 0) + 1
            for sess_id, token, url, opened_at, expires_at, closed_at in legacy_sessions:
                cur.execute("SELECT 1 FROM lessons WHERE id=?", (sess_id,))
                if cur.fetchone() is None:
                    status = "closed" if closed_at else "open"
                    cur.execute(
                        "INSERT INTO lessons "
                        "(id, course_id, lesson_number, title, status, opened_at, expires_at, closed_at, qr_token, checkin_url) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            sess_id,
                            default_course_id,
                            next_num,
                            f"Lesson {next_num}",
                            status,
                            opened_at,
                            expires_at,
                            closed_at,
                            token,
                            url,
                        ),
                    )
                    next_num += 1

        renamed_records = False
        rec_cols = _table_columns(cur, "attendance_records")
        if rec_cols and "lesson_id" not in rec_cols and "session_id" in rec_cols:
            cur.execute("DROP INDEX IF EXISTS ix_attendance_records_session_id")
            cur.execute("DROP INDEX IF EXISTS ix_attendance_records_student_id")
            cur.execute("ALTER TABLE attendance_records RENAME TO _old_attendance_records")
            renamed_records = True

        renamed_locks = False
        lock_cols = _table_columns(cur, "device_locks")
        if lock_cols and "lesson_id" not in lock_cols and "session_id" in lock_cols:
            cur.execute("DROP INDEX IF EXISTS ix_device_locks_cookie_token")
            cur.execute("DROP INDEX IF EXISTS ix_device_locks_fingerprint")
            cur.execute("DROP INDEX IF EXISTS ix_device_locks_device_id")
            cur.execute("DROP INDEX IF EXISTS ix_device_locks_expires_at")
            cur.execute("ALTER TABLE device_locks RENAME TO _old_device_locks")
            renamed_locks = True

        renamed_alerts = False
        alert_cols = _table_columns(cur, "attendance_alerts")
        if alert_cols and "lesson_id" not in alert_cols and "session_id" in alert_cols:
            cur.execute("DROP INDEX IF EXISTS ix_attendance_alerts_session_id")
            cur.execute("ALTER TABLE attendance_alerts RENAME TO _old_attendance_alerts")
            renamed_alerts = True

        renamed_homework = False
        hw_cols = _table_columns(cur, "homework_submissions")
        if hw_cols and "assignment_id" not in hw_cols:
            cur.execute("DROP INDEX IF EXISTS ix_homework_submissions_course_id")
            cur.execute("DROP INDEX IF EXISTS ix_homework_submissions_assignment_name")
            cur.execute("ALTER TABLE homework_submissions RENAME TO _old_homework_submissions")
            renamed_homework = True

        raw_conn.commit()
        cur.close()
    finally:
        raw_conn.close()

    if renamed_records or renamed_locks or renamed_alerts or renamed_homework:
        Base.metadata.create_all(bind=engine)

    raw_conn = engine.raw_connection()
    try:
        cur = raw_conn.cursor()
        cur.execute("PRAGMA foreign_keys=OFF")
        if renamed_records and _table_exists(cur, "_old_attendance_records"):
            cur.execute(
                "INSERT OR IGNORE INTO attendance_records "
                "(id, lesson_id, student_id, timestamp, status, device_fingerprint) "
                "SELECT id, session_id, student_id, timestamp, status, device_fingerprint "
                "FROM _old_attendance_records"
            )
            cur.execute("DROP TABLE _old_attendance_records")

        if renamed_locks and _table_exists(cur, "_old_device_locks"):
            cur.execute(
                "INSERT OR IGNORE INTO device_locks "
                "(id, cookie_token, fingerprint, device_id, lesson_id, student_id, created_at, expires_at) "
                "SELECT id, cookie_token, fingerprint, device_id, session_id, student_id, created_at, expires_at "
                "FROM _old_device_locks"
            )
            cur.execute("DROP TABLE _old_device_locks")

        if renamed_alerts and _table_exists(cur, "_old_attendance_alerts"):
            cur.execute(
                "INSERT OR IGNORE INTO attendance_alerts "
                "(id, lesson_id, student_id, full_name, id_number, email, created_at, dismissed) "
                "SELECT id, session_id, student_id, full_name, id_number, email, created_at, dismissed "
                "FROM _old_attendance_alerts"
            )
            cur.execute("DROP TABLE _old_attendance_alerts")

        if renamed_homework and _table_exists(cur, "_old_homework_submissions"):
            default_due = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(timespec="seconds")
            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            cur.execute(
                "SELECT DISTINCT course_id, COALESCE(NULLIF(TRIM(assignment_name), ''), 'Assignment 1') "
                "FROM _old_homework_submissions ORDER BY course_id"
            )
            assign_map: dict[tuple[int, str], int] = {}
            for c_id, a_title in cur.fetchall():
                cur.execute(
                    "INSERT INTO assignments (course_id, title, description, due_date, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (int(c_id), str(a_title), "Migrated assignment", default_due, now_iso),
                )
                assign_map[(int(c_id), str(a_title))] = int(cur.lastrowid)

            cur.execute(
                "SELECT id, course_id, COALESCE(NULLIF(TRIM(assignment_name), ''), 'Assignment 1'), "
                "student_id, student_name, submission_type, source_label, extracted_content, "
                "score_estimate, student_review_md, lecturer_audit_md, design_metrics_json, created_at "
                "FROM _old_homework_submissions ORDER BY id"
            )
            for row in cur.fetchall():
                (
                    s_id, c_id, a_title, stu_id, stu_name, sub_type, src_lbl,
                    ext_content, score_est, stu_md, lec_md, metrics_json, c_at,
                ) = row
                mapped_aid = assign_map[(int(c_id), str(a_title))]
                cur.execute(
                    "INSERT OR IGNORE INTO homework_submissions "
                    "(id, course_id, assignment_id, student_id, student_name, submission_type, source_label, "
                    "extracted_content, score_estimate, student_review_md, lecturer_audit_md, design_metrics_json, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        s_id, c_id, mapped_aid, stu_id, stu_name, sub_type, src_lbl,
                        ext_content, score_est, stu_md, lec_md, metrics_json, c_at,
                    ),
                )
            cur.execute("DROP TABLE _old_homework_submissions")

        if _table_exists(cur, "attendance_sessions"):
            cur.execute("DROP TABLE attendance_sessions")

        cur.execute("UPDATE students SET in_roster = 1 WHERE in_roster = 0")

        cur.execute(
            "UPDATE students SET is_present = 1 WHERE id IN ("
            "  SELECT ar.student_id FROM attendance_records ar "
            "  JOIN lessons l ON l.id = ar.lesson_id "
            "  WHERE l.id = (SELECT l2.id FROM lessons l2 WHERE l2.course_id = l.course_id ORDER BY l2.lesson_number DESC, l2.id DESC LIMIT 1)"
            ")"
        )

        raw_conn.commit()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()
    finally:
        raw_conn.close()


def _init_postgres_defaults() -> None:
    """Ensure initial data or SQLite migration has been applied on PostgreSQL startup."""
    from modules.roster.models import DEFAULT_COURSE_NAME, Course

    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS radius_meters DOUBLE PRECISION NOT NULL DEFAULT 50.0"))
        conn.execute(text("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS photo_headcount INTEGER"))
        conn.execute(text("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS photo_analysis VARCHAR(1000)"))
        conn.execute(text("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS photo_checked_at TIMESTAMP"))
        conn.execute(text("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS photo_annotated_b64 TEXT"))
        conn.execute(text("ALTER TABLE attendance_records ADD COLUMN IF NOT EXISTS student_latitude DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE attendance_records ADD COLUMN IF NOT EXISTS student_longitude DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE attendance_records ADD COLUMN IF NOT EXISTS distance_meters DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE comments ADD COLUMN IF NOT EXISTS author_student_id INTEGER REFERENCES students(id) ON DELETE SET NULL"))
        conn.execute(text("UPDATE comments SET author_student_id = student_id WHERE author_student_id IS NULL AND student_id IS NOT NULL"))

        hw_pg_cols = {
            r[0]
            for r in conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'homework_submissions'"
                )
            ).fetchall()
        }
        if hw_pg_cols and "assignment_id" not in hw_pg_cols:
            conn.execute(
                text(
                    "ALTER TABLE homework_submissions "
                    "ADD COLUMN assignment_id INTEGER REFERENCES assignments(id) ON DELETE CASCADE"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_homework_submissions_assignment_id "
                    "ON homework_submissions (assignment_id)"
                )
            )
            if "assignment_name" in hw_pg_cols:
                legacy_groups = conn.execute(
                    text(
                        "SELECT DISTINCT course_id, COALESCE(NULLIF(TRIM(assignment_name), ''), 'Assignment 1') AS title "
                        "FROM homework_submissions WHERE assignment_id IS NULL"
                    )
                ).fetchall()
                for c_id, a_title in legacy_groups:
                    new_aid = conn.execute(
                        text(
                            "INSERT INTO assignments (course_id, title, description, due_date, created_at) "
                            "VALUES (:cid, :title, :desc, NOW() + INTERVAL '30 days', NOW()) RETURNING id"
                        ),
                        {"cid": int(c_id), "title": str(a_title), "desc": "Migrated assignment"},
                    ).scalar_one()
                    conn.execute(
                        text(
                            "UPDATE homework_submissions SET assignment_id = :aid "
                            "WHERE course_id = :cid AND assignment_id IS NULL "
                            "AND COALESCE(NULLIF(TRIM(assignment_name), ''), 'Assignment 1') = :title"
                        ),
                        {"aid": int(new_aid), "cid": int(c_id), "title": str(a_title)},
                    )
            else:
                legacy_courses = conn.execute(
                    text("SELECT DISTINCT course_id FROM homework_submissions WHERE assignment_id IS NULL")
                ).fetchall()
                for (c_id,) in legacy_courses:
                    new_aid = conn.execute(
                        text(
                            "INSERT INTO assignments (course_id, title, description, due_date, created_at) "
                            "VALUES (:cid, 'Assignment 1', 'Migrated assignment', NOW() + INTERVAL '30 days', NOW()) RETURNING id"
                        ),
                        {"cid": int(c_id)},
                    ).scalar_one()
                    conn.execute(
                        text("UPDATE homework_submissions SET assignment_id = :aid WHERE course_id = :cid AND assignment_id IS NULL"),
                        {"aid": int(new_aid), "cid": int(c_id)},
                    )
            conn.execute(text("ALTER TABLE homework_submissions ALTER COLUMN assignment_id SET NOT NULL"))

        if "assignment_name" in hw_pg_cols:
            conn.execute(text("ALTER TABLE homework_submissions ALTER COLUMN assignment_name DROP NOT NULL"))

    with SessionLocal() as db:
        course_count = db.scalar(select(func.count(Course.id))) or 0

    if course_count == 0 and DATABASE_PATH.is_file():
        try:
            from migrate_sqlite_to_postgres import migrate_sqlite_to_postgres
            migrate_sqlite_to_postgres(verbose=False)
            return
        except Exception:
            pass

    with SessionLocal() as db:
        if (db.scalar(select(func.count(Course.id))) or 0) == 0:
            db.add(Course(name=DEFAULT_COURSE_NAME))
            db.commit()


def init_db() -> None:
    # Import models so they register with Base.metadata before create_all.
    import modules.roster.models  # noqa: F401
    import modules.attendance.models  # noqa: F401
    import modules.comments.models  # noqa: F401
    import modules.polls.models  # noqa: F401
    import modules.summary.models  # noqa: F401
    import modules.homework.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    if engine.dialect.name == "sqlite":
        _migrate_existing_sqlite_schema()
    else:
        _init_postgres_defaults()
