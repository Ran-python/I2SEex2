# ClassPulse (`I2SEex2`) — Smart Classroom & Pedagogical AI Platform

> **Ariel University — Introduction to Software Engineering (OOP / OOD)**  
> **Ex2: Vibe Coding & Deep Designing — Web-Based Teaching Tool**
>
> - **Live Web Application (Netlify — Desktop & Smartphone KISS App):** [https://i2seex2.netlify.app](https://i2seex2.netlify.app)
> - **Live Backend API & Interactive Swagger Docs (Render):** [https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs)
> - **Live API Health Endpoint:** [https://i2seex2.onrender.com/api/health](https://i2seex2.onrender.com/api/health)
> - **Demo Lecturer Unlock PIN:** `3358`

**ClassPulse (`I2SEex2`)** is a standalone, mobile-ready, LLM-native classroom web application built to replace fragmented, clunky academic utilities with a fast, **KISS (Keep It Simple, Stupid)** teaching toolkit. It unifies **one-tap smartphone QR & GPS attendance**, **YOLOv8/OpenCV classroom photo student counting**, **online/offline CSV & Excel attendance spreadsheets**, **real-time & offline student comments**, **on-the-spot KISS polls**, **ML/LLM summaries for Zoom/Meet/Google Classroom lecture recordings**, and **deep assignment-scoped LLM homework reviews with peer comparisons**.

> [!IMPORTANT]
> ### 🔑 Important Note — Full Lecturer Access
> To explore and test all administrative and lecturer-only features of the platform (creating assignments with deadlines, generating QR attendance sessions, running classroom headcounts, creating live polls, and generating AI lecture summaries), use the following Lecturer Access Code:
>
> **Lecturer Code:** `3358`

---

## 1. Problem Statement & Project Scope (To-Do Checklist Item #1)

### Problem Statement
As stated in the Ex2 challenge: *"The current use of online teaching tools are not 'doing it' — we need better, simpler, and LLM-ready tools for proper learning."*  
In university classrooms today:
1. **Manual & Spoof-Prone Attendance:** Paper sign-in sheets waste lecture time, while static links are shared in chat groups ("buddy punching") without verifying physical classroom presence, counting actual attendees in the room, or exporting clean spreadsheets.
2. **Scattered Student Feedback & Polling:** Real-time questions, offline course suggestions, and quick comprehension checks are split across external apps with no connection to course lessons.
3. **Shallow Video Summaries:** Built-in auto-summaries from conferencing tools (e.g., Zoom's default summary — *"nothing to write home about"*) miss technical terminology, chronological structure, and actionable pedagogical coaching.
4. **Isolated Homework Grading:** Students submit code or GitHub repositories without immediate design feedback or any insight into how their OOP architecture compares against classmates solving the exact same assignment.

### Target Users
- **Lecturers (Course Instructors & TAs):** Unlock Lecturer Mode via PIN (`3358`) to manage courses and rosters, project geolocated QR attendance codes, count students automatically from a classroom photo via **YOLOv8**, export online/offline `.csv`/`.xlsx` spreadsheets, launch on-the-spot polls, respond to public/private student comments, publish homework assignments with deadlines, run cross-student comparison matrices, and generate ML/LLM lecture video summaries.
- **Students:** Open the lightweight mobile web app ([https://i2seex2.netlify.app](https://i2seex2.netlify.app)) on any smartphone—with zero app-store installation—to check in via QR, vote in live polls, post real-time or offline comments/suggestions (public, lecturer-private, or anonymous), submit homework before the deadline, and read individualized AI design reviews with anonymized peer comparisons.

### Assignment Guidelines & Q&A Compliance
- **Standalone KISS Web App (Guideline #1):** Requires **no integration with Moodle, Zoom APIs, or מידע אישי (Personal Information Portal)**. Everything runs self-contained in the browser and is ready for a live 10-minute classroom demo.
- **Student Privacy — No ID Numbers (`ת"ז`) in Rosters (Q&A #6):** Per Q&A #6 (*"delete the ID# from the list of students"*), student rosters, CSV/Excel imports, and attendance check-ins operate by **Student Name** without requiring or exposing national/student ID numbers (`ת"ז`) in class lists (an optional nullable legacy field is retained strictly for backward schema safety).
- **Vibe Coding & Deep Designing Philosophy (Guideline #2–#3 & Item #10):** Combines rigorous upfront OOD/SRS/Diagram engineering with proven open-source building blocks (`FastAPI`, `SQLAlchemy`, `React`, `Leaflet`, `Ultralytics YOLOv8`, `FFmpeg`) composed into a cohesive working production system.

### Explicit Scope Boundaries

| In-Scope (Implemented & Deployed Live) | Out-of-Scope (Explicitly Excluded per Guidelines) |
| :--- | :--- |
| Multi-course & sequential lesson (`Lesson 1..N`) management with privacy-safe roster import & online/offline `.csv` / `.xlsx` spreadsheets | External integration with **Moodle**, **Zoom OAuth**, or university **מידע אישי** portals |
| Smartphone QR attendance (`15 min` window) + Leaflet GPS radius check + `HttpOnly`/SHA-256 device lock + local **YOLOv8** classroom photo headcount | Requiring or displaying sensitive student national ID numbers (`ת"ז`) on class rosters, or facial/biometric recognition |
| Real-time & offline **Comments / Suggestions** (`public`, `private` to lecturer, and `anonymous` with author reply tracking) | Peer-to-peer student direct messaging or unmoderated chat rooms |
| On-the-spot **KISS Polls** (`2–5` options) with instant QR projection and live percentage bar charts | Proctored multi-hour online exams |
| Lecturer-only **ML Lecture Video Summarization** for Zoom / Google Meet / Google Classroom `.mp4` recordings (FFmpeg `16 kHz` mono + chunked STT) & YouTube links | Live WebRTC video conferencing hosting |
| Lecturer-created **Assignments** with deadlines (`due_date`), deep LLM homework review (files, `.zip`, GitHub repos), and `assignment_id`-scoped peer comparison | Executing untrusted student binaries inside server containers (analysis is static source/architectural LLM review) |
| Multi-provider **BYOK** AI Settings drawer (`Gemini`, `Claude`, `OpenAI`) + Apple-inspired `Light` / `Dark` / `System` UI | Storing personal user API keys in server database tables |

---

## 2. Ex2 Core Features Implemented (Features #1–#5)

1. **Core Feature 1 (Main Feature) — Automatic/Simple Attendance, YOLOv8 Photo Student Count & Online/Offline Spreadsheets (`/attendance`):**
   - **Smartphone Check-In:** Lecturer pins the classroom on an interactive **Leaflet** map (`LocationPickerMap.jsx`) and projects a 15-minute QR code; students scan and check in with one tap inside the Haversine GPS radius, protected by a dual-layer `DeviceLock` against proxy check-ins.
   - **Automatic Classroom Photo Counting (YOLOv8 + OpenCV/Pillow):** Lecturer snaps/uploads a photo of the lecture hall (`POST /api/attendance/lessons/{id}/photo-headcount`); local **YOLOv8** (`yolov8n.pt`, COCO `person` class) counts attendees automatically without needing an LLM API key, renders numbered emerald bounding boxes (`#1..#N`), and flags discrepancies against digital check-ins.
   - **Online & Offline Spreadsheets:** Live searchable/filterable online attendance table (`נוכח` / `לא נוכח`) paired with one-click offline **CSV (`.csv`)** and **Excel (`.xlsx`)** exports per lesson and across the entire course (`GET /api/attendance/export`, `GET /api/attendance/export-course`).
2. **Core Feature 2 — Real-Time & Offline Student Comments & Suggestions (`/comments`):**
   - Students submit comments or course suggestions either live during an active lesson or offline under General Course scope, choosing **Public**, **Lecturer-Private**, or **Anonymous** mode (preserving `author_student_id` so anonymous students still see lecturer replies as `"Anonymous Student (You)"`).
3. **Core Feature 3 — On-the-Spot KISS Polls (`/polls`):**
   - Lecturers launch a 2–5 option question on current learning material in under 10 seconds with an instant scannable QR code; students vote from their smartphones (`1` vote per student/device) while live percentage bars update on screen.
4. **Core Feature 4 — ML/AI Summary for Recorded Class Videos (`/summary`):**
   - Built for lecture videos recorded via **Zoom, Google Meet, Google Classroom** (`.mp4`, `.mov`, `.webm`), YouTube URLs, or caption files (`.vtt`, `.srt`, `.txt`).
   - Streams video uploads through an **FFmpeg** `16 kHz` mono speech-band preprocessor with silence-aware chunking (`audio_pipeline.py`), generating a rich 5-part bilingual (Hebrew RTL / English) pedagogical evaluation (*Executive Summary*, *Chronological & Pedagogical Evaluation*, *Points to Preserve*, *Points for Improvement*, *Action Items*) exportable to **`.md`**, **`.docx`**, and **`.pdf`**.
5. **Core Feature 5 — Deep LLM Homework Review & Assignment-Scoped Peer Comparison (`/homework`):**
   - Lecturers publish `Assignment` records with a **Title**, **Instructions / Rubric**, and timezone-aware **Deadline (`due_date`)**.
   - Students select an open assignment and submit code files, `.zip` archives, `.pdf` docs, or **public GitHub repository URLs** (per Q&A #4) before `due_date` (late submissions are blocked on both UI and backend).
   - The grading engine evaluates correctness, SOLID/OOP design, strengths, and improvements while comparing the student's work **strictly against anonymized peer submissions in the exact same `assignment_id`**, alongside a lecturer **Cross-Student Comparison Matrix**.

---

## 3. Ex2 To-Do Checklist Traceability (`#1–#12`)

| # | Ex2 To-Do Item | Deliverable / Location in Repository |
| :-: | :--- | :--- |
| **1** | Create repository; define problem & scope in `README` | [Section 1 of `README.md`](#1-problem-statement--project-scope-to-do-checklist-item-1) |
| **2** | Live repository & deployed application ready for submission | Web App: [https://i2seex2.netlify.app](https://i2seex2.netlify.app) · API Docs: [https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs) |
| **3** | Perform technical-related tools report (tested in real life) | [`docs/tools_report.md`](./docs/tools_report.md) |
| **4** | Define a Statement of Work (`SoW`) document | [`docs/SoW.md`](./docs/SoW.md) |
| **5** | Define a Software Requirements Specification (`SRS`) | [`docs/SRS.md`](./docs/SRS.md) |
| **6** | Define main use cases (client stories) | [`docs/client_stories.md`](./docs/client_stories.md) |
| **7** | Define main software components | [`docs/architecture_and_diagrams.md` — Section 1](./docs/architecture_and_diagrams.md#1-main-software-components-checklist-item-7) |
| **8** | Define low-level class diagrams & sequence diagrams | [`docs/architecture_and_diagrams.md` — Sections 2 & 3](./docs/architecture_and_diagrams.md#2-low-level-class-diagram-checklist-item-8) |
| **9** | Define a testing strategy addressing the classes in #7/#8 | [`docs/testing_strategy.md`](./docs/testing_strategy.md) + `24` automated tests in [`backend/tests/`](./backend/tests/) |
| **10** | Implement (vibe code + compose) a KISS demo web application | Full-stack app in [`./frontend`](./frontend/) + [`./backend`](./backend/) |
| **11** | Perform a live demo in class | Deployed live at [https://i2seex2.netlify.app](https://i2seex2.netlify.app) (plus local / Cloudflare Tunnel support) |
| **12** | Conclude the assignment; short description of results | [`docs/conclusion.md`](./docs/conclusion.md) |

---

## 4. Tech Stack & Repository Layout

| Layer | Technologies Used |
| :--- | :--- |
| **Frontend SPA (Netlify)** | React 19 (`19.3.1`), Vite 8 (`8.3.x`), Custom History API Router (`router.jsx`), Leaflet & React-Leaflet (`LocationPickerMap.jsx`), Apple-inspired CSS Variables (`Light` / `Dark` / `System`) |
| **Backend API (Render Docker)** | Python `3.11+`, FastAPI (`0.165.0`), Uvicorn (`0.54.0`), Pydantic v2, Modular Router/Service/Model architecture |
| **Database & ORM (Neon / SQLite)** | SQLAlchemy `2.1`, **Neon Serverless PostgreSQL** (`psycopg` v3, `pool_pre_ping=True`, `pool_recycle=300`) with automatic local **SQLite (`WAL`)** fallback |
| **AI, Vision & Media** | Multi-Provider BYOK Client (`Google Gemini`, `Anthropic Claude`, `OpenAI GPT` + `Whisper`), `youtube-transcript-api`, `ultralytics` **YOLOv8** + OpenCV-Headless + Pillow, **FFmpeg / FFprobe** (`16 kHz` mono speech pipeline) |
| **Spreadsheets & Exports** | `pandas`, `openpyxl` (`.csv` / `.xlsx` attendance & roster files), `qrcode[pil]`, built-in `.docx` & `.pdf` report generators |

```text
.
├── README.md                          # Live demo links, problem & scope, Ex2 checklist matrix & setup guide
├── docs/                              # Complete Software Engineering documentation suite
│   ├── SoW.md                         # Statement of Work (Checklist Item #4)
│   ├── SRS.md                         # Software Requirements Specification (Checklist Item #5)
│   ├── client_stories.md              # User Stories & Structured Use Cases (Checklist Item #6)
│   ├── architecture_and_diagrams.md   # Main Components, Class Diagram & Sequence Diagrams (Items #7 & #8)
│   ├── tools_report.md                # Real-Life Technical Tools Evaluation Report (Checklist Item #3)
│   ├── testing_strategy.md            # Class-Aligned Testing Strategy & Test Plan (Checklist Item #9)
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
        ├── api/client.js              # Smart API URL resolver (Netlify -> Render, Local/Tunnel -> Vite proxy)
        ├── context/                   # RoleContext (PIN gate + Student Quick-Login) & ThemeContext
        ├── components/                # Glassmorphic Navbar, RoleSwitcher, ThemeSwitcher, AISettingsModal, StudentIdentityBar
        └── features/                  # Feature pages (attendance, comments, polls, summary, homework)
```

---

## 5. Local Setup, Testing & Running Instructions

### Prerequisites
- **Python** `3.11+` · **Node.js** `20+` & `npm` · **FFmpeg & FFprobe** on `PATH` *(needed only for `.mp4` video uploads; YouTube & text transcripts work without FFmpeg)*.

### Step 1 — Start the Backend (`./backend`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
# Local API: http://localhost:8000 | Swagger Docs: http://localhost:8000/docs
```

### Step 2 — Start the Frontend (`./frontend`)
```powershell
cd frontend
npm install
npm run dev
# Local Web App: http://localhost:5173 (proxies /api/* -> http://127.0.0.1:8000)
```
### Step 3(recommended) — Start a tunnel(cloudflare)
```cmd
winget install --id Cloudflare.cloudflared
npx cloudflared tunnel --url http://localhost:5173
```

### Step 4 — Run the Automated Test Suite (`pytest`)
All 24 unit and integration tests run offline against an isolated per-test SQLite database with mocked AI/vision/media services:
```powershell
.\backend\.venv\Scripts\python.exe -m pytest -v
```

### Environment Variables Summary

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | Local SQLite (`attendance.db`) | Neon PostgreSQL URL (`postgres://` or `postgresql://`), normalized to `postgresql+psycopg://` with `pool_pre_ping=True` & `pool_recycle=300` |
| `ALLOWED_ORIGINS` | Local & tunnel origins | Comma-separated CORS origins in production (`https://i2seex2.netlify.app,http://localhost:5173`) |
| `PUBLIC_APP_URL` | *(auto-detected)* | Public frontend URL encoded into generated QR codes (`https://i2seex2.netlify.app`) |
| `LECTURER_PIN` | `3358` | 4-digit Lecturer Mode access code verified via `X-Lecturer-Pin` |
| `SESSION_DURATION_SECONDS` / `DEVICE_LOCK_SECONDS` | `900` (`15 min`) | QR session expiration window and anti-proxy per-device cooldown |
| `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | *(none)* | Optional server fallback AI keys (users can also enter BYOK keys in the top-right UI drawer) |
| `VITE_API_URL` *(Frontend)* | `""` (relative `/api`) | Set on Netlify to `https://i2seex2.onrender.com`; leave empty locally or on Cloudflare Tunnels |

---

## 6. Live Production Deployment Architecture (Netlify + Render + Neon)

- **Frontend — Netlify ([https://i2seex2.netlify.app](https://i2seex2.netlify.app)):** Built from `frontend/` (`npm run build` -> `frontend/dist`) via [`netlify.toml`](./netlify.toml) and [`frontend/public/_redirects`](./frontend/public/_redirects) (`/* /index.html 200`), configured with `VITE_API_URL=https://i2seex2.onrender.com`.
- **Backend — Render Docker Web Service ([https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs)):** Built from root [`Dockerfile`](./Dockerfile) (`python:3.11-slim` + `ffmpeg` + CPU `torch`/`ultralytics`), running `uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}` with `ALLOWED_ORIGINS=https://i2seex2.netlify.app,http://localhost:5173` and `PUBLIC_APP_URL=https://i2seex2.netlify.app`.
- **Database — Neon Serverless PostgreSQL:** Connected via `DATABASE_URL` with `sslmode=require`, `pool_pre_ping=True`, and `pool_recycle=300`.

---

## 7. Documentation Index (`/docs`)

1. **[Statement of Work (`docs/SoW.md`)](./docs/SoW.md)** — Objectives, modular deliverables, milestones, constraints, Q&A compliance, and acceptance criteria *(Item #4)*.
2. **[Software Requirements Specification (`docs/SRS.md`)](./docs/SRS.md)** — Roles, Functional (`FR-*`) & Non-Functional (`NFR-*`) requirements, and full REST API catalog *(Item #5)*.
3. **[Client Stories & Use Cases (`docs/client_stories.md`)](./docs/client_stories.md)** — User stories with acceptance criteria and structured Use Case flows *(Item #6)*.
4. **[Architecture, Class & Sequence Diagrams (`docs/architecture_and_diagrams.md`)](./docs/architecture_and_diagrams.md)** — Component breakdown, low-level Mermaid `classDiagram`, and runtime `sequenceDiagram`s *(Items #7 & #8)*.
5. **[Technical Tools Evaluation Report (`docs/tools_report.md`)](./docs/tools_report.md)** — Real-life comparative evaluation of FastAPI, React/Vite, Neon/SQLite, YOLOv8, FFmpeg, and LLMs *(Item #3)*.
6. **[Testing Strategy & Class-Level Test Plan (`docs/testing_strategy.md`)](./docs/testing_strategy.md)** — Multi-tier testing plan mapped to classes/methods and `pytest` suite guide *(Item #9)*.
7. **[Conclusion & Results Summary (`docs/conclusion.md`)](./docs/conclusion.md)** — Final outcomes, live deployment summary, engineering takeaways, and future roadmap *(Item #12)*.
