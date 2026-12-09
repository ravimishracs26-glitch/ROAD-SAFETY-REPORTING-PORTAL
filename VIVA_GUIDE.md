# Viva Preparation Guide — Road Safety Reporting Portal

## Core Outcome Statement
> **Collect non-emergency road hazard reports for moderator review and show public status without identifying reporters.**

---

## Key Viva Questions & Concise Answers

### 1. How do you ensure reporters are never identified publicly?
- **Pseudonymous one-way hashing**: On submission, the browser supplies a random UUID token (`localStorage`) which the backend hashes with SHA-256 + server salt (`generate_anonymous_reporter_id`) into `hazards.reporter_id` (`rep_<24hex>`). No name, email, or phone number is requested.
- **Strict API projection**: `list_hazards(..., include_internal_ids=False)` and `get_hazard(..., include_internal_ids=False)` explicitly select and return only public fields (`id`, `type`, `landmark`, `latitude`, `longitude`, `description`, `status`, `evidence`, `updates`). Both `reporter_id` and `moderator_id` are excluded at the query-mapping layer.
- **PII redaction**: `sanitize_public_text()` strips accidental email addresses and phone numbers typed into hazard descriptions or notes before saving.

### 2. How are the three required tables connected?
- `hazards` stores the core hazard record (`id, reporter_id, type, landmark, latitude, longitude, description, status`).
- `evidence(hazard_id, path)` links uploaded image paths to `hazards(id)` via `FOREIGN KEY ... ON DELETE CASCADE`.
- `updates(hazard_id, moderator_id, status, note, created_at)` maintains an append-only timeline: an initial `SYSTEM` row on submission plus one row per moderator decision, keeping `hazards.status` synchronized with the latest update.

### 3. How are permissions enforced between citizens and moderators?
- Citizens can submit reports (`POST /api/hazards`) and read public status (`GET /api/hazards`, `GET /api/hazards/<id>`) without logging in.
- Moderator endpoints (`/api/moderator/hazards`, `/api/moderator/hazards/<id>/review`, `/api/moderator/hazards/<id>/ai-triage`) require a valid HMAC-SHA256 signed `HttpOnly` cookie (`mod_session`) or Bearer token created by `POST /api/moderator/login`. Unauthenticated requests fail immediately with `401 Unauthorized`.

### 4. How do you prevent invalid data or dangerous file uploads?
- `validate_hazard_payload()` enforces allowed hazard types (`HAZARD_TYPES`), landmark length (3–140 chars), description length (10–1000 chars), latitude `[-90, 90]`, longitude `[-180, 180]`, and explicit `non_emergency_confirmed`.
- `validate_evidence_file()` checks extension allowlist (`.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`), 5 MB size cap, image magic-byte headers (JPEG/PNG/GIF/WEBP), and saves files under randomized UUID filenames. `/uploads/<name>` resolves paths strictly inside `uploads/` to block directory traversal.

### 5. Does the AI-assisted feature use an API or a labelled mock?
- It supports **both** cleanly and transparently in `app/ai_assist.py`:
  - If `GEMINI_API_KEY` is configured, it calls the live Gemini REST API (`gemini-2.5-flash`) and returns `mode: "gemini-api"`.
  - Otherwise (or offline), it falls back to deterministic local rules and returns `mode: "labelled-mock"` with UI badge **AI Assist: Labelled Mock Mode**.
- It helps in two places: (a) suggesting hazard type, cleaning descriptions, and flagging emergency keywords (`crash`, `injured`, `fire`, `live wire`) on **Report Hazard**, and (b) recommending status/notes on **Moderator Review**.

### 6. How was the application verified?
- Six automated end-to-end tests in `tests/test_portal.py` verify pothole + landmark + PNG upload persistence, validation & bad-file rejection, public privacy & PII redaction, moderator `401` enforcement & review workflow, AI assist labelled mock & emergency warnings, and filtering + all 4 HTML routes.
