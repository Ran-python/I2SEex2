# Software Architecture, Class Diagrams & Sequence Diagrams — ClassPulse (`I2SEex2`)

This document details the modular software components *(Checklist Item #7)*, low-level SQLAlchemy/service class structure *(Checklist Item #8)*, and end-to-end runtime sequence diagrams *(Checklist Item #8)* grounded directly in the `ClassPulse (I2SEex2)` codebase (live at [https://i2seex2.netlify.app](https://i2seex2.netlify.app) and [https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs)).

---

## 1. Main Software Components (Checklist Item #7)

ClassPulse follows a **Layered Modular Monolith** architecture on the backend paired with a **Feature-Sliced React SPA** on the frontend.

```mermaid
flowchart TB
    subgraph Client["Frontend SPA (React 19 + Vite 8)"]
        Shell["App Shell & Glassmorphic Navbar<br/>(Navbar, RoleSwitcher, ThemeSwitcher)"]
        Drawer["BYOK AI Settings Drawer<br/>(AISettingsModal.jsx)"]
        Ctx["Context Providers<br/>(RoleContext, ThemeContext)"]
        FeatAtt["Attendance Feature<br/>(LecturerDashboard, LocationPickerMap, StudentCheckIn)"]
        FeatHW["Homework & Assignments Feature<br/>(HomeworkReviewPage.jsx)"]
        FeatEng["Engagement Features<br/>(PollsPage, CommentsPage)"]
        FeatSum["Lecture Summary Feature<br/>(LectureSummaryPage.jsx)"]
        APIClient["HTTP Client Wrapper<br/>(api/client.js)"]
    end

    subgraph Server["FastAPI Backend (backend/app.py)"]
        AuthNet["Auth & Origin Helpers<br/>(core/network.py)"]
        Routers["Domain Routers<br/>(roster, attendance, homework, polls, comments, summary)"]
        AttSvc["Attendance & Geolocation Service<br/>(modules/attendance/service.py)"]
        VisionSvc["Local YOLOv8 Vision Engine<br/>(core/vision.py — yolov8n.pt)"]
        AudioSvc["FFmpeg Audio & Chunking Pipeline<br/>(modules/summary/audio_pipeline.py)"]
        AISvc["Multi-Provider BYOK AI Client<br/>(core/ai.py — Gemini / Claude / OpenAI)"]
        DBLayer["SQLAlchemy 2.1 Persistence & Migrations<br/>(core/database.py)"]
    end

    subgraph External["Storage & External Providers"]
        DB[("Neon PostgreSQL /<br/>Local SQLite (WAL)")]
        LLM["LLM & STT APIs<br/>(Gemini / Claude / OpenAI)"]
        OSM["OpenStreetMap<br/>(Tiles & Nominatim)"]
        YT["YouTube Transcripts &<br/>GitHub Zipball API"]
    end

    Shell --> Ctx
    Drawer --> Ctx
    FeatAtt & FeatHW & FeatEng & FeatSum --> APIClient
    FeatAtt --> OSM
    APIClient -->|"/api/* + Headers (PIN, Fingerprint, BYOK)"| Routers
    Routers --> AuthNet
    Routers --> AttSvc & AudioSvc & AISvc & DBLayer
    AttSvc --> VisionSvc & DBLayer
    AudioSvc --> AISvc
    AISvc --> LLM & YT
    Routers --> YT
    DBLayer --> DB
```

### 1.1 Frontend Components (`frontend/src/`)
- **Shell & Global Contexts (`App.jsx`, `RoleContext.jsx`, `ThemeContext.jsx`):**
  - `ThemeContext` manages `Light` / `Dark` / `System` appearance with a synchronous `<head>` script in `index.html` to eliminate page-load flash (FOUC).
  - `RoleContext` manages Lecturer Mode (`sessionStorage: lecturer_unlocked` + PIN `3358`), the Demo Student Quick-Login identity (`localStorage: student_identity`), and BYOK AI configuration (`localStorage: ai_settings`).
- **Top Glassmorphic Navigation & Slide-Over AI Drawer (`Navbar.jsx`, `RoleSwitcher.jsx`, `ThemeSwitcher.jsx`, `AISettingsModal.jsx`):**
  - Sticky translucent header housing feature tabs on the left and compact utility controls (Role Switcher, Theme Switcher, and status-dot AI Key trigger) on the right.
  - `AISettingsModal` renders a right-edge slide-over drawer for configuring `Gemini`, `Claude`, or `OpenAI` keys, live model discovery, and connection testing.
- **Feature Modules (`frontend/src/features/`):**
  - `attendance/`: `LecturerDashboard.jsx` (QR projection, live stats, YOLOv8 photo headcount viewer, roster table), `LocationPickerMap.jsx` (Leaflet + Nominatim search + draggable pin + radius circle), `StudentCheckIn.jsx` (mobile GPS check-in), and `fingerprint.js` (SHA-256 device identity).
  - `homework/HomeworkReviewPage.jsx`: Lecturer assignment creator/editor modal (`title`, `description`, `due_date`), assignment status cards with live countdowns, deadline-gated student submission form, individual AI review + peer comparison panel, and Cross-Student Comparison Matrix.
  - `polls/PollsPage.jsx`, `comments/CommentsPage.jsx`, `summary/LectureSummaryPage.jsx`: Dedicated views for live QR polls, public/private/anonymous Q&A, and async video/YouTube pedagogical evaluation.
- **API Client (`api/client.js`):** Thin `fetch` wrapper attaching `X-Device-Fingerprint`, `X-Device-Id`, `X-Lecturer-Pin`, `X-User-Role`, `X-AI-Provider`, `X-AI-Api-Key`, and `X-AI-Model` headers.

### 1.2 Backend Modules & Core Services (`backend/`)
- **Core Infrastructure (`backend/core/`):**
  - `config.py`: Environment variable loading, `DATABASE_URL` normalization (`postgresql+psycopg://`), attendance/audio/upload limits.
  - `database.py`: SQLAlchemy `2.1` engine (`pool_pre_ping=True` on PostgreSQL; `WAL` + `foreign_keys=ON` on SQLite), `SessionLocal` factory, and idempotent startup schema migrations (`init_db()`).
  - `network.py`: `require_lecturer_pin`, `require_lecturer_host`, and proxy-aware `resolve_app_base_url` (supporting LAN IPs, Render, and Cloudflare Tunnels).
  - `ai.py`: Unified REST client (`AIConfig`, `generate_text`, `list_provider_models`, `test_ai_connection`, `transcribe_audio_segment`, `fetch_youtube_transcript`, `markdown_to_docx_bytes`, `markdown_to_pdf_bytes`).
  - `vision.py`: Thread-safe singleton **YOLOv8** (`yolov8n.pt`) person detector (`detect_people_in_photo`) drawing row-sorted emerald `#1..#N` bounding boxes via Pillow.
- **Domain Modules (`backend/modules/`):**
  - `roster/`: Course & Student CRUD plus `.csv`/`.xlsx` bilingual roster parser (`importer.py`); per Ex2 Q&A #6, student rosters omit national ID numbers (`ת"ז`), keeping `Student.id_number` optional/nullable solely for backward schema safety.
  - `attendance/`: Session lifecycle, Haversine GPS validation, `DeviceLock` enforcement, unlisted `AttendanceAlert` handling, YOLOv8 integration, and `.csv`/`.xlsx` exports.
  - `homework/`: `Assignment` CRUD (`403` lecturer guard), timezone-aware `due_date` gate, `.zip`/`.pdf`/GitHub zipball extractor, `assignment_id`-scoped LLM grading & peer comparison, and Cross-Student Matrix.
  - `polls/` & `comments/`: Instant QR polling with `uq_poll_voter` deduplication and public/private/anonymous Q&A with `author_student_id` ownership preservation.
  - `summary/`: Bounded `ThreadPoolExecutor` job queue + `audio_pipeline.py` (`ffprobe` validation -> `ffmpeg` `16 kHz` mono MP3 -> silence-aware chunking -> retryable STT -> overlap deduplication -> 5-part LLM pedagogical report).

---

## 2. Low-Level Class Diagram (Checklist Item #8)

The diagram below models the actual SQLAlchemy ORM entities (`Base` subclasses) and core domain services/value objects implemented in `./backend`.

```mermaid
classDiagram
    class Course {
        +int id
        +str name
        +datetime created_at
        +to_dict() dict
    }

    class Student {
        +int id
        +int course_id
        +str full_name
        +Optional~str~ id_number
        +Optional~str~ email
        +bool is_present
        +bool in_roster
        +datetime created_at
        +to_dict() dict
    }

    class Lesson {
        +int id
        +int course_id
        +int lesson_number
        +str title
        +str status
        +datetime opened_at
        +datetime expires_at
        +Optional~datetime~ closed_at
        +str qr_token
        +str checkin_url
        +Optional~float~ latitude
        +Optional~float~ longitude
        +float radius_meters
        +Optional~int~ photo_headcount
        +Optional~str~ photo_analysis
        +Optional~str~ photo_annotated_b64
        +is_active(now) bool
        +seconds_remaining(now) int
        +to_dict(present_count) dict
    }

    class AttendanceRecord {
        +int id
        +int lesson_id
        +int student_id
        +datetime timestamp
        +str status
        +Optional~str~ device_fingerprint
        +Optional~float~ student_latitude
        +Optional~float~ student_longitude
        +Optional~float~ distance_meters
    }

    class DeviceLock {
        +int id
        +str cookie_token
        +str fingerprint
        +Optional~str~ device_id
        +Optional~int~ lesson_id
        +Optional~int~ student_id
        +datetime created_at
        +datetime expires_at
    }

    class AttendanceAlert {
        +int id
        +int lesson_id
        +Optional~int~ student_id
        +str full_name
        +Optional~str~ id_number
        +Optional~str~ email
        +bool dismissed
        +datetime created_at
        +to_dict() dict
    }

    class Assignment {
        +int id
        +int course_id
        +str title
        +Optional~str~ description
        +datetime due_date
        +datetime created_at
        +bool is_open
        +to_dict(submission_count, average_score, my_submission) dict
    }

    class HomeworkSubmission {
        +int id
        +int course_id
        +int assignment_id
        +Optional~int~ student_id
        +str student_name
        +str submission_type
        +str source_label
        +str extracted_content
        +Optional~int~ score_estimate
        +str student_review_md
        +str lecturer_audit_md
        +Optional~str~ design_metrics_json
        +datetime created_at
        +design_metrics() dict
        +to_dict(include_code_and_audit) dict
    }

    class Poll {
        +int id
        +int course_id
        +Optional~int~ lesson_id
        +str question
        +str options_json
        +bool is_active
        +str checkin_url
        +datetime created_at
        +Optional~datetime~ closed_at
        +options() list~str~
        +to_dict(vote_counts, my_vote) dict
    }

    class PollVote {
        +int id
        +int poll_id
        +Optional~int~ student_id
        +str voter_key
        +int option_index
        +datetime created_at
    }

    class Comment {
        +int id
        +int course_id
        +Optional~int~ lesson_id
        +Optional~int~ student_id
        +Optional~int~ author_student_id
        +str author_name
        +bool is_anonymous
        +str visibility
        +str content
        +Optional~str~ lecturer_reply
        +bool resolved
        +datetime created_at
        +is_owned_by(viewer_student_id) bool
        +to_dict(viewer_student_id) dict
    }

    class LectureSummary {
        +int id
        +int course_id
        +Optional~int~ lesson_id
        +Optional~str~ source_filename
        +str ai_provider
        +str executive_summary
        +str pedagogical_evaluation
        +str points_to_preserve
        +str points_for_improvement
        +str action_items
        +str full_markdown
        +datetime created_at
        +to_dict() dict
    }

    class AIConfig {
        +str provider
        +str api_key
        +Optional~str~ model
    }

    class PersonDetectionResult {
        +int headcount
        +float avg_confidence
        +list~dict~ detections
        +bytes annotated_jpeg_bytes
        +str summary
    }

    Course "1" --> "*" Student : has roster
    Course "1" --> "*" Lesson : schedules
    Course "1" --> "*" Assignment : publishes
    Course "1" --> "*" Poll : hosts
    Course "1" --> "*" Comment : contains
    Course "1" --> "*" LectureSummary : archives

    Lesson "1" --> "*" AttendanceRecord : logs
    Lesson "1" --> "*" DeviceLock : locks devices
    Lesson "1" --> "*" AttendanceAlert : flags unlisted
    Student "1" --> "*" AttendanceRecord : checks into

    Assignment "1" --> "*" HomeworkSubmission : scopes submissions
    Student "0..1" --> "*" HomeworkSubmission : authors

    Poll "1" --> "*" PollVote : collects
    Lesson "0..1" --> "*" Comment : contextualizes
    Lesson "0..1" --> "*" LectureSummary : evaluates
```

---

## 3. End-to-End Sequence Diagrams (Checklist Item #8)

### 3.1 Sequence Diagram 1 — Geolocated QR Attendance Check-In Flow

```mermaid
sequenceDiagram
    autonumber
    actor Lecturer
    participant LecUI as LecturerDashboard &<br/>LocationPickerMap (React)
    actor Student
    participant StuUI as StudentCheckIn (React)
    participant API as AttendanceRouter & Service<br/>(FastAPI)
    participant DB as SQLAlchemy DB<br/>(PostgreSQL / SQLite)

    Lecturer->>LecUI: Pin classroom on Leaflet map, set radius (e.g. 50m) & click "Open Lesson"
    LecUI->>API: POST /api/attendance/sessions/open (course_id, lat, lng, radius_meters)
    API->>DB: Close prior open lessons, reset course is_present=False, INSERT Lesson (qr_token, expires_at=+15m)
    DB-->>API: Lesson persisted
    API-->>LecUI: 200 OK (lesson metadata + checkin_url)
    LecUI->>API: GET /api/attendance/sessions/{id}/qr.png
    API-->>LecUI: PNG QR Code displayed with 15:00 countdown

    Student->>StuUI: Scan QR code -> opens /attendance/checkin?token=...
    StuUI->>API: GET /api/attendance/status?token=... (X-Device-Fingerprint)
    API->>DB: Query active Lesson & check DeviceLock
    DB-->>API: Active Lesson + device_lock_seconds=0
    API-->>StuUI: Session Open (course, lesson, radius_meters)

    Student->>StuUI: Confirm Full Name & tap "Check In"
    StuUI->>StuUI: navigator.geolocation.getCurrentPosition()
    StuUI->>API: POST /api/attendance/checkin (token, full_name, lat, lng, fingerprint)

    API->>DB: Verify Lesson active & token == qr_token
    API->>DB: Check DeviceLock by cookie_token / fingerprint / device_id
    alt Device already locked (900s cooldown)
        API-->>StuUI: 429 Too Many Requests (Retry-After)
    else Outside Haversine radius (distance > radius_meters)
        API-->>StuUI: 403 Forbidden ("Outside classroom GPS radius")
    else Valid GPS & Unlocked Device
        API->>DB: Match Student in roster (or create unlisted + AttendanceAlert)
        API->>DB: INSERT AttendanceRecord (distance_meters) & set Student.is_present=True
        API->>DB: INSERT DeviceLock (expires_at=+15m) & COMMIT
        API-->>StuUI: 200 OK + Set-Cookie: device_lock_token (HttpOnly)
        StuUI-->>Student: Display "Checked In!" confirmation & distance badge
    end
```

---

### 3.2 Sequence Diagram 2 — Homework Assignment Creation, Deadline Gate & Scoped AI Peer Comparison

```mermaid
sequenceDiagram
    autonumber
    actor Lecturer
    actor Student
    participant UI as HomeworkReviewPage (React)
    participant Router as HomeworkRouter<br/>(/api/homework)
    participant DB as SQLAlchemy DB<br/>(Assignment & HomeworkSubmission)
    participant AI as Core AI Service<br/>(Gemini / Claude / OpenAI)

    Lecturer->>UI: Open "Create New Assignment" modal (title, description, due_date)
    UI->>Router: POST /api/homework/assignments (X-Lecturer-Pin: 3358, X-User-Role: lecturer)
    Router->>Router: require_lecturer_assignment_access() -> OK
    Router->>DB: INSERT Assignment (course_id, title, description, due_date UTC)
    DB-->>Router: Assignment (id=A1)
    Router-->>UI: 201 Created

    Student->>UI: Open Homework tab -> view published assignments
    UI->>Router: GET /api/homework/assignments?course_id=1&view_role=student&student_name=...
    Router->>DB: SELECT Assignments + student's own HomeworkSubmission
    DB-->>Router: Assignments list
    Router-->>UI: Assignments with is_open, due_date & student_status ("open" | "submitted" | "closed")

    alt Current time > assignment.due_date (Deadline Passed)
        UI-->>Student: Upload & Submit controls disabled ("Closed — Deadline Passed")
        Student->>Router: Attempt direct POST /api/homework/submit (assignment_id=A1)
        Router->>DB: Fetch Assignment(A1) -> now_utc() > due_date
        Router-->>Student: 400 Bad Request ("Submission deadline has passed.")
    else Current time <= assignment.due_date (Assignment Open)
        Student->>UI: Upload code/.zip/GitHub URL & click "Submit"
        UI->>Router: POST /api/homework/submit (FormData: assignment_id=A1, student_name, file/code)
        Router->>DB: Short-lived read: validate Assignment(A1) open & SELECT peers WHERE assignment_id == A1
        DB-->>Router: Rubric + strictly Assignment A1 peer excerpts (excluding current student)
        Note over Router,AI: DB session closed before external network/LLM call
        Router->>AI: generate_text(AIConfig, prompt=rubric + student_code + A1_peers)
        AI-->>Router: Structured JSON (score_estimate, strengths, improvements, student_review_md, lecturer_audit_md)
        Router->>DB: Short-lived write: UPSERT HomeworkSubmission (assignment_id=A1) & COMMIT
        DB-->>Router: Persisted HomeworkSubmission
        Router-->>UI: 200 OK (score, strengths, improvements, student_review_md & peers_compared)
        UI-->>Student: Render AI Feedback & Assignment-Scoped Peer Comparison
    end
```

---

### 3.3 Sequence Diagram 3 — MP4 Lecture Audio Preprocessing & Async Pedagogical Summary

```mermaid
sequenceDiagram
    autonumber
    actor Lecturer
    participant UI as LectureSummaryPage (React)
    participant SumAPI as SummaryRouter (/api/summaries)
    participant Pipe as AudioPipeline (FFmpeg / FFprobe)
    participant AI as STT & LLM Client (core/ai.py)
    participant DB as SQLAlchemy DB

    Lecturer->>UI: Select Lesson, attach lecture.mp4 & click "Generate Report"
    UI->>SumAPI: POST /api/summaries/generate (async_job=true, file=lecture.mp4)
    SumAPI->>SumAPI: Stream upload to temp disk (1 MB chunks) & enqueue background job
    SumAPI-->>UI: 202 Accepted (job_id, status="queued")

    loop Poll every 2.5s while queued/processing
        UI->>SumAPI: GET /api/summaries/jobs/{job_id}
        SumAPI-->>UI: { status: "processing", stage: "Extracting 16 kHz mono audio..." }
    end

    SumAPI->>Pipe: process_media_file_to_transcript(staged_media_path)
    Pipe->>Pipe: ffprobe validation -> ffmpeg (-vn -ac 1 -ar 16000 speech MP3)
    opt Extracted MP3 > 20 MB
        Pipe->>Pipe: Detect silence boundaries & split chunks with 1.5s overlap
    end
    Pipe->>AI: Transcribe audio chunk(s) with retry & deduplicate overlap
    AI-->>Pipe: Timestamped transcript
    SumAPI->>AI: generate_text(PEDAGOGICAL_SYSTEM_PROMPT + transcript)
    AI-->>SumAPI: 5-section JSON pedagogical report
    SumAPI->>DB: Short-lived SessionLocal(): INSERT LectureSummary & COMMIT
    UI->>SumAPI: GET /api/summaries/jobs/{job_id}
    SumAPI-->>UI: { status: "completed", summary: {...} }
    UI-->>Lecturer: Render 5-section report + .md / .docx / .pdf export buttons
```
