# Assignment Conclusion & Results Summary — ClassPulse

**Project:** ClassPulse — Smart Classroom & Pedagogical AI Platform (`I2SE Ex2`)  

---

## 1. Final Project Outcomes

**ClassPulse** successfully delivers a cohesive, production-grade smart classroom web application that resolves the core operational and pedagogical pain points of university courses within a single, intuitive platform:

1. **Trustworthy, Frictionless Classroom Attendance:** Replaced spoof-prone static attendance links and brittle Wi-Fi subnet checks with **Haversine GPS radius verification**, an interactive **Leaflet** classroom map picker, **15-minute expiring QR sessions**, **dual-layer anti-proxy device locking** (`HttpOnly` cookie + SHA-256 fingerprint), and **local YOLOv8 computer-vision headcount verification** with visual bounding-box evidence.
2. **Structured Assignments with Strict Deadlines & Scoped AI Peer Comparison:** Refactored the homework workflow around lecturer-published `Assignment` entities with timezone-aware deadlines (`due_date`). Students submit strictly to open assignments before the deadline and receive instant rubric-aware LLM code reviews alongside **anonymized peer comparisons isolated strictly to the same `assignment_id`**, while lecturers gain full technical audits and a **Cross-Student Comparison Matrix**.
3. **High-Engagement Live Classroom Tools:** Integrated instant QR-projected multiple-choice **Polls** with duplicate-vote protection and **Live/Offline Comments** supporting public, lecturer-private, and anonymous participation while preserving reply visibility for anonymous authors.
4. **Automated Pedagogical Lecture Coaching:** Built a resilient lecture summarization pipeline handling YouTube links, transcripts, and full-length `.mp4` recordings via **FFmpeg `16 kHz` mono speech preprocessing** and **silence-aware chunking**, generating bilingual (Hebrew RTL / English) 5-section pedagogical reports exportable to `.md`, `.docx`, and `.pdf`.
5. **Modern Apple-Inspired UX & Zero-Lock-In BYOK:** Unified all modules under a glassmorphic sticky navigation bar, a zero-FOUC `Light` / `Dark` / `System` theme engine, and a clean slide-over **BYOK AI Settings drawer** supporting `Google Gemini`, `Anthropic Claude`, and `OpenAI GPT`.

---

## 2. What Worked Exceptionally Well

- **KISS Modular Architecture:** Isolating each classroom domain (`roster`, `attendance`, `homework`, `polls`, `comments`, `summary`) into its own self-contained FastAPI router/model package and matching `frontend/src/features/*` slice allowed rapid feature upgrades—such as pivoting attendance to GPS + YOLOv8 and refactoring homework to `assignment_id`—without breaking sibling modules.
- **Real-Time Classroom Demo Readiness:** Pairing **Neon Serverless PostgreSQL** (for multi-device cloud/mobile QR scanning) with automatic fallback to **local SQLite (`WAL`)** and a **Student Demo Quick-Login Bar** made live classroom demonstrations effortless from both a single laptop and dozens of student smartphones.
- **Right-Tool-for-the-Job AI Engineering:** Using local **YOLOv8** (`yolov8n.pt`) for deterministic, zero-cost, privacy-preserving person counting while reserving cloud LLMs (`Gemini` / `Claude` / `OpenAI`) for high-value semantic tasks (pedagogical evaluation and architectural code review) yielded faster responses, lower costs, and higher reliability.

---

## 3. Key Engineering Takeaways

1. **Never Hold Database Transactions Open Across External AI or Media I/O:** Serverless PostgreSQL providers enforce strict `idle_in_transaction_session_timeout` limits. Decoupling millisecond metadata reads and final result writes (`SessionLocal()`) from multi-second FFmpeg, GitHub zipball, and LLM API calls eliminated connection timeouts completely.
2. **Preprocess Media Before Hitting AI Endpoints:** Stripping video streams and downsampling lecture audio to `16 kHz` mono speech-band MP3 via FFmpeg reduced payload sizes by over `90%`, turned `502` gateway timeouts into smooth background jobs, and cleanly respected provider upload limits.
3. **Network Topology Cannot Verify Physical Presence:** Mobile cellular CGNAT, campus VLANs, and HTTPS tunnels invalidate IP-subnet checks; browser Geolocation + Haversine distance paired with visual YOLOv8 headcount verification proved far more accurate in real classrooms.
4. **Strict Data Scoping Is Essential for Multi-Tenant AI Prompts:** Replacing free-text assignment strings with relational `assignment_id` foreign keys and server-side `due_date` validation prevented cross-assignment prompt contamination and enforced academic fairness.

---

## 4. Potential Future Enhancements

- **WebSockets / Server-Sent Events (SSE):** Replace lightweight HTTP polling on the Lecturer Dashboard, Polls, and MP4 job progress indicators with push-based WebSocket channels for sub-100ms live updates.
- **LMS Gradebook & Calendar Sync:** Add optional LTI 1.3 / Moodle export connectors and `.ics` calendar feeds for published assignment deadlines.
- **Optional Automated Unit-Test Harness Execution:** Pair the static LLM architectural review in `/homework` with an isolated, network-disabled Docker sandbox to run lecturer-supplied unit test suites alongside qualitative design feedback.
- **Longitudinal Pedagogical Analytics:** Visualize semester-long trends across `LectureSummary` evaluations and `Assignment` class averages to help lecturers track cohort progress over Lesson `1..N`.
