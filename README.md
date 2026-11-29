# ClassPulse — Smart Classroom & Pedagogical AI Platform

**ClassPulse** is a full-stack, mobile-ready academic classroom platform engineered for university courses (*Introduction to Software Engineering — Ex2*). It unifies **anti-proxy QR & GPS attendance**, **YOLOv8 computer-vision headcount verification**, **on-the-spot classroom polling**, **structured live/offline student Q&A**, **lecturer-managed homework assignments with deadline enforcement and assignment-scoped LLM peer comparison**, and **automated lecture video pedagogical evaluation** inside a clean, Apple-inspired web interface.

---

## 1. Problem Statement & Project Scope (Checklist Item #1)

### Classroom Pain Points Addressed
University courses suffer from fragmented tooling and manual administrative bottlenecks:
1. **Slow & Proxy-Prone Attendance:** Paper sign-in sheets waste lecture time, while naive QR links are shared remotely in student chat groups ("buddy punching") without verifying physical classroom presence or limiting one check-in per device.
2. **Disconnected Classroom Engagement:** Live Q&A, anonymous feedback, and quick comprehension polls are scattered across external messaging apps with no link to specific courses or sequential lessons.
3. **Opaque & Uncontextualized Homework Feedback:** Students submit code archives without immediate architectural feedback or any sense of how their design compares to class peers, while lecturers lack cross-student architectural comparison tools and strict deadline enforcement in lightweight course tools.
4. **Lack of Pedagogical Self-Review for Lecturers:** Reviewing a 90-minute recorded lecture (`.mp4` or YouTube) to extract structured summaries, pacing insights, *Points to Preserve*, and *Points for Improvement* is prohibitively time-consuming.

### Target Users
- **Lecturers (Course Instructors & TAs):** Unlock Lecturer Mode via PIN (`3358`) to manage courses and rosters, open geolocated QR attendance sessions, run local YOLOv8 classroom photo headcounts, publish polls, reply to public/private student comments, create homework assignments with deadlines, run cross-student comparison audits, and generate pedagogical lecture evaluations.
- **Students:** Access a frictionless mobile-first interface (with a Demo Quick-Login Identity Bar and QR deep-linking) to check in within the classroom GPS radius, vote in live polls, post named/anonymous or lecturer-private questions, submit homework solutions before assignment deadlines, and receive instant AI reviews with anonymized peer comparisons.

### Scope Boundaries

| In-Scope (Implemented in Repository) | Out-of-Scope (Explicitly Excluded) |
| :--- | :--- |
| Multi-course & sequential lesson management (`Lesson 1..N`) with `.csv` / `.xlsx` roster import & export | University-wide ERP / Moodle gradebook SSO integration (SAML / Shibboleth / OAuth2) |
| Time-limited (`15 min`) QR attendance with Haversine GPS radius check, Leaflet map pin/circle picker, `HttpOnly` cookie + SHA-256 device fingerprint lock, and unlisted-student alerts | Native iOS / Android mobile app store binaries (delivered as a responsive mobile web SPA) |
| Local **YOLOv8** (`yolov8n.pt`) classroom photo person detection with numbered bounding-box annotations to spot proxy check-ins | Facial recognition or biometric identification of individual students (strictly privacy-preserving headcount only) |
| Lecturer-created **Assignments** with timezone-aware deadlines (`due_date`), backend deadline enforcement, and `assignment_id`-scoped LLM grading + peer comparison + Cross-Student Matrix | Sandboxed container execution of untrusted student binaries (analysis is static source/AST/LLM code review) |
| On-the-spot multiple-choice **Polls** (`2–5` options) with instant QR projection and live percentage bar charts | Proctored timed online exams or multi-question quiz banks |
| **Live & Offline Comments** scoped to General Course or specific Lessons, supporting Public, Lecturer-Private, and Anonymous modes | Real-time peer-to-peer student chat rooms or direct messaging between students |
| Lecturer-only **Lecture Video Summarization** supporting YouTube URLs, raw transcripts, and large `.mp4` uploads via FFmpeg `16 kHz` mono preprocessing + silence-aware chunking + `.md`/`.docx`/`.pdf` export | Live video streaming / WebRTC classroom conferencing |
| Multi-provider **BYOK (Bring Your Own Key)** AI slide-over drawer (`Google Gemini`, `Anthropic Claude`, `OpenAI GPT`) + Zero-FOUC `Light` / `Dark` / `System` theme engine | Centralized paid SaaS billing or server-side storage of user personal API keys in the database |

