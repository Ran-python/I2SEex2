# Testing Strategy & Class-Level Test Plan — ClassPulse

This document defines the multi-tier testing strategy and concrete class-level test cases *(Checklist Item #9)* mapped directly to the software components, SQLAlchemy models, and domain services documented in [`docs/architecture_and_diagrams.md`](./architecture_and_diagrams.md).

---

## 1. Multi-Tier Testing Strategy

ClassPulse employs three complementary verification layers designed to validate domain invariants, database migrations, role security, and external AI/media boundaries without requiring brittle live network dependencies during automated runs:

### Tier 1 — Domain & Utility Unit Tests
- **Scope:** Pure domain functions, model helper methods, geometric calculations, parsers, and timezone normalizers.
- **Targets:**
  - `calculate_distance_meters()` (Haversine distance accuracy in `modules/attendance/service.py`).
  - `Lesson.is_active()` & `Lesson.seconds_remaining()` (`modules/attendance/models.py`).
  - `ensure_utc()`, `Assignment.is_open`, & `Assignment.to_dict()` (`modules/homework/models.py`).
  - `Comment.is_owned_by()` & `Comment.to_dict()` anonymous visibility masking (`modules/comments/models.py`).
  - `parse_roster_file()` bilingual `.csv`/`.xlsx` column auto-detection (`modules/roster/importer.py`).
  - `detect_people_in_photo()` synthetic/sample classroom image inference (`core/vision.py`).

### Tier 2 — Integration & REST API Tests (FastAPI `TestClient` + Isolated SQLite + Mocked LLM)
- **Scope:** Full HTTP request-to-database roundtrips across FastAPI routers, dependency guards (`require_lecturer_pin`, `require_lecturer_assignment_access`), idempotent startup migrations (`init_db()`), and mocked AI generation (`unittest.mock.patch("modules.homework.router.generate_text")`).
- **Key Technique — Prompt Inspection:** By mocking `generate_text` at the router boundary and capturing the exact `prompt` string, integration tests deterministically verify **strict `assignment_id` isolation** (confirming that code markers from Assignment B or legacy assignments never leak into Assignment A's peer-comparison prompt).

### Tier 3 — End-to-End Classroom & Mobile Demo Verification
- **Scope:** Full browser-to-backend verification across Lecturer and Student roles, Light/Dark/System themes, mobile QR scanning, Leaflet Nominatim search, BYOK slide-over drawer model discovery, and FFmpeg `.mp4` lecture summarization.

---

## 2. Class-Level & Component Test Plan

Every test case below maps directly to a concrete class or service in [`docs/architecture_and_diagrams.md`](./architecture_and_diagrams.md):

### 2.1 Attendance, Geolocation, Device Lock & YOLOv8 Vision

| Test ID | Target Class / Method | Scenario / Edge Case | Input / Setup | Expected Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **TC-ATT-01** | `Lesson.is_active` & `AttendanceService.check_in` | **Valid QR Check-In Inside GPS Radius** | Active `Lesson` at `(32.1045, 35.2078)` with `radius_meters=50`; Student at `(32.1046, 35.2079)` (`~14m`) with valid `qr_token`. | `200 OK`; `AttendanceRecord` created (`status="present"`, `distance_meters <= 50`); `Student.is_present == True`; `device_lock_token` `HttpOnly` cookie set. |
| **TC-ATT-02** | `Lesson` / `AttendanceService.check_in` | **Expired QR Code Rejection** | `Lesson` with `expires_at = utcnow() - 10s` (15-min window elapsed). | `_sync_expired_lessons()` marks `Lesson.status = "closed"`; `check_in` returns `410 Gone`. |
| **TC-ATT-03** | `calculate_distance_meters` & `AttendanceService.check_in` | **Outside Classroom GPS Radius** | `Lesson` radius `50m`; Student submits coordinates `350m` away. | Rejected with `403 Forbidden` reporting measured distance vs. allowed `50m` radius; no `AttendanceRecord` created. |
| **TC-ATT-04** | `DeviceLock` & `AttendanceService.check_in` | **Duplicate / Proxy Check-In from Same Device** | Student A checks in on Phone X; Student B immediately attempts check-in on Phone X (even after clearing cookies, with matching `X-Device-Fingerprint`). | Rejected with `429 Too Many Requests` + `Retry-After` header (`DEVICE_LOCK_SECONDS = 900`). |
| **TC-ATT-05** | `AttendanceAlert` & `Student` | **Unlisted Student QR Check-In** | Student not in `students` roster scans valid QR inside radius. | `200 OK` with `status="unlisted"`; `AttendanceAlert` row created for Lecturer **Approve** / **Remove** action. |
| **TC-ATT-06** | `vision.detect_people_in_photo` -> `PersonDetectionResult` | **Local YOLOv8 Classroom Headcount** | Upload classroom `.jpg` photo to `POST /api/attendance/lessons/{id}/photo-headcount` with **no AI API key configured**. | `200 OK`; returns deterministic `headcount`, `avg_confidence`, and base64/JPEG image annotated with `#1..#N` emerald boxes. |

### 2.2 Assignments, Deadlines & Assignment-Scoped AI Peer Comparison

| Test ID | Target Class / Method | Scenario / Edge Case | Input / Setup | Expected Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **TC-HW-01** | `require_lecturer_assignment_access` & `Assignment` | **Role Authorization Check on Assignment Creation** | Call `POST /api/homework/assignments` with `X-User-Role: student` or invalid `X-Lecturer-Pin`. | Rejected with `403 Forbidden ("Forbidden: Only lecturers can create or manage assignments.")`. |
| **TC-HW-02** | `Assignment` & `create_assignment` | **Lecturer Creates Assignment with Timezone-Aware Deadline** | Lecturer (`PIN 3358`) posts `title="HW1: DP"`, `description="Use memoization"`, `due_date` `+3 days` ISO-8601. | `201 Created`; `Assignment.is_open == True`; `due_date` persisted as UTC `TIMESTAMPTZ` / ISO UTC. |
| **TC-HW-03** | `Assignment.is_open` & `submit_homework` | **Past-Deadline Homework Submission Blocked** | `Assignment` with `due_date = now_utc() - 2h`; Student posts `POST /api/homework/submit` referencing its `assignment_id`. | Rejected with `400 Bad Request ("Submission deadline has passed.")`; zero LLM calls made; zero DB writes. |
| **TC-HW-04** | `HomeworkSubmission` & `submit_homework` | **Empty Peer Pool (First Submission in Assignment)** | Assignment A has `0` submissions (while Assignment B already has Bob's submission). Alice submits to Assignment A. | `200 OK`; `design_metrics.peers_compared == 0`; captured LLM prompt states first submission for this assignment and contains **zero** text from Assignment B. |
| **TC-HW-05** | `HomeworkSubmission` & `submit_homework` | **Strict `assignment_id` Peer Comparison Isolation** | Assignment A has Alice's code; Assignment B has Bob's code. Dana submits to Assignment A. | `200 OK`; `design_metrics.peers_compared == 1`; LLM prompt includes Alice's anonymized Assignment A excerpt and **excludes** Bob's Assignment B excerpt. |
| **TC-HW-06** | `HomeworkSubmission` & `submit_homework` | **Pre-Deadline Student Resubmission (No Self-Comparison)** | Dana submits an updated solution to Assignment A before `due_date`. | Updates Dana's existing `HomeworkSubmission` ID in place; `peers_compared` remains `1` (compared only against Alice, never against Dana's own prior draft). |
| **TC-HW-07** | `list_submissions` & `HomeworkSubmission.to_dict` | **Student Privacy & Audit Redaction** | Student queries `GET /api/homework/submissions?assignment_id=A&view_role=student`. | Returns **only** the requesting student's own submission; `lecturer_audit_md` and raw peer `extracted_content` are omitted. |
| **TC-HW-08** | `compare_all_submissions` | **Cross-Student Matrix Minimum Threshold & Scope** | Lecturer calls `POST /api/homework/compare` on an assignment with `< 2` vs. $\ge 2$ submissions. | Returns `400` when `< 2` submissions exist; returns scoped Markdown comparison matrix when $\ge 2$ exist. |
| **TC-HW-09** | `database._migrate_existing_sqlite_schema` / `_init_postgres_defaults` | **Legacy Schema Startup Migration** | Start `init_db()` against a pre-existing DB containing legacy `homework_submissions.assignment_name` rows without `assignment_id`. | Startup succeeds cleanly; legacy rows are auto-migrated to valid `Assignment` records and linked via `assignment_id`. |

### 2.3 Polls, Comments, Lecture Summaries & BYOK AI Settings

| Test ID | Target Class / Method | Scenario / Edge Case | Input / Setup | Expected Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **TC-POL-01** | `Poll` & `PollVote` (`uq_poll_voter`) | **Duplicate Poll Vote Prevention** | Student votes option `1` on active `Poll`, then attempts a second vote from same `student_id` or `X-Device-Fingerprint`. | Second vote rejected with `409 Conflict ("You have already voted in this poll.")`. |
| **TC-POL-02** | `Poll` & `vote_poll` | **Voting on Closed Poll** | Lecturer toggles `Poll.is_active = False`; Student submits vote. | Rejected with `410 Gone ("This poll is currently closed.")`. |
| **TC-COM-01** | `Comment.is_owned_by` & `Comment.to_dict` | **Anonymous + Private Comment Visibility** | Student #3 posts an `is_anonymous=True, visibility="private"` comment; Lecturer replies. | Student #3 sees `"Anonymous Student (You)"` + lecturer reply; Student #4 sees nothing; Lecturer sees `"Anonymous Student"` (without Student #3's real name). |
| **TC-SUM-01** | `AudioPipeline` (`process_media_file_to_transcript`) | **MP4 Audio Extraction & Chunking** | Lecturer uploads `.mp4` lecture video (`async_job=true`). | Video stream stripped (`-vn`), converted to `16 kHz` mono MP3, chunked along silence boundaries if $> 20\text{ MB}$, transcribed, and saved as `LectureSummary` without holding idle DB transactions. |
| **TC-AI-01** | `AIConfig` & `extract_ai_config` | **Missing or Invalid BYOK API Key** | Trigger `/api/homework/submit` or `/api/ai/test` with empty or invalid `X-AI-Api-Key` and no `.env` fallback. | Returns clean JSON `400` / `401` error instructing user to open **AI Settings** in the top navigation bar (never an unhandled `500` traceback). |

---

## 3. Running Verification Checks

### Frontend Static & Production Bundle Verification
```powershell
npm --prefix frontend run build
```
Confirms all JSX modules, React context hooks, Leaflet bindings, and CSS assets compile with zero syntax or import errors.

### Backend Startup & API Health Verification
```powershell
cd backend
.\.venv\Scripts\python.exe -c "import app; print('FastAPI routes registered:', len(app.app.routes))"
```
Verifies SQLAlchemy model registration, router mounting, and clean module imports across all six domain packages.
