# Software Requirements Specification (SRS) — ClassPulse (`I2SEex2`)

**System:** ClassPulse (`I2SEex2`) — Smart Classroom & Pedagogical AI Platform  
**Live Frontend (Netlify):** [https://i2seex2.netlify.app](https://i2seex2.netlify.app)  
**Live Backend API & OpenAPI Docs (Render):** [https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs)  
**Architecture:** React 19 SPA + FastAPI REST Backend + SQLAlchemy 2.1 (Neon PostgreSQL / SQLite)  

---

## 1. System Overview & User Roles

ClassPulse is a web-based classroom orchestration and AI evaluation system serving two distinct roles within a shared single-page application:

| Role | Access Mechanism | Capabilities Summary |
| :--- | :--- | :--- |
| **Lecturer** | Unlocks Lecturer Mode via 4-digit PIN (`LECTURER_PIN`, default `3358`), validated via `X-Lecturer-Pin` header and `X-User-Role: lecturer`. Can lock session at any time. | Manage courses & rosters (`.csv`/`.xlsx` import/export); open/reopen/close geolocated QR attendance sessions on an interactive map; run local YOLOv8 classroom headcounts; create/toggle/delete polls; reply to/resolve public & private comments; create/edit/delete homework assignments with deadlines; inspect all student code & lecturer audits; generate Cross-Student Comparison Matrices; generate & export ML Lecture Video Summaries. |
| **Student** | Default role on entry and on `/attendance/checkin?token=...` mobile QR scan links; includes a Demo Student Quick-Login Bar (`StudentIdentityBar.jsx`) to select course & roster identity. | Check in to active lessons via QR + browser GPS; vote once per active poll; post and view public comments plus own anonymous/private comments & lecturer replies; view lecturer-published assignments with live due-date countdowns; upload/submit homework before `due_date`; view own AI review and anonymized assignment-scoped peer comparison. Restricted from `/summary` and all lecturer management endpoints (`403 Forbidden`). |

---

## 2. Functional Requirements

### 2.1 Role Access & Course / Roster Management (`FR-AUTH`, `FR-ROSTER`)
- **FR-AUTH-01 (Lecturer PIN Verification):** The system shall verify the Lecturer PIN via `POST /api/auth/verify-pin` and enforce `X-Lecturer-Pin` / role validation on lecturer-restricted endpoints, returning `403 Forbidden` on mismatch.
- **FR-AUTH-02 (Student Quick-Login Context):** The frontend shall provide a persistent Student Identity Bar (`localStorage: student_identity`) allowing students in demo or classroom sessions to select their enrolled `Course` and `Student` profile.
- **FR-ROSTER-01 (Multi-Course CRUD):** Lecturers shall be able to create (`POST /api/courses`), list (`GET /api/courses`), and cascade-delete (`DELETE /api/courses/{course_id}`) courses. A default course (*"Introduction to Software Engineering"*) shall be seeded automatically if none exists.
- **FR-ROSTER-02 (Student Roster Management & Q&A #6 Privacy):** Lecturers shall be able to add (`POST /api/students`), edit (`PATCH /api/students/{id}`), remove (`DELETE /api/students/{id}`), and manually toggle presence (`PATCH /api/students/{id}/presence`) for students in a course using **Student Name** (and optional email) without requiring student ID numbers (`ת"ז`), in compliance with Ex2 Q&A #6.
- **FR-ROSTER-03 (Bulk Spreadsheet Import):** Lecturers shall be able to upload `.csv` or `.xlsx` files up to `5 MB` (`POST /api/students/import`) with automatic English and Hebrew header recognition (`name`/`שם מלא`, optional `email`/`אימייל`) and idempotent upsert by name/email (ignoring or omitting `ת"ז` columns from standard class lists).

### 2.2 Geolocated QR Attendance, Device Lock & YOLOv8 Vision (`FR-ATT`)
- **FR-ATT-01 (Interactive Classroom Map Setup):** Before opening a session, lecturers shall be able to search an address (OpenStreetMap Nominatim), drag a classroom pin, or auto-detect GPS on an interactive Leaflet map with a visual radius circle (`15m–500m`).
- **FR-ATT-02 (Sequential QR Session Lifecycle):** Opening a session (`POST /api/attendance/sessions/open`) shall close any prior open session, increment `lesson_number`, reset course `is_present` flags to `False`, generate a unique URL-safe `qr_token`, set a `15-minute` `expires_at` window, and serve a scannable PNG (`GET /api/attendance/sessions/{id}/qr.png`). Lecturers may also reopen, rename, close, or delete lessons.
- **FR-ATT-03 (Geolocation Haversine Check-In):** When a student submits `POST /api/attendance/checkin`, the backend shall verify that the session is open and un-expired (`410` if closed/expired), compute the Haversine distance (`calculate_distance_meters`) between the student's GPS coordinates and `(lesson.latitude, lesson.longitude)`, and reject check-ins outside `lesson.radius_meters` (`403`).
- **FR-ATT-04 (Dual-Layer Anti-Proxy Device Lock):** Upon successful QR check-in, the system shall create a `DeviceLock` record (`900s` TTL) bound to both an `HttpOnly` cookie (`device_lock_token`) and the client's SHA-256 browser/hardware fingerprint (`X-Device-Fingerprint` + `X-Device-Id`), blocking the same phone from checking in a second student (`429`).
- **FR-ATT-05 (Unlisted Student Alert Workflow):** If a checking-in student does not match any roster entry by ID number, email, or full name, the system shall record their check-in with `status="unlisted"` and raise an `AttendanceAlert` for lecturer approval or dismissal (`POST /api/attendance/alerts/{id}/dismiss`).
- **FR-ATT-06 (Local YOLOv8 Classroom Headcount):** Lecturers shall be able to upload a classroom photo (`POST /api/attendance/lessons/{id}/photo-headcount`) processed locally by **YOLOv8** (`yolov8n.pt`, COCO `person` class) to count physical attendees, store and serve an annotated bounding-box JPEG (`GET /api/attendance/lessons/{id}/photo-annotated.jpg`), and highlight discrepancies when digital check-ins exceed detected people.
- **FR-ATT-07 (Attendance Export):** Lecturers shall be able to export per-lesson (`GET /api/attendance/export`) and full-course cross-lesson attendance matrices (`GET /api/attendance/export-course`) in `.csv` (UTF-8 BOM for Hebrew Excel compatibility) and `.xlsx` formats.

### 2.3 Assignments, Deadlines & Assignment-Scoped AI Grading (`FR-HW`)
- **FR-HW-01 (Lecturer-Only Assignment Creation & Management):** Only authenticated lecturers shall be able to create (`POST /api/homework/assignments`), update (`PATCH /api/homework/assignments/{id}`), or delete (`DELETE /api/homework/assignments/{id}`) assignments containing `course_id`, `title`, optional `description` (instructions/rubric), and timezone-aware `due_date`. Unauthorized or student requests shall be rejected with `403 Forbidden`.
- **FR-HW-02 (Role-Aware Assignment Listing):** `GET /api/homework/assignments` shall return all course assignments sorted with open assignments first, including `is_open`, `due_date`, lecturer-only aggregates (`submission_count`, `average_score`), and student-specific status (`student_status`: `open` | `submitted` | `closed` plus `my_submission`).
- **FR-HW-03 (Strict Student Assignment Selection & Deadline Enforcement):** Students shall not enter free-text assignment names; `POST /api/homework/submit` shall require a valid `assignment_id` and verify `now_utc() <= ensure_utc(assignment.due_date)`. Submissions arriving after `due_date` shall be rejected with `400 Bad Request ("Submission deadline has passed.")`, and frontend upload controls shall be disabled once `due_date` passes.
- **FR-HW-04 (Multi-Format Code Ingestion & Pre-Deadline Resubmission):** `POST /api/homework/submit` shall accept source files, `.zip` archives (extracting source files while skipping `node_modules`/`.git`/`.venv`), `.pdf` files, public GitHub repository URLs (fetched via GitHub zipball API), or pasted code. Resubmitting before `due_date` shall update the student's existing `HomeworkSubmission` for that `assignment_id`.
- **FR-HW-05 (Assignment-Scoped AI Review & Peer Comparison):** During grading, the backend shall query **only** peer submissions matching `HomeworkSubmission.assignment_id == assignment.id` (excluding the submitting student's own work) and pass the assignment's `description`/rubric plus up to 8 anonymized peer excerpts to the configured LLM, returning `score_estimate`, `architecture_pattern`, `strengths`, `improvements`, `student_review_md`, and lecturer-only `lecturer_audit_md`.
- **FR-HW-06 (Cross-Student Comparison Matrix):** Lecturers shall be able to trigger `POST /api/homework/compare` for a specific `assignment_id` (requiring $\ge 2$ submissions in that assignment) to generate a structured Markdown matrix comparing architecture, standout implementations, common mistakes, and code similarity.

### 2.4 On-the-Spot Polls (`FR-POLL`)
- **FR-POLL-01 (Poll Lifecycle & QR):** Lecturers shall create polls with `2–5` options (`POST /api/polls`), toggle open/closed state (`PATCH /api/polls/{id}/toggle`), delete polls (`DELETE /api/polls/{id}`), and display a scannable poll QR (`GET /api/polls/{id}/qr.png`).
- **FR-POLL-02 (Single-Vote Enforcement & Live Results):** Students shall vote on open polls (`POST /api/polls/{id}/vote`); duplicate votes from the same `student_id` or device fingerprint shall be rejected (`409 Conflict`), and `GET /api/polls` shall return real-time vote counts and percentages.

### 2.5 Live & Offline Comments (`FR-COM`)
- **FR-COM-01 (Scoped Public, Private & Anonymous Comments):** Students shall post comments (`POST /api/comments`) scoped to either the General Course or a specific `Lesson`, choosing `public` or `private` (Lecturer-Only) visibility and named or `is_anonymous` display.
- **FR-COM-02 (Author Visibility & Lecturer Moderation):** Private comments shall be visible only to the Lecturer and the authoring student (`author_student_id`), even when posted anonymously (`"Anonymous Student (You)"`). Lecturers shall be able to reply, mark resolved (`PATCH /api/comments/{id}`), or delete (`DELETE /api/comments/{id}`).

### 2.6 ML Lecture Video Summarization (`FR-SUM`)
- **FR-SUM-01 (Multi-Source Lecture Ingestion — Zoom / Meet / Google Classroom / YouTube):** Lecturers (`PIN 3358`) shall submit recorded class videos from Zoom, Google Meet, or Google Classroom (`.mp4`, `.mov`, `.webm`), YouTube URLs, text/caption files (`.txt`, `.vtt`, `.srt`), or pasted transcripts (`POST /api/summaries/generate`).
- **FR-SUM-02 (FFmpeg Audio Preprocessing & Chunked STT):** Uploaded video files shall be streamed to disk (constant RAM), validated via `ffprobe`, stripped to `16 kHz` mono speech-band MP3 via `ffmpeg`, split along natural silence boundaries (with `1.5s` overlap) when exceeding `STT_MAX_UPLOAD_MB` (`20 MB`), transcribed with retry/memoization, and processed asynchronously via job polling (`GET /api/summaries/jobs/{job_id}`).
- **FR-SUM-03 (5-Section Report & Multi-Format Export):** Reports shall contain *Executive Summary*, *Pedagogical Evaluation*, *Points to Preserve*, *Points for Improvement*, and *Action Items* (preserving English CS terms inside Hebrew RTL reports) and export cleanly to `.md`, `.docx`, and `.pdf` (`GET /api/summaries/{id}/export`).

### 2.7 AI Settings & Appearance (`FR-UI`)
- **FR-UI-01 (Slide-Over BYOK AI Drawer):** Users shall configure `Google Gemini`, `Anthropic Claude`, or `OpenAI` API keys in a top-right slide-over drawer with Show/Hide key toggle, Clear Key, dynamic model discovery (`GET /api/ai/models`), and connection testing (`POST /api/ai/test`).
- **FR-UI-02 (Zero-FOUC 3-State Theme System):** Users shall switch between `Light`, `Dark`, and `System` themes via the top navbar, persisted in `localStorage` (`theme_preference`) and applied synchronously in `<head>` before React mounts.

---

## 3. Non-Functional Requirements (NFRs)

| ID | Category | Requirement Specification |
| :--- | :--- | :--- |
| **NFR-PERF-01** | Performance & Memory | Uploaded lecture videos up to `1 GB` shall be streamed to temporary disk in `1 MB` chunks (`_STREAM_COPY_BUFFER_BYTES`) without loading media files into server RAM. |
| **NFR-PERF-02** | DB Connection Safety | External network/CPU operations (LLM generation, GitHub zipball download, FFmpeg extraction, STT) shall execute outside open SQLAlchemy transactions so PostgreSQL connections never hit `IdleInTransactionSessionTimeout`. |
| **NFR-SEC-01** | Role & Endpoint Security | All lecturer write/audit operations (`assignments`, `compare`, `summaries`, `polls` management, comment moderation, roster edits) shall enforce server-side Lecturer PIN / role checks (`403 Forbidden`), never relying solely on hidden UI buttons. |
| **NFR-PRIV-01** | Privacy, BYOK & No-`ת"ז` Compliance | User-supplied LLM API keys shall remain in client `localStorage` and transient request headers (`X-AI-Api-Key`), never logged or written to database tables. Per Ex2 Guideline #1 and Q&A #6, no Moodle/Zoom/מידע אישי integration is required and student ID numbers (`ת"ז`) are omitted from class rosters. Student submissions and private comments remain strictly isolated from peers. |
| **NFR-USA-01** | Usability & Accessibility | The UI shall follow an Apple-inspired visual hierarchy with glassmorphic sticky navigation, keyboard `Escape` dismissal for modals/drawers, `dir="auto"` bidirectional Hebrew/English text rendering, and mobile-first responsive layouts. |
| **NFR-REL-01** | Portability & Persistence | The persistence layer shall support both **Neon PostgreSQL** (`DATABASE_URL`) and zero-config local **SQLite** (`WAL` mode) with automatic idempotent schema migrations on startup (`init_db()`). |

---

## 4. External Interfaces & REST API Summary

| Module | Method & Path | Access | Purpose |
| :--- | :--- | :--- | :--- |
| **System & AI** | `GET /api/health` | Public | Server liveness check |
| | `POST /api/auth/verify-pin` | Public | Verify 4-digit Lecturer PIN (`3358`) |
| | `GET /api/ai/models` | Public (BYOK) | Fetch live available models from Gemini / Claude / OpenAI |
| | `POST /api/ai/test` | Public (BYOK) | Validate provider API key & selected model |
| **Roster** | `GET /api/courses`, `POST /api/courses`, `DELETE /api/courses/{id}` | Read: All / Write: Lecturer | List, create, or delete courses |
| | `GET /api/students`, `POST /api/students`, `PATCH /api/students/{id}`, `DELETE /api/students/{id}` | Read: All / Write: Lecturer | Course student roster CRUD |
| | `PATCH /api/students/{id}/presence` | Lecturer | Manually toggle `נוכח` / `לא נוכח` |
| | `POST /api/students/import` | Lecturer | Bulk import `.csv` / `.xlsx` roster |
| **Attendance** | `GET /api/attendance/status` | Public | Active QR session status, timer, and device-lock check |
| | `POST /api/attendance/checkin` | Student | QR + GPS Haversine check-in + sets `device_lock_token` cookie |
| | `GET /api/attendance/dashboard` | Lecturer | Full session, roster, stats, and unlisted alerts payload |
| | `POST /api/attendance/sessions/open`, `POST /api/attendance/sessions/close` | Lecturer | Open geolocated 15-min QR lesson or close active lesson |
| | `POST /api/attendance/lessons/{id}/reopen`, `PATCH /api/attendance/lessons/{id}`, `DELETE /api/attendance/lessons/{id}` | Lecturer | Reopen, rename, or delete a specific lesson |
| | `GET /api/attendance/lessons` | Public | List sequential lessons for a course |
| | `GET /api/attendance/sessions/{id}/qr.png` | Lecturer | Render QR code PNG for check-in URL |
| | `POST /api/attendance/lessons/{id}/photo-headcount`, `GET /api/attendance/lessons/{id}/photo-annotated.jpg` | Lecturer | Run local YOLOv8 person detection & fetch annotated JPEG |
| | `GET /api/attendance/export`, `GET /api/attendance/export-course` | Lecturer | Export lesson or full-course attendance (`.csv` / `.xlsx`) |
| | `POST /api/attendance/alerts/{id}/dismiss`, `DELETE /api/attendance/device-locks` | Lecturer | Approve/remove unlisted student alert; reset demo device locks |
| **Homework & Assignments** | `POST /api/homework/assignments` *(alias `/api/assignments`)* | Lecturer (`403` for Student) | Create assignment with `title`, `description`, `due_date` |
| | `GET /api/homework/assignments` *(alias `/api/assignments`)* | Lecturer & Student | List assignments with `is_open`, counts, and `student_status` |
| | `PATCH /api/homework/assignments/{id}`, `DELETE /api/homework/assignments/{id}` | Lecturer (`403` for Student) | Edit assignment details/deadline or delete assignment |
| | `GET /api/homework/submissions` | Role-Scoped | All submissions + audits (Lecturer) or own submission only (Student) |
| | `POST /api/homework/submit` | Student / All (Open Only) | Submit file/ZIP/PDF/GitHub/code to `assignment_id` before `due_date` |
| | `POST /api/homework/compare` | Lecturer (`403` for Student) | Cross-student AI comparison matrix scoped to `assignment_id` |
| | `DELETE /api/homework/submissions/{id}` | Lecturer | Delete an individual homework submission |
| **Polls** | `GET /api/polls`, `POST /api/polls`, `PATCH /api/polls/{id}/toggle`, `DELETE /api/polls/{id}` | Read: All / Write: Lecturer | List, create, open/close, or delete polls |
| | `GET /api/polls/{id}/qr.png`, `POST /api/polls/{id}/vote` | Public / Student | Render poll QR PNG; cast single vote per student/device |
| **Comments** | `GET /api/comments`, `POST /api/comments` | Lecturer & Student | List role-filtered comments; post public/private/anonymous comment |
| | `PATCH /api/comments/{id}`, `DELETE /api/comments/{id}` | Lecturer | Reply to, resolve, or delete a comment |
| **Summaries** | `GET /api/summaries`, `POST /api/summaries/generate`, `GET /api/summaries/jobs/{job_id}` | Lecturer Only | List, generate (sync/async), and poll lecture evaluations |
| | `GET /api/summaries/{id}/export`, `DELETE /api/summaries/{id}` | Lecturer Only | Export evaluation as `.md`/`.docx`/`.pdf` or delete report |