---

## 2. Key Features Implemented

- **Geolocated Anti-Proxy QR Attendance (`/attendance`, `/attendance/checkin`):**
  - Interactive **Leaflet** classroom map picker (`LocationPickerMap.jsx`) with OpenStreetMap Nominatim address search, draggable pin, browser GPS auto-locate, and live visual radius circle (`15m–500m`).
  - Backend **Haversine** great-circle distance validation (`calculate_distance_meters`), `15-minute` countdown timer, automatic expired-session synchronization, and dual-layer **Device Lock** (`device_lock_token` `HttpOnly` cookie + browser hardware/canvas SHA-256 fingerprint).
  - Automatic detection of unlisted QR attendees (`AttendanceAlert`) with one-click lecturer approval or removal, plus `.csv` / `.xlsx` session and course-wide attendance exports.
- **Local YOLOv8 Classroom Headcount Verification (`backend/core/vision.py`):**
  - Runs local `ultralytics` **YOLOv8** (`yolov8n.pt`, COCO class `0` = `person`) on uploaded classroom photos—requiring zero external LLM API keys—and renders numbered emerald bounding boxes (`#1..#N`), confidence scores, and discrepancy alerts when digital check-ins exceed physical headcount.
- **Deadline-Enforced Assignments & Assignment-Scoped AI Grading (`/homework`):**
  - Lecturers create structured `Assignment` records with a **Title**, **Instructions / Grading Rubric**, and timezone-aware **Due Date (`due_date`)**.
  - Students select strictly from published assignments, view live countdowns and `Open` / `Submitted` / `Closed (Deadline Passed)` badges, and upload source files, `.zip` archives, `.pdf` documents, pasted code, or public GitHub repository URLs before the deadline.
  - Backend enforces `now_utc() <= due_date` and isolates LLM peer-comparison context strictly to `WHERE assignment_id = current_submission.assignment_id`, ensuring submissions from different assignments never mix. Lecturers also have a one-click **Cross-Student Comparison Matrix** per assignment.
- **On-the-Spot KISS Polls (`/polls`):**
  - Lecturers launch 2–5 option polls in seconds with a scannable QR code; duplicate votes are prevented via composite voter keys (`student_id` + device fingerprint).
- **Live & Offline Course Comments (`/comments`):**
  - Supports **Public** class questions, **Private (Lecturer-Only)** feedback, and **Anonymous** posts (preserving `author_student_id` ownership so anonymous authors still see their own private threads and lecturer replies as `"Anonymous Student (You)"`).
- **ML Lecture Video Summarization & Pedagogical Evaluation (`/summary`):**
  - Restricted strictly to Lecturer Mode. Supports YouTube URLs (`youtube-transcript-api`), `.txt`/`.vtt`/`.srt` transcripts, and full lecture `.mp4`/`.mov`/`.webm` recordings via an **FFmpeg** `16 kHz` mono speech-band audio extraction and silence-aware chunking pipeline (`audio_pipeline.py`), producing a 5-part bilingual (Hebrew RTL / English) pedagogical evaluation exportable to **Markdown (`.md`)**, **Word (`.docx`)**, and **PDF (`.pdf`)**.
- **Apple-Inspired UI & BYOK Multi-Provider AI Drawer:**
  - Built with semantic CSS custom properties (`index.css`, `App.css`), glassmorphic sticky navigation (`backdrop-filter: saturate(180%) blur(20px)`), zero-FOUC `Light` / `Dark` / `System` appearance switching, and a right-edge slide-over AI configuration drawer supporting **Google Gemini**, **Anthropic Claude**, and **OpenAI GPT** with live model discovery (`GET /api/ai/models`) and connection testing (`POST /api/ai/test`).

---

## 3. Tech Stack & Architecture Overview

