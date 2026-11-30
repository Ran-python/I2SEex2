# Assignment Conclusion & Results Summary — ClassPulse (`I2SEex2`)

**Project:** ClassPulse (`I2SEex2`) — Smart Classroom & Pedagogical AI Platform  
**Course:** Ariel University — Introduction to Software Engineering (OOP / OOD), *Ex2: Vibe Coding & Deep Designing*  
**Live Production Web App (Netlify):** [https://i2seex2.netlify.app](https://i2seex2.netlify.app)  
**Live Backend API & Swagger Docs (Render):** [https://i2seex2.onrender.com/docs](https://i2seex2.onrender.com/docs)  

---

## 1. Final Project Outcomes (Checklist Item #12)

**ClassPulse (`I2SEex2`)** delivers a complete, standalone, KISS web-based teaching platform—deployed live on **Netlify**, **Render (Docker)**, and **Neon Serverless PostgreSQL**—satisfying all five Ex2 core features and classroom guidelines:

1. **Core Feature 1 (Main Feature) — Simple Attendance, YOLOv8 Classroom Photo Counting & Spreadsheets:** Replaced spoof-prone static links and brittle Wi-Fi subnet checks with **one-tap smartphone QR + Haversine GPS radius verification**, an interactive **Leaflet** classroom map picker, **dual-layer anti-proxy device locking**, **local YOLOv8 + OpenCV/Pillow student counting** with visual `#1..#N` bounding boxes, and **online/offline CSV (`.csv`) & Excel (`.xlsx`) attendance spreadsheets** (with student `ת"ז` ID numbers omitted per Q&A #6).
2. **Core Feature 2 — Real-Time & Offline Student Comments & Suggestions:** Delivered a course- and lesson-scoped Q&A feed supporting **Public**, **Lecturer-Private**, and **Anonymous** participation while preserving reply visibility for anonymous authors.
3. **Core Feature 3 — On-the-Spot KISS Polls:** Integrated instant QR-projected multiple-choice **Polls** on current learning materials with duplicate-vote protection (`409 Conflict`) and real-time percentage bars.
4. **Core Feature 4 — ML/AI Lecture Video Summarization (Zoom, Meet, Google Classroom & YouTube):** Built an **FFmpeg `16 kHz` mono speech preprocessing** and **silence-aware chunking** pipeline that turns recorded class videos into bilingual (Hebrew RTL / English) 5-section pedagogical evaluations exportable to `.md`, `.docx`, and `.pdf`—far surpassing generic built-in conferencing auto-summaries.
5. **Core Feature 5 — Deep LLM Homework Review & Assignment-Scoped Peer Comparison:** Enabled lecturers to publish `Assignment` records with timezone-aware deadlines (`due_date`) while students submit code files, `.zip` archives, or public **GitHub repositories** before the deadline to receive rubric-aware OOP reviews and **anonymized peer comparisons isolated strictly by `assignment_id`**, alongside a lecturer **Cross-Student Comparison Matrix**.
6. **Modern Apple-Inspired UX, Standalone KISS Design & Automated Quality:** Unified all modules under a glassmorphic sticky navbar, zero-FOUC `Light` / `Dark` / `System` themes, a slide-over **BYOK AI Settings drawer** (`Gemini`, `Claude`, `OpenAI`), zero external Moodle/Zoom/מידע אישי coupling (Guideline #1), and a **24-test automated `pytest` suite**.

---

## 2. What Worked Exceptionally Well

- **Vibe Coding Meets Deep OOD Modularity:** Isolating each classroom domain (`roster`, `attendance`, `homework`, `polls`, `comments`, `summary`) into its own self-contained FastAPI router/model package and matching `frontend/src/features/*` slice allowed rapid vertical iterations without breaking sibling modules.
- **Live Cloud + Local Classroom Demo Readiness:** Deploying the frontend to **Netlify** ([`https://i2seex2.netlify.app`](https://i2seex2.netlify.app)), the Dockerized FastAPI + FFmpeg + YOLOv8 backend to **Render** ([`https://i2seex2.onrender.com/docs`](https://i2seex2.onrender.com/docs)), and persistence to **Neon PostgreSQL** (with automatic local SQLite fallback) made 10-minute live classroom demonstrations effortless across student smartphones.
- **Right-Tool-for-the-Job AI Engineering:** Using local **YOLOv8** (`yolov8n.pt`) for deterministic, zero-cost, privacy-preserving classroom person counting while reserving cloud LLMs (`Gemini` / `Claude` / `OpenAI`) for semantic pedagogical evaluation and OOP code review yielded fast responses and reliable results.

---

## 3. Key Engineering Takeaways

1. **Never Hold Database Transactions Open Across External AI or Media I/O:** Serverless PostgreSQL enforces `idle_in_transaction_session_timeout`. Decoupling millisecond metadata reads and final writes (`SessionLocal()`) from multi-second FFmpeg, GitHub zipball, and LLM API calls eliminated dropped connections completely.
2. **Preprocess Media Before Hitting AI Endpoints:** Stripping video streams and downsampling lecture audio to `16 kHz` mono speech-band MP3 via FFmpeg reduced payload sizes by over `90%`, prevented `502` gateway timeouts, and cleanly respected provider upload limits.
3. **Geolocation + Visual Headcount Beats Network Subnet Checks:** Mobile 4G/5G CGNAT, campus VLANs, and HTTPS proxies invalidate IP-subnet matching; browser Geolocation + Haversine distance paired with visual YOLOv8 headcount verification proved far more reliable in real lecture halls.
4. **Strict Relational Scoping Prevents AI Prompt Contamination:** Replacing free-text assignment strings with `assignment_id` foreign keys and server-side `due_date` enforcement guaranteed fair, apples-to-apples peer comparisons.

---

## 4. Potential Future Enhancements

- **WebSockets / Server-Sent Events (SSE):** Push real-time attendance, poll, and MP4 transcription progress updates without lightweight polling intervals.
- **Optional Calendar Feeds (`.ics`):** Let students subscribe to lecturer-published assignment `due_date` deadlines directly in their smartphone calendars while keeping the app standalone.
- **Sandboxed Unit-Test Execution:** Pair the static LLM architectural review in `/homework` with an isolated, network-disabled container runner for automated test-case scoring.
- **Longitudinal Cohort Analytics:** Visualize semester-long trends across `LectureSummary` reports and `Assignment` class averages from Lesson `1..N`.

---

*Return to the [Root Project Overview (`README.md`)](../README.md).*
