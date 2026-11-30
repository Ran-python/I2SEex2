# Client Stories & Structured Use Cases — ClassPulse (`I2SEex2`)

This document captures the user stories (with testable acceptance criteria) and formal Use Case specifications implemented in **ClassPulse (`I2SEex2`)** *(Checklist Item #6)* and deployed live at [https://i2seex2.netlify.app](https://i2seex2.netlify.app).

---

## Part 1 — Client / User Stories

### Epic 1: Course Roster & Geolocated Anti-Proxy Attendance (Ex2 Main Feature #1)

- **US-01 (Privacy-Safe Roster Import):** *As a Lecturer, I want to import my course roster from an Excel (`.xlsx`) or `.csv` spreadsheet in Hebrew or English (without requiring student `ת"ז` ID numbers per Q&A #6) so that all enrolled students appear immediately without manual data entry.*
  - **Acceptance Criteria:** Uploading a valid `.csv`/`.xlsx` auto-detects student name (and optional email) columns, deduplicates existing students, displays created/updated counts, and exports back to online/offline `.csv` and `.xlsx` spreadsheets.
- **US-02 (Interactive Map Classroom Pin & QR Session):** *As a Lecturer, I want to pinpoint my classroom on an interactive map, set an allowed meter radius, and project a 15-minute QR code so that only students physically inside the lecture hall can check in.*
  - **Acceptance Criteria:** Searching an address or dragging the Leaflet pin updates `(latitude, longitude)` and draws a visual radius circle; clicking *Open Lesson* starts a `15:00` countdown and displays a scannable QR code.
- **US-03 (Mobile Student GPS Check-In & Device Lock):** *As a Student, I want to scan the projected QR code on my smartphone and check in with one tap so that my attendance is recorded quickly without passing paper sheets.*
  - **Acceptance Criteria:** Within the allowed GPS radius and active 15-minute timer, check-in marks the student `נוכח` (`Present`) and locks the device for `15 minutes` so the phone cannot be used to sign in a absent classmate.
- **US-04 (YOLOv8 Classroom Photo Headcount):** *As a Lecturer, I want to upload a quick photo of the lecture hall and have YOLOv8 automatically count the people in the room with visual bounding boxes so that I can immediately spot if more students checked in digitally than are physically present.*
  - **Acceptance Criteria:** Local YOLOv8 (`yolov8n.pt`) processes the image without requiring an external API key, displays an annotated image with `#1..#N` boxes, and triggers a warning badge if `stats.present > photo_headcount`.

### Epic 2: Lecturer-Created Assignments, Deadlines & Scoped AI Grading

- **US-05 (Create Assignment with Deadline):** *As a Lecturer, I want to publish structured homework assignments with instructions and a strict due date so that students submit to standardized assignments on time.*
  - **Acceptance Criteria:** Lecturer creates an assignment with `title`, `description`, and `due_date`; student/unauthorized calls to `POST /api/homework/assignments` are rejected with `403 Forbidden`.
- **US-06 (On-Time Homework Submission & Scoped Peer Feedback):** *As a Student, I want to select an open assignment, see its due-date countdown, and upload my code or GitHub link before the deadline so that I receive an instant AI design review and learn how my architecture compares to classmates in that exact assignment.*
  - **Acceptance Criteria:** No free-text assignment field exists; open assignments accept `.py`/`.java`/`.zip`/`.pdf`/GitHub/code submissions; AI feedback compares strictly against peers with the same `assignment_id`; once `due_date` passes, upload controls disable and backend submissions return `400 ("Submission deadline has passed.")`.
- **US-07 (Cross-Student Comparison Matrix):** *As a Lecturer, I want to generate a Cross-Student Comparison Matrix for a specific assignment so that I can review architectural patterns, common class mistakes, and potential code similarity across submissions.*
  - **Acceptance Criteria:** Enabled when $\ge 2$ submissions exist for the selected `assignment_id`; produces a Markdown matrix comparing only submissions belonging to that `assignment_id`.

### Epic 3: Live Polls, Comments & Pedagogical Lecture Evaluation

- **US-08 (On-the-Spot Live Poll):** *As a Lecturer, I want to launch a multiple-choice poll with an instant QR code during class so that I can gauge student comprehension in real time.*
  - **Acceptance Criteria:** Students can vote once per poll (`409` on repeat attempts); percentage bars update live.
- **US-09 (Public, Anonymous & Lecturer-Private Q&A):** *As a Student, I want to post anonymous or lecturer-private questions linked to today's lesson and still see the lecturer's reply so that I can ask for clarification without embarrassment.*
  - **Acceptance Criteria:** Anonymous authors see their own posts labeled `"Anonymous Student (You)"` along with lecturer replies, while other students never see private comments or anonymous authors' identities.
- **US-10 (Zoom / Meet / Google Classroom Video Pedagogical Summary):** *As a Lecturer, I want to upload a recorded `.mp4` class video (from Zoom, Google Meet, or Google Classroom) or paste a YouTube link to generate a 5-part pedagogical evaluation—far richer than Zoom's basic auto-summary—and export it as Word (`.docx`) or PDF (`.pdf`) so that I can continuously improve my teaching.*
  - **Acceptance Criteria:** `.mp4` files undergo FFmpeg `16 kHz` mono extraction and chunked transcription via non-blocking background job polling, producing a structured report in English or Hebrew RTL.
- **US-11 (BYOK AI Drawer & Theme Personalization):** *As a User, I want to switch seamlessly between Light, Dark, and System themes and manage my personal Gemini/Claude/OpenAI API key in a clean top-right drawer so that the workspace stays uncluttered and comfortable.*
  - **Acceptance Criteria:** Theme switches persist without FOUC; top-right key button shows a green/amber status dot and opens the slide-over drawer with Show/Hide and Clear Key controls.

---

## Part 2 — Structured Use Case Specifications

### UC-01: Geolocated QR Attendance Check-In

| Field | Specification |
| :--- | :--- |
| **Actors** | Primary: **Student**; Secondary: **Lecturer** |
| **Preconditions** | Lecturer has unlocked Lecturer Mode (`PIN 3358`), selected classroom coordinates & radius on `LocationPickerMap`, and opened an active `Lesson` session (`status="open"`, `now < expires_at`). |
| **Trigger** | Student scans the projected classroom QR code opening `/attendance/checkin?token=<qr_token>`. |
| **Main Success Flow** | 1. Student's smartphone browser loads `GET /api/attendance/status?token=<qr_token>` and confirms the session is active and the device is unlocked.<br>2. Student confirms/enters their Full Name (no `ת"ז` required per Q&A #6) and taps **Check In**.<br>3. Browser requests high-accuracy GPS coordinates via `navigator.geolocation.getCurrentPosition` and sends `POST /api/attendance/checkin` with `token`, name, `(latitude, longitude)`, and device fingerprint.<br>4. Backend validates token & expiration, verifies no active `DeviceLock` exists, and computes Haversine distance $d \le \text{radius\_meters}$.<br>5. Backend matches student in roster, inserts `AttendanceRecord` (`status="present"`), sets `student.is_present = True`, creates a `15-minute` `DeviceLock` + `HttpOnly` cookie, and returns `200 OK`. |
| **Alternative & Error Flows** | - **E1 — Session Closed or Expired (`410 Gone`):** Timer reached `00:00` or lecturer closed session -> UI displays *"Session Closed"* state.<br>- **E2 — Outside Classroom Radius (`403 Forbidden`):** Calculated Haversine distance exceeds `radius_meters` -> Backend returns exact distance vs. allowed radius; check-in is rejected.<br>- **E3 — Device Already Locked (`429 Too Many Requests`):** Cookie or SHA-256 device fingerprint matches an active `DeviceLock` -> UI displays remaining cooldown timer (`Retry-After`).<br>- **A1 — Unlisted Student (`200 OK` with Alert):** Student is not in imported roster -> Added with `status="unlisted"` and an `AttendanceAlert` banner notifies the Lecturer to **Approve** or **Remove**. |
| **Postconditions** | Student's attendance and distance are persisted in `attendance_records`; Lecturer Dashboard live counter increments. |

---

### UC-02: Homework Creation, Deadline-Enforced Submission & Scoped AI Peer Comparison

| Field | Specification |
| :--- | :--- |
| **Actors** | Primary: **Lecturer** (Assignment creation & matrix audit), **Student** (Homework submission) |
| **Preconditions** | Course exists; user has configured a valid `Gemini`, `Claude`, or `OpenAI` API key in the AI Settings slide-over drawer (or server `.env`). |
| **Trigger** | Lecturer publishes an assignment with a deadline, and Student submits code to that assignment. |
| **Main Success Flow** | 1. Lecturer clicks **+ Create New Assignment**, enters `title`, `description` (rubric), and `due_date`, and submits `POST /api/homework/assignments`.<br>2. Backend verifies Lecturer authorization (`PIN` + role) and stores the `Assignment` with timezone-aware UTC `due_date`.<br>3. Student opens `/homework`, views published assignment cards with live countdowns, and selects an **Open** assignment.<br>4. Student uploads a code/`.zip`/`.pdf` file (or enters a GitHub repo URL / pastes code) and submits `POST /api/homework/submit` with `assignment_id`.<br>5. Backend verifies `now_utc() <= assignment.due_date`, extracts source text, and queries `HomeworkSubmission` rows **strictly where `assignment_id == assignment.id`** (excluding the student's own prior work).<br>6. Backend sends the assignment rubric, student code, and anonymized same-assignment peer excerpts to `generate_text()`, parses the structured JSON evaluation, upserts `HomeworkSubmission`, and returns the student's review and peer comparison. |
| **Alternative & Error Flows** | - **E1 — Unauthorized Assignment Creation (`403 Forbidden`):** A student or unauthenticated client calls `POST /api/homework/assignments` -> Backend rejects immediately with `403`.<br>- **E2 — Past Deadline Submission (`400 Bad Request`):** `now_utc() > assignment.due_date` -> Backend blocks submission with `"Submission deadline has passed."`; Student UI disables file/code/submit inputs.<br>- **A1 — First Submission in Assignment (`0` Peers):** No peer rows exist yet for `assignment_id` -> Prompt explicitly notes first submission in assignment; AI evaluates against the rubric with `peers_compared = 0`.<br>- **A2 — Pre-Deadline Resubmission:** Student submits an improved version before `due_date` -> Existing `HomeworkSubmission` row for `(assignment_id, student)` is updated in place without self-comparison. |
| **Postconditions** | Submission, estimated score, student review, and lecturer audit are persisted under `assignment_id`; Student card badge updates to **✓ Submitted**. |

---

### UC-03: MP4 Lecture Video Preprocessing & Pedagogical Evaluation

| Field | Specification |
| :--- | :--- |
| **Actors** | Primary: **Lecturer** |
| **Preconditions** | Lecturer Mode is unlocked (`PIN 3358`); AI key configured; FFmpeg installed for `.mp4` media uploads. |
| **Trigger** | Lecturer uploads a lecture `.mp4` recording (or enters a YouTube URL) on `/summary` and clicks **Generate Pedagogical Evaluation Report**. |
| **Main Success Flow** | 1. Frontend uploads form data to `POST /api/summaries/generate` (`async_job=true` for video files) and receives `202 Accepted` with `job_id`.<br>2. Background worker validates media via `ffprobe`, extracts `16 kHz` mono speech-band MP3 via `ffmpeg`, splits into silence-aligned chunks if $> 20\text{ MB}$, transcribes chunks, deduplicates `1.5s` overlap boundaries, and sends the timestamped transcript to the LLM.<br>3. Frontend polls `GET /api/summaries/jobs/{job_id}` displaying live stage updates until `status == "completed"`.<br>4. Backend saves `LectureSummary` in a short-lived DB session; Lecturer views the 5-section evaluation and exports `.md`, `.docx`, or `.pdf`. |
| **Alternative & Error Flows** | - **E1 — Student Role Access Attempt (`403 Forbidden`):** UI hides tab and displays lock gate; backend router rejects non-lecturer requests with `403`.<br>- **E2 — Corrupted / Audio-Less Video (`400 Bad Request`):** `ffprobe` detects missing audio stream and returns actionable error message. |
| **Postconditions** | Structured 5-part pedagogical evaluation is persisted in `lecture_summaries` and available for instant download. |
