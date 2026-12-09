# Road Safety Reporting Portal (RSRP)

A full-stack web application implementing the **Road Safety Reporting Protocol**: collecting non-emergency road hazard reports for authenticated moderator review while displaying public status updates **without identifying reporters**.

Built with zero external package dependencies on Python 3.15 (`http.server`, `sqlite3`, `urllib.request`) and vanilla HTML/CSS/JS, making it portable across local machines, cloud containers, and academic evaluation environments.

---

## Pages Implemented

1. **Report Hazard** (`/`, `/report`) — Citizen submission form with hazard type, nearby landmark, latitude/longitude (with device GPS or sample preset), description, optional image evidence upload, non-emergency confirmation checkbox, and the **AI-Assisted Draft Helper**.
2. **Hazard List** (`/hazards`) — Public anonymized status board with summary counts, type/status/keyword filtering, evidence thumbnails, and latest update timestamps.
3. **Hazard Details** (`/hazards/<id>`) — Public single-hazard view showing location coordinates (+ OpenStreetMap link), full description, uploaded evidence gallery, and chronological public status timeline.
4. **Moderator Review** (`/moderator`) — Authenticated console for municipal moderators (`mod_alex`, `mod_priya`) to inspect queued reports, run AI Triage, and publish verified status transitions and notes.

---

## Database Storage (`portal.db`)

Initialized via `app/db.py` (`init_db()`), using SQLite with `PRAGMA foreign_keys = ON`:

1. **`hazards(id, reporter_id, type, landmark, latitude, longitude, description, status)`**
   - `id`: Auto-increment primary key.
   - `reporter_id`: Opaque SHA-256 hash (`rep_<24hex>`) derived from a random browser token and server salt (`PORTAL_HASH_SALT`). Never returned on public endpoints.
   - `type`: Validated against `HAZARD_TYPES` (e.g., `Pothole`, `Broken Streetlight`, `Waterlogging`, `Damaged Traffic Sign`, `Fallen Tree / Branch`, `Open Manhole / Drain`, `Debris / Oil Spill`, `Faded Crosswalk`).
   - `landmark`: 3–140 character nearby landmark description.
   - `latitude`, `longitude`: Validated decimal coordinates (`[-90, 90]`, `[-180, 180]`).
   - `description`: 10–1000 characters, scrubbed of accidental emails/phone numbers.
   - `status`: One of `Submitted`, `Under Review`, `Verified`, `In Progress`, `Resolved`, `Rejected`.

2. **`evidence(hazard_id, path)`**
   - Foreign key to `hazards(id)` with `ON DELETE CASCADE`.
   - Stores safe relative URLs (`/uploads/<uuid>.<ext>`). Uploads are checked for allowed extensions (`.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`), 5 MB size limit, and valid image magic bytes (`validate_evidence_file`).

3. **`updates(hazard_id, moderator_id, status, note, created_at)`**
   - Foreign key to `hazards(id)` with `ON DELETE CASCADE`.
   - Append-only audit trail recording initial citizen submission (`moderator_id = 'SYSTEM'`) and every subsequent moderator status decision with UTC ISO-8601 `created_at`.

---

## Permissions & Privacy Model

| Surface / Endpoint | Authentication | `reporter_id` Exposed? | `moderator_id` Exposed? | Purpose |
| --- | --- | --- | --- | --- |
| `POST /api/hazards` | Public (anonymous token) | No (hashed server-side) | No | Submit non-emergency hazard + evidence |
| `GET /api/hazards` | Public | **Never** | **Never** | Public Hazard List |
| `GET /api/hazards/<id>` | Public | **Never** | **Never** | Public Hazard Details & timeline |
| `POST /api/ai/assist` | Public | N/A | N/A | Draft classification, PII scrub, emergency check |
| `POST /api/moderator/login` | Credentials | N/A | Sets `HttpOnly` cookie | Moderator sign-in |
| `GET /api/moderator/hazards` | Moderator cookie / Bearer | Prefix hash only (`reporter_ref`) | Yes (audit history) | Moderator Review queue |
| `POST /api/moderator/hazards/<id>/review` | Moderator cookie / Bearer | No | Recorded in `updates` | Publish status + public note |
| `POST /api/moderator/hazards/<id>/ai-triage` | Moderator cookie / Bearer | N/A | N/A | Suggest review status + public note |

**Moderator Accounts** (configured via the `MODERATOR_USERS` JSON env var, e.g. in `.env`):
- `MODERATOR_USERS='{"mod_alex":"<your-password>","mod_priya":"<your-password>"}'`

---

## AI-Assisted Feature (API vs. Labelled Mock)