| Layer | Technologies Used |
| :--- | :--- |
| **Frontend SPA** | React 19 (`19.3.1`), Vite 8 (`8.3.x`), Custom History API Router (`router.jsx`), Leaflet & React-Leaflet (`LocationPickerMap.jsx`), Semantic CSS Custom Properties (Light/Dark/System themes) |
| **Backend API** | Python 3.11+, FastAPI (`0.165.0`), Uvicorn (`0.54.0`), Pydantic v2, Modular Router/Service/Model architecture |
| **Database & ORM** | SQLAlchemy `2.1` (`DeclarativeBase` + typed `Mapped` columns), **Neon Serverless PostgreSQL** (`psycopg` v3) in cloud/multi-device setups with automatic fallback to local **SQLite** (`WAL` mode) and idempotent startup schema migrations |
| **AI, Vision & Media** | Multi-Provider REST AI Client (`Google Gemini`, `Anthropic Claude`, `OpenAI GPT` + `Whisper`), `google-genai`, `youtube-transcript-api`, `ultralytics` **YOLOv8** + Pillow + OpenCV-Headless, **FFmpeg / FFprobe** (`16 kHz` mono speech pipeline) |
| **Data Import / Export** | `pandas`, `openpyxl` (`.csv` / `.xlsx` roster & attendance matrices), `qrcode[pil]`, built-in `.docx` (OOXML) & `.pdf` report generators |

### Repository Layout

```text
.
├── README.md                          # Project overview, scope, setup & documentation index
├── docs/                              # Complete Software Engineering documentation suite
│   ├── SoW.md                         # Statement of Work (Checklist Item #4)
│   ├── SRS.md                         # Software Requirements Specification (Checklist Item #5)
│   ├── client_stories.md              # User Stories & Structured Use Cases (Checklist Item #6)
│   ├── architecture_and_diagrams.md   # Components, Class Diagrams & Sequence Diagrams (Items #7 & #8)
│   ├── tools_report.md                # Technical Tools Evaluation Report (Checklist Item #3)
│   ├── testing_strategy.md            # Testing Strategy & Class-Level Test Plan (Checklist Item #9)
│   └── conclusion.md                  # Assignment Conclusion & Results Summary (Checklist Item #12)
├── Dockerfile                         # Production Docker image (python:3.11-slim + FFmpeg + CPU YOLOv8) for Render
├── .dockerignore                      # Excludes .venv, caches, .git, secrets, tests, and frontend from Docker context
├── netlify.toml                       # Netlify build config (base=frontend, publish=dist) & SPA 200 redirect rule
├── pytest.ini                         # Pytest configuration (testpaths = backend/tests)
├── backend/
│   ├── .env.example                   # Backend environment template (DATABASE_URL, ALLOWED_ORIGINS, optional AI keys)
│   ├── app.py                         # FastAPI entry point, lifespan DB init, CORS, AI & PIN endpoints, SPA static mount
│   ├── requirements.txt               # Python backend & test dependencies (pytest, httpx)
│   ├── migrate_sqlite_to_postgres.py  # Idempotent SQLite -> Neon PostgreSQL data migration utility
│   ├── core/                          # Shared infrastructure (config, database, ai, network, vision)
│   ├── modules/                       # Domain modules (roster, attendance, homework, polls, comments, summary)
│   └── tests/                         # Automated isolated SQLite + mocked-AI pytest suite (24 test cases)
└── frontend/
    ├── .env.example                   # Frontend environment template (VITE_API_URL)
    ├── index.html                     # Zero-FOUC theme boot script & SPA root
    ├── vite.config.js                 # Dev/preview server & /api proxy configuration
    ├── public/
    │   └── _redirects                 # Netlify SPA fallback rule (/* /index.html 200)
    └── src/
        ├── api/client.js              # VITE_API_URL wrapper (Device ID/Fingerprint, Lecturer PIN, BYOK AI headers)
        ├── context/                   # RoleContext (PIN gate + Student Quick-Login) & ThemeContext
        ├── components/                # Glassmorphic Navbar, RoleSwitcher, ThemeSwitcher, AISettingsModal, StudentIdentityBar
        └── features/                  # Feature pages (attendance, comments, polls, summary, homework)
```

---

## 4. Setup, Installation & Running Instructions

### Prerequisites
- **Python** `3.11+` (tested with Python `3.12`)
- **Node.js** `20+` and `npm`
- **FFmpeg & FFprobe** installed on system `PATH` (required only when uploading `.mp4`/video files for Lecture Summarization; YouTube URLs and pasted transcripts work without FFmpeg)

