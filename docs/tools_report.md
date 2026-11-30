# Technical Tools Evaluation Report — ClassPulse (`I2SEex2`)

This report documents the comparative evaluation, real-life classroom & cloud experiments, trade-offs, and selection rationale for every major technology integrated into **ClassPulse (`I2SEex2`)** *(Checklist Item #3)*, deployed live at [https://i2seex2.netlify.app](https://i2seex2.netlify.app) and [https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs).

---

## 1. Executive Summary Matrix

| Architectural Concern | Selected Tool in ClassPulse | Alternatives Evaluated | Primary Selection Driver |
| :--- | :--- | :--- | :--- |
| **Backend Web Framework** | **FastAPI (`0.165`) + Pydantic v2** | Flask, Django REST Framework, Express.js | Native async/multipart handling, automatic validation (`422`), Dependency Injection (`Depends`), and Python ML/CV ecosystem compatibility. |
| **Frontend Build & UI** | **React 19 + Vite 8 + Semantic CSS Variables** | Next.js, Create React App, Tailwind CSS | Sub-second Vite builds (`< 1s`), zero-FOUC Light/Dark/System CSS token switching, and zero PostCSS/utility-class bloat. |
| **Database & ORM** | **SQLAlchemy `2.1` + Neon PostgreSQL / SQLite (`WAL`)** | MongoDB, Prisma, Raw `sqlite3` | Single typed ORM model base running identically on cloud Neon PostgreSQL and zero-config local SQLite fallback. |
| **Attendance Verification** | **Haversine GPS + Leaflet Map + Device Fingerprint** | Wi-Fi Subnet / IP Matching, Bluetooth Beacons | Works reliably over 4G/5G cellular and HTTPS tunnels where carrier NAT breaks Wi-Fi IP subnet matching. |
| **Classroom Headcount** | **Local Ultralytics YOLOv8 (`yolov8n.pt`) + OpenCV/Pillow** | Cloud Multimodal Vision LLMs, OpenCV Haar Cascades | Zero API key or per-image cost, deterministic person bounding boxes (`#1..#N`) tested on real lecture-hall photos, and full student privacy. |
| **AI / LLM Integration** | **Custom Unified BYOK REST Client (`core/ai.py`)** | LangChain, Single-Vendor SDK Lock-in | Supports `Google Gemini`, `Anthropic Claude`, and `OpenAI` interchangeably with zero heavy framework overhead and live `/models` discovery. |
| **Video Lecture Processing** | **FFmpeg (`16 kHz` Mono MP3) + Silence Chunking** | Zoom Auto-Summary, Raw `.mp4` Multimodal Uploads | Far richer than Zoom's basic auto-summary; compresses 500 MB Zoom/Meet/Classroom `.mp4` videos to `< 20 MB` speech tracks and eliminates `502` timeouts. |
| **Cloud Deployment** | **Netlify (SPA) + Render (Docker) + Neon PostgreSQL** | Single-VM EC2, Heroku, Local-Only Dev Server | Zero-downtime static CDN (`i2seex2.netlify.app`), containerized FFmpeg/YOLOv8 runtime (`i2seex2.onrender.com`), and serverless Postgres pooling. |

---

## 2. Detailed Comparative Evaluations & Hands-On Findings

### 2.1 Backend Framework: FastAPI vs. Flask & Django REST Framework
- **Alternatives Tested / Considered:**
  - *Flask:* Lightweight, but lacks built-in request/form schema validation, native `UploadFile` streaming ergonomics, and typed dependency injection.
  - *Django REST Framework (DRF):* Batteries-included, but introduces heavyweight ORM/auth conventions ill-suited for a nimble PIN-gated classroom demo and custom dual-DB migration workflow.
- **Hands-On Findings with FastAPI:**
  - FastAPI's `Depends(require_lecturer_assignment_access)` and `Depends(require_lecturer_pin)` allowed declarative `403 Forbidden` role protection across routers without repetitive boilerplate.
  - Combining `Form(...)` and `UploadFile` made multipart endpoints (`/api/homework/submit` and `/api/summaries/generate`) clean and self-validating.
  - **Single-Port Deployment Win:** Mounting Vite's compiled `frontend/dist` directly inside `backend/app.py` allowed the entire full-stack platform to be served from a single FastAPI port when needed.

### 2.2 Frontend Stack: React 19 + Vite 8 + Semantic CSS Custom Properties vs. Tailwind CSS
- **Alternatives Considered:**
  - *Tailwind CSS:* Rapid utility classes, but leads to verbose JSX strings when styling complex Light/Dark glassmorphic surfaces (`backdrop-filter`, multi-layered Apple shadows, and semantic alert badges) and adds extra PostCSS build configuration.
- **Hands-On Findings with Semantic CSS Tokens (`index.css` + `App.css`):**
  - Defining semantic variables (`--bg`, `--surface`, `--surface-glass`, `--primary`, `--success-soft`, `--warning-text`, etc.) under `:root` and `[data-theme="dark"]` enabled an authentic **Apple-inspired aesthetic** with zero runtime CSS-in-JS overhead.
  - Pairing `ThemeContext.jsx` with a 10-line synchronous `<script>` in `frontend/index.html` completely eliminated Flash of Incorrect Theme (FOUC) on page reload.
  - Vite 8 compiled all 84 frontend modules (including React 19 and Leaflet) in **`~0.5–0.8 seconds`**.

### 2.3 Persistence Layer: SQLAlchemy 2.1 with Dual Neon PostgreSQL & SQLite (`WAL`)
- **Hands-On Findings & Real Engineering Pitfalls Solved:**
  1. **Zero-Setup Local + Cloud Multi-Device Support:** When `DATABASE_URL` points to Neon PostgreSQL, ClassPulse uses connection pooling (`pool_pre_ping=True`, `pool_recycle=300`); when unset, it falls back seamlessly to `backend/attendance.db` with `PRAGMA journal_mode=WAL` so concurrent dashboard polling never locks writes.
  2. **Solving `IdleInTransactionSessionTimeout` on Serverless Postgres:** During hands-on testing of long `.mp4` lecture summaries and deep LLM homework reviews, holding a FastAPI `Depends(get_db)` session open across a 60–120 second external AI/FFmpeg call caused Neon PostgreSQL to terminate the idle transaction! Refactoring `/api/summaries/generate` and `/api/homework/submit` to use short-lived `with SessionLocal() as db:` blocks (~5 ms metadata read -> close -> run AI/FFmpeg -> ~5 ms result write) made persistence 100% resilient.
  3. **Timezone-Aware Deadlines:** Using `DateTime(timezone=True)` alongside an `ensure_utc()` normalization helper guaranteed identical deadline enforcement (`now_utc() <= due_date`) across both PostgreSQL (`TIMESTAMPTZ`) and SQLite (ISO string storage).

### 2.4 Attendance Verification: Pivoting from Wi-Fi IP/Subnet to GPS + Leaflet + YOLOv8
- **Initial Approach & Why We Pivoted:**
  - Early prototypes validated classroom presence by comparing the student's client IP against the lecturer's local Wi-Fi `/24` subnet.
  - **Hands-On Finding:** In real university classrooms, students frequently use 4G/5G mobile data (carrier CGNAT), university eduroam VLANs isolate student and faculty subnets, and HTTPS reverse proxies (such as Cloudflare Quick Tunnels) mask LAN topology.
- **Selected Solution:**
  1. **Geolocation + Haversine Radius (`service.py` + `LocationPickerMap.jsx`):** Because desktop/laptop browsers lack hardware GPS and report coarse IP locations, we built an interactive **Leaflet** map picker with **OpenStreetMap Nominatim** search so lecturers can pin the exact lecture hall and visualize the meter radius (`50m` default) before opening the QR code.
  2. **Dual-Layer Device Lock:** Combining an `HttpOnly` cookie with a client SHA-256 hardware/canvas fingerprint prevents a student inside the room from logging out and checking in absent friends.
  3. **Local YOLOv8 Classroom Headcount (`core/vision.py`):** Instead of sending classroom photos to external cloud Vision APIs (which raises privacy concerns, latency, and hallucinated counts), we integrated local **Ultralytics YOLOv8 (`yolov8n.pt`)**. It counts COCO `person` instances locally in `< 1 second`, draws numbered emerald bounding boxes (`#1..#N`), and requires **zero API key**.

### 2.5 Multi-Provider BYOK AI Integration (`Gemini`, `Claude`, `OpenAI`)
- **Hands-On Findings:**
  - Hardcoding a single model identifier (such as legacy `gemini-1.5-flash`) caused `404 model not found` errors as provider catalogs evolved.
  - Building `GET /api/ai/models` to query each provider's live model catalog (`Google Generative Language API`, `Anthropic /v1/models`, `OpenAI /v1/models`) with a 5-minute TTL cache—and housing configuration in a clean top-right **Slide-Over BYOK Drawer**—gave lecturers and students complete freedom to use whichever API key they already have.

### 2.6 Video Preprocessing: FFmpeg `16 kHz` Mono + Silence-Aware Chunking
- **Hands-On Findings:**
  - Uploading raw 150–400 MB `.mp4` lecture files directly over HTTP proxies or into raw multimodal endpoints caused Vite proxy `502` timeouts and hit OpenAI Whisper's hard `25 MB` per-request upload limit.
  - Adding an **FFmpeg** preprocessing pipeline (`-vn -ac 1 -ar 16000` with speech-band filtering at `48 kbps` MP3) compressed a 60-minute video down to `~21 MB` without losing speech intelligibility. For longer lectures exceeding `20 MB`, `silencedetect`-guided chunking with `1.5s` overlap and async job polling (`202 Accepted` + `/api/summaries/jobs/{job_id}`) made multi-hour lecture processing completely reliable.

### 2.7 AI-Assisted Development Workflow
- **Workflow Observation:** Breaking work into strictly scoped vertical iterations—(1) GPS + Leaflet Attendance, (2) FFmpeg Audio Pipeline, (3) Local YOLOv8 Vision, (4) Apple-Inspired Theme/UI Refactor, and (5) Assignment-Scoped Homework Refactor—while verifying builds (`vite build`) and database migrations after every iteration kept velocity high without introducing regressions across unrelated modules.