Implemented in `app/ai_assist.py`:
- **Live Gemini API mode (`mode: "gemini-api"`)**: Automatically active when the `GEMINI_API_KEY` environment variable is set; sends structured JSON prompts to the Gemini REST API (`gemini-2.5-flash` by default, configurable via `GEMINI_MODEL`).
- **Labelled Mock mode (`mode: "labelled-mock"`)**: Used when `GEMINI_API_KEY` is not configured or unreachable. Uses deterministic keyword classification, non-emergency severity heuristics, emergency keyword guardrails (`crash`, `injury`, `fire`, `live wire`), and regex PII redaction.
- Both the UI badge (`AI Assist: Labelled Mock Mode` / `AI Assist: Gemini API Live`) and API JSON payloads (`mode`, `mode_label`) transparently state which mode produced the output.

---

## Setup, Seed & Run Instructions

### 1. Seed the Database
```powershell
python seed.py --reset
```
This creates `portal.db`, generates sample PNG evidence images in `uploads/`, and inserts 5 sample hazards across all workflow statuses (including a Pothole near Metro Pillar 42).

### 2. Start the Server
```powershell
python -m app.server
```
Open `http://127.0.0.1:8000/report` in your browser.

Optional environment variables:
- `PORTAL_HOST` (default `127.0.0.1`, set `0.0.0.0` for cloud containers)
- `PORT` or `PORTAL_PORT` (default `8000`)
- `GEMINI_API_KEY` (optional; enables live Gemini API instead of labelled mock)
- `PORTAL_SESSION_SECRET` (set a strong secret in production)
- `PORTAL_HASH_SALT` (set a strong salt in production)
- `MODERATOR_USERS` (JSON object mapping moderator IDs to passwords; required for moderator sign-in)

### 3. Deploy to Render (or Other Cloud Platforms)
Because the app uses only Python 3 standard library + SQLite (`requirements.txt` has zero external dependencies and `.python-version` targets `3.14`):
- **Render (`render.yaml` included):**
  - **Build Command:** `pip install -r requirements.txt`
  - **Start Command:** `python -m app.server` (automatically binds `0.0.0.0:$PORT` on Render)
  - **Health Check Path:** `/health`
  - **Persistent Disk:** Mount a disk at `/var/data` (or set `PORTAL_DB_PATH=/var/data/portal.db` and `PORTAL_UPLOAD_DIR=/var/data/uploads`).
  - **Required Production Env Vars:** `MODERATOR_USERS`, `PORTAL_SESSION_SECRET`, `PORTAL_HASH_SALT` (plus optional `GEMINI_API_KEY`).
- **Quick Live Demo Tunnel:** Run `python -m app.server` locally and expose port `8000` via Cloudflare Quick Tunnel (`cloudflared tunnel --url http://127.0.0.1:8000`).

---

## Six Completed Test Results

Run the automated test suite (`tests/test_portal.py`):
```powershell
python -m unittest discover -s tests -v
```

| # | Test Case | What It Verifies | Result |
| --- | --- | --- | --- |
| 1 | `test_01_submit_pothole_with_landmark_and_evidence` | Submitting a pothole with landmark and PNG evidence persists rows in `hazards`, `evidence`, and `updates` | **PASS** |
| 2 | `test_02_validation_rejects_invalid_payloads_and_bad_files` | Rejects short landmarks, out-of-range lat/lon, missing non-emergency checkbox, and spoofed image bytes | **PASS** |
| 3 | `test_03_public_privacy_hides_reporter_and_moderator_ids` | Public list & detail JSON strictly omit `reporter_id`/`moderator_id` and redact phone/email PII | **PASS** |
| 4 | `test_04_moderator_permissions_and_review_workflow` | Unauthenticated moderator requests return `401`; signed-in moderator updates status & audit log | **PASS** |
| 5 | `test_05_ai_assist_labelled_mock_and_emergency_guardrail` | AI assist returns `labelled-mock` badge, classifies potholes, and warns on emergency keywords | **PASS** |
| 6 | `test_06_status_lifecycle_filtering_and_pages` | Public `?type=...&status=...` filtering, moderator AI triage, and HTTP `200` on all 4 pages | **PASS** |

---

## Short Demo Walkthrough: Submit a Pothole with a Landmark

1. Open **Report Hazard** (`/report`).
2. In **AI-Assisted Draft Helper**, type `deep pothole near Metro Pillar 42 causing bikes to swerve`, enter Landmark `Opposite Metro Pillar 42, Oakwood Avenue`, and click **Suggest Type & Clean Description**.
3. Verify `Pothole` is selected, enter coordinates (`12.971598`, `77.594566`), optionally attach a photo, check the **non-emergency** confirmation box, and click **Submit Hazard Report**.
4. Open the generated **Hazard Details** link (`/hazards/<id>`) or **Hazard List** (`/hazards`) to verify public visibility without any reporter identifier.
5. Open **Moderator Review** (`/moderator`), sign in using a moderator account configured in `MODERATOR_USERS`, click **Run AI Triage Assistant**, and click **Save Review & Publish Status** to update the public timeline.

Screenshots are stored in `screenshots/`:
- `screenshots/01_report_hazard.png`
- `screenshots/02_report_submitted_demo.png`
- `screenshots/03_hazard_list.png`
- `screenshots/04_hazard_details.png`
- `screenshots/05_moderator_review.png`