### Step 1 — Backend Setup (`./backend`)

```powershell
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### Step 2 — Environment Variables (Optional `.env`)
ClassPulse runs **zero-config out of the box** using a local SQLite database (`backend/attendance.db`) and browser-supplied BYOK API keys. To use **Neon PostgreSQL** or server-level fallback keys, create `backend/.env` (or root `.env`):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite:///.../backend/attendance.db` | Optional Neon/PostgreSQL connection string (`postgres://` or `postgresql://`); normalized to `postgresql+psycopg://` with `pool_pre_ping=True` & `pool_recycle=300` |
| `ALLOWED_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed CORS origins in production (e.g., `http://localhost:5173,https://your-app.netlify.app`) |
| `LECTURER_PIN` | `3358` | 4-digit Lecturer Mode access code verified via `X-Lecturer-Pin` |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | FastAPI bind address and port |
| `SESSION_DURATION_SECONDS` | `900` (`15 min`) | QR attendance window duration before automatic expiration |
| `DEVICE_LOCK_SECONDS` | `900` (`15 min`) | Cooldown duration preventing a single device from checking in multiple students |
| `STRICT_FINGERPRINT_LOCK` | `true` | Blocks repeat check-ins by SHA-256 browser/hardware fingerprint even if cookies are cleared |
| `PUBLIC_APP_URL` | *(auto-detected)* | Optional public origin override for QR codes (e.g., Cloudflare Tunnel or Render URL) |
| `GEMINI_API_KEY` | *(none)* | Optional server fallback key when no BYOK key is set in the browser drawer |
| `ANTHROPIC_API_KEY` | *(none)* | Optional server fallback key for Claude models |
| `OPENAI_API_KEY` | *(none)* | Optional server fallback key for OpenAI GPT & Whisper STT |
| `STT_MAX_UPLOAD_MB` | `20.0` | Max extracted MP3 size before automatic silence-aware audio chunking (5 MB margin below OpenAI's 25 MB limit) |

Start the FastAPI backend:

```powershell
cd backend
.\.venv\Scripts\python.exe app.py
# API running at http://localhost:8000 (Health check: http://localhost:8000/api/health)
```

### Step 3 — Frontend Setup (`./frontend`)

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
# Frontend running at http://localhost:5173 (proxies /api/* -> http://127.0.0.1:8000)
```

> **Single-Port Production / Demo Mode:** Run `npm --prefix frontend run build` once; `backend/app.py` automatically detects `frontend/dist` and serves both the React SPA and `/api/*` endpoints from `http://localhost:8000/`.

### Quick Demo Credentials
- **Lecturer Mode Unlock PIN:** `3358` (click **Lecturer** in the top-right navbar).
- **AI Key Setup:** Click the **Key icon (`GEMINI` / `CLAUDE` / `OPENAI`)** in the top-right navbar to open the slide-over AI Settings drawer, paste your API key, click **Refresh Models**, and click **Save Settings**.

### Step 4 — Running the Automated Test Suite (`pytest`)
All backend unit and API integration tests run offline against an isolated per-test SQLite database with mocked AI/vision/media services (zero production/local DB writes and zero API credit consumption):

```powershell
# From the repository root:
.\backend\.venv\Scripts\python.exe -m pytest -v

# Or with the backend virtualenv activated:
pytest -v
```

---

## 5. Production Deployment Guide (Render + Netlify + Neon PostgreSQL)

ClassPulse is pre-configured for split-tier cloud deployment using **Neon** (serverless PostgreSQL), **Render** (Dockerized FastAPI backend), and **Netlify** (static React/Vite SPA).

### 5.1 Database — Neon Serverless PostgreSQL
1. Create a new project in [Neon](https://neon.tech) and copy the pooled connection string (`postgresql://USER:PASSWORD@ep-...neon.tech/neondb?sslmode=require`).
2. No manual SQL setup is required: on first startup, `init_db()` automatically creates all tables, indexes, and the default course, while `create_engine(..., pool_pre_ping=True, pool_recycle=300)` prevents stale serverless connection drops.

### 5.2 Backend — Render (Docker Web Service)
1. In [Render](https://render.com), click **New + -> Web Service** and connect this GitHub repository.
2. Configure the service settings:
   - **Language / Runtime:** `Docker`
   - **Root Directory:** *(leave blank — uses root `./Dockerfile` and `./.dockerignore`)*
   - **Dockerfile Path:** `./Dockerfile`
   - **Container Start Command:** Automatically runs `sh -c "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"` (dynamically binding to Render's injected `$PORT`).
   - **Health Check Path:** `/api/health`
3. Add the following **Environment Variables** in Render (see [`backend/.env.example`](./backend/.env.example)):

   | Key | Value |
   | :--- | :--- |
   | `DATABASE_URL` | `postgresql://USER:PASSWORD@ep-...neon.tech/neondb?sslmode=require` |
   | `ALLOWED_ORIGINS` | `https://your-app.netlify.app,http://localhost:5173` |
   | `PUBLIC_APP_URL` | `https://your-app.netlify.app` *(ensures generated QR codes link to your Netlify domain)* |
   | `LECTURER_PIN` | `3358` *(or your custom 4-digit lecturer PIN)* |
   | `GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | *(Optional fallback keys; users can also set BYOK keys in the UI drawer)* |

4. Deploy the service and note your Render backend URL (e.g., `https://classpulse-backend.onrender.com`).

### 5.3 Frontend — Netlify (Static Vite SPA)
1. In [Netlify](https://app.netlify.com), click **Add new site -> Import an existing project** and select this GitHub repository.
2. Build settings are detected automatically from [`netlify.toml`](./netlify.toml) (and SPA deep-link routing is enforced by both `netlify.toml` and [`frontend/public/_redirects`](./frontend/public/_redirects)):
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `frontend/dist` *(or `dist` relative to `frontend`)*
3. Under **Site configuration -> Environment variables**, set (see [`frontend/.env.example`](./frontend/.env.example)):

   | Key | Value |
   | :--- | :--- |
   | `VITE_API_URL` | `https://classpulse-backend.onrender.com` *(no trailing slash needed)* |

4. Trigger a deploy. Once Netlify assigns your production domain (`https://your-app.netlify.app`), ensure it is listed in `ALLOWED_ORIGINS` and `PUBLIC_APP_URL` on Render.

---

## 6. Documentation Index (`/docs`)

All formal Software Engineering deliverables are maintained in the [`/docs`](./docs/) directory:

1. **[Statement of Work (`docs/SoW.md`)](./docs/SoW.md)** — Project background, objectives, modular deliverables, project phases/milestones, assumptions, constraints, and acceptance criteria *(Checklist Item #4)*.
2. **[Software Requirements Specification (`docs/SRS.md`)](./docs/SRS.md)** — User roles, complete Functional Requirements (`FR-*`), Non-Functional Requirements (`NFR-*`), and full REST API endpoint catalog *(Checklist Item #5)*.
3. **[Client Stories & Use Cases (`docs/client_stories.md`)](./docs/client_stories.md)** — User stories with acceptance criteria and structured Use Case specifications covering main and error flows *(Checklist Item #6)*.
4. **[Architecture, Class & Sequence Diagrams (`docs/architecture_and_diagrams.md`)](./docs/architecture_and_diagrams.md)** — Software component breakdown, low-level Mermaid `classDiagram` of SQLAlchemy models & services, and end-to-end Mermaid `sequenceDiagram`s *(Checklist Items #7 & #8)*.
5. **[Technical Tools Evaluation Report (`docs/tools_report.md`)](./docs/tools_report.md)** — Comparative evaluation and hands-on engineering trade-offs across FastAPI, React + Vite + CSS Tokens, PostgreSQL/SQLite, Multi-LLM BYOK, FFmpeg, Leaflet, and YOLOv8 *(Checklist Item #3)*.
6. **[Testing Strategy & Class-Level Test Plan (`docs/testing_strategy.md`)](./docs/testing_strategy.md)** — Multi-tier test strategy and concrete test cases mapped directly to backend classes, services, and edge cases *(Checklist Item #9)*.
7. **[Conclusion & Results Summary (`docs/conclusion.md`)](./docs/conclusion.md)** — Final project outcomes, KISS architectural reflection, key engineering lessons, and future roadmap *(Checklist Item #12)*.
