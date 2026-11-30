# Statement of Work (SoW) — ClassPulse (`I2SEex2`)

**Project Name:** ClassPulse (`I2SEex2`) — Smart Classroom & Pedagogical AI Platform  
**Course:** Ariel University — Introduction to Software Engineering (OOP / OOD), *Ex2: Vibe Coding & Deep Designing*  
**Live Production Web App (Netlify):** [https://i2seex2.netlify.app](https://i2seex2.netlify.app)  
**Live Backend API & Swagger Docs (Render):** [https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs)  
**Target Stakeholders:** University Course Lecturers, Teaching Assistants, and Enrolled Students  

---

## 1. Project Background & Objectives

University courses routinely rely on disconnected tools for taking attendance, running quick in-class comprehension checks, collecting student questions, managing coding homework, and evaluating lecture quality. Manual attendance wastes lecture minutes, while naive static QR links enable remote proxy check-ins. Similarly, homework submission portals rarely provide immediate, rubric-aware architectural feedback contextualized against how peers in the same assignment approached the problem.

### Core Objectives
1. **Eliminate Proxy Attendance Without Friction:** Deliver a 15-minute QR check-in flow backed by GPS Haversine radius verification, an interactive lecturer map picker, dual-layer device locking (`HttpOnly` cookie + SHA-256 fingerprint), and local **YOLOv8** classroom photo headcount verification.
2. **Streamline Live & Asynchronous Classroom Interaction:** Centralize course rosters, sequential lessons, live QR-enabled polls, and public/private/anonymous student comments in a single responsive web application.
3. **Structured, Deadline-Enforced AI Homework Evaluation:** Enable lecturers to publish assignments with explicit instructions and timezone-aware deadlines (`due_date`), enforce on-time student submissions, and generate LLM design reviews plus anonymized peer comparisons strictly isolated by `assignment_id`.
4. **Automate Pedagogical Lecture Evaluation:** Empower lecturers to turn YouTube links, Zoom/Meet transcripts, or raw `.mp4` lecture recordings into structured 5-part pedagogical coaching reports (exportable to `.md`, `.docx`, and `.pdf`).
5. **Zero-Lock-In BYOK & Polished UX:** Allow users to supply their own `Google Gemini`, `Anthropic Claude`, or `OpenAI` API keys via a clean slide-over drawer inside an Apple-inspired `Light` / `Dark` / `System` interface.

---

## 2. Scope of Work & Functional Deliverables

The engineering scope is organized into seven cohesive functional modules:

### Deliverable D1 — Multi-Course & Privacy-Safe Roster Management (`backend/modules/roster/`)
- Multi-course creation, selection, and cascade deletion (`courses` table).
- Student roster CRUD (`students` table) with bilingual (Hebrew/English) `.csv` and `.xlsx` bulk import (`pandas` + `openpyxl`), live presence status (`נוכח` / `לא נוכח`), and **privacy-by-design omission of student ID numbers (`ת"ז`)** from class rosters per Ex2 Q&A #6 (operating by student name and optional email, with nullable legacy column tolerance).

### Deliverable D2 — Geolocated QR Attendance & YOLOv8 Headcount (`backend/modules/attendance/`, `backend/core/vision.py`)
- Sequential lesson session lifecycle (`Lesson 1..N`, `open`, `reopen`, `rename`, `close`, `delete`) with cryptographic `qr_token` generation and `15-minute` expiration.
- Interactive **Leaflet** map picker (`LocationPickerMap.jsx`) with OpenStreetMap Nominatim search, draggable classroom pin, and dynamic radius circle (`15m–500m`).
- Student mobile check-in (`StudentCheckIn.jsx`) validating QR token validity, active timer, Haversine GPS distance (`calculate_distance_meters`), and `DeviceLock` anti-proxy cooldown (`900s`).
- Unlisted-student detection (`AttendanceAlert`) with lecturer approve/remove workflow, plus `.csv` and `.xlsx` session and course summary exports.
- Local **YOLOv8** (`yolov8n.pt`) person detection on uploaded classroom photos, producing annotated bounding-box JPEGs and headcount discrepancy alerts.

### Deliverable D3 — Lecturer-Created Assignments & Scoped AI Peer Comparison (`backend/modules/homework/`)
- `Assignment` entity (`id`, `course_id`, `title`, `description`, timezone-aware `due_date`, `created_at`) managed exclusively by lecturers (`403 Forbidden` for unauthorized/student callers).
- Student submission portal (`HomeworkReviewPage.jsx`) restricted to published, open assignments (`now_utc() <= due_date`), supporting `.py`/`.java`/`.cpp`/`.js`/`.zip`/`.pdf` uploads, GitHub repository zipball ingestion, and pasted code, including pre-deadline resubmission updates.
- Deep LLM review engine generating estimated score (`0–100`), architecture pattern classification, strengths, improvements, student-facing review with anonymized peer comparison **strictly scoped to the same `assignment_id`**, lecturer-only technical audit, and a lecturer **Cross-Student Comparison Matrix**.

### Deliverable D4 — On-the-Spot Classroom Polls (`backend/modules/polls/`)
- Instant creation of 2–5 option multiple-choice polls (`Poll`, `PollVote`) with dedicated scannable QR codes, open/close toggling, duplicate-vote prevention (`uq_poll_voter`), and live percentage bar charts.

### Deliverable D5 — Live & Offline Course Comments (`backend/modules/comments/`)
- Lesson-scoped or general-course Q&A feed (`Comment`) supporting **Public**, **Lecturer-Private**, and **Anonymous** modes (preserving author visibility via `author_student_id`), lecturer replies, and resolved status badges.

### Deliverable D6 — ML Lecture Video Summarization (`backend/modules/summary/`)
- Lecturer-only (`PIN 3358`) evaluation pipeline for class recordings from **Zoom, Google Meet, Google Classroom** (`.mp4`, `.mov`, `.webm`), YouTube URLs (`youtube-transcript-api`), or text/caption files (`.txt`, `.vtt`, `.srt`).
- Server-side **FFmpeg** preprocessing (`16 kHz` mono speech-band MP3 extraction), silence-aware chunking with `1.5s` overlap for files exceeding upload limits, background job polling (`GET /api/summaries/jobs/{job_id}`), and bilingual (Hebrew RTL / English) `.md`, `.docx`, and `.pdf` report exports.

### Deliverable D7 — Apple-Inspired Frontend & Multi-Provider AI Drawer (`frontend/src/`)
- Sticky glassmorphic `Navbar` with segmented `RoleSwitcher` (PIN `3358` gate), zero-FOUC `ThemeSwitcher` (`Light` / `Dark` / `System`), `StudentIdentityBar` demo switcher, and a dismissible slide-over `AISettingsModal` drawer for BYOK API keys (`Gemini`, `Claude`, `OpenAI`).

---

## 3. Project Milestones & Phases

| Phase | Milestone | Key Activities & Outputs | Status |
| :--- | :--- | :--- | :--- |
| **Phase 1: Analysis & Scoping** | Problem Definition & Tool Selection | Classroom pain-point analysis, KISS architectural scoping, evaluation of FastAPI, SQLAlchemy, React/Vite, Leaflet, FFmpeg, and YOLOv8. | Completed |
| **Phase 2: Core Architecture & DB Design** | Schema & Dual-DB Layer | Designed 12 relational SQLAlchemy models with idempotent startup migrations supporting both local SQLite (`WAL`) and Neon Serverless PostgreSQL. | Completed |
| **Phase 3: Attendance, Engagement & Vision** | Modules D1, D2, D4, D5 | Implemented roster `.csv`/`.xlsx` importer, GPS + Haversine QR check-in, `DeviceLock`, YOLOv8 classroom person counter, live polls, and public/private/anonymous comments. | Completed |
| **Phase 4: AI Pipelines & Assignment Refactor** | Modules D3 & D6 | Built multi-provider BYOK AI client, FFmpeg MP4 chunking/STT lecture evaluator, lecturer-created `Assignment` model with `due_date` enforcement, and `assignment_id`-scoped peer comparison. | Completed |
| **Phase 5: UI/UX Polish, Testing & Cloud Launch** | Module D7, Test Suite & Live Deployment | Upgraded UI to Apple-inspired design system with zero-FOUC Light/Dark/System themes, added 24-test `pytest` suite, and deployed live on Netlify ([`i2seex2.netlify.app`](https://i2seex2.netlify.app)), Render ([`i2seex2.onrender.com/docs`](https://i2seex2.onrender.com/docs)), and Neon PostgreSQL. | Completed |

---

## 4. Assumptions, Constraints & Out-of-Scope Boundaries

### Assumptions
- Classroom rooms have cellular or Wi-Fi internet access allowing student smartphones to open the QR URL and query browser geolocation (`navigator.geolocation`).
- For AI-powered features (Homework Grading and Lecture Summarization), the lecturer or student configures a valid API key (`Gemini`, `Claude`, or `OpenAI`) in the top-right AI Settings drawer or backend `.env`.
- `ffmpeg` and `ffprobe` are installed on the host machine when processing uploaded `.mp4` lecture videos.

### Technical & Operational Constraints
- **Privacy & Key Handling:** Personal BYOK API keys entered in the browser are stored only in `localStorage` (`ai_settings`) and transmitted via per-request HTTPS/HTTP headers (`X-AI-Provider`, `X-AI-Api-Key`, `X-AI-Model`)—never persisted in database tables.
- **Connection Pool Resilience:** Long-running AI and FFmpeg tasks must never hold open database transactions (`SessionLocal()` is opened only for millisecond reads and final writes) to prevent `IdleInTransactionSessionTimeout` on Neon PostgreSQL.
- **Strict Assignment Isolation:** AI peer-comparison queries must filter strictly by `HomeworkSubmission.assignment_id == assignment.id` so student work is never compared across different assignments.

### Out-of-Scope Items (Per Ex2 Guidelines & Q&A)
- External integration with **Moodle**, **Zoom APIs**, or university **מידע אישי (Personal Information Portal)** (Ex2 Guideline #1 — designed as a standalone KISS web application).
- Collecting or displaying student national ID numbers (`ת"ז`) on class rosters (omitted per Ex2 Q&A #6).
- Executing untrusted student code inside server containers.
- Biometric face recognition on classroom photos (YOLOv8 counts `person` bounding boxes only).

---

## 5. Acceptance Criteria

1. **Attendance & Anti-Proxy Verification:** Opening a lesson generates a valid QR code and countdown; checking in inside the configured GPS radius marks the student `נוכח` (`Present`) and locks that device for `15 minutes`; checking in outside the radius or with an expired token returns an explicit `403` / `410` error.
2. **YOLOv8 Headcount:** Uploading a `.jpg`/`.png` classroom photo returns an exact person count and renders numbered emerald bounding boxes without requiring an external LLM API key.
3. **Lecturer-Only Assignment Creation & Deadline Gate:** `POST /api/homework/assignments` succeeds (`201`) for unlocked lecturers and returns `403 Forbidden` for student/unauthorized requests; `POST /api/homework/submit` succeeds before `due_date` and returns `400 ("Submission deadline has passed.")` after `due_date`.
4. **Scoped AI Grading & Peer Comparison:** Submitting a solution to Assignment A compares the student exclusively against existing peer submissions in Assignment A (`peers_compared` count and prompt context exclude Assignment B).
5. **Lecture Video Summarization:** Submitting a YouTube URL, transcript, or `.mp4` recording produces a 5-section pedagogical report exportable as `.md`, `.docx`, and `.pdf`.
6. **UI & Theme Fidelity:** Switching between `Light`, `Dark`, and `System` themes updates all views cleanly with zero page-load theme flash (FOUC), and AI settings open cleanly in the right-hand slide-over drawer.
