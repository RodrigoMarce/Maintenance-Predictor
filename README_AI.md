# AI Implementation Notes (Maintenance Predictor)

This document explains **how AI was used to generate the code**, which **prompts / requirements** guided the implementation, **how the AI logic is validated**, and **what had to be fixed or adjusted manually** along the way.

## 1. High-Level Prompt & Requirements

The project started from a natural language specification like this one:

- Build a **full-stack application** that:
  - Ingests industrial sensor logs from a CSV file.
  - Stores them in a database (SQLite).
  - Uses an **LLM** to identify and explain the **top 3 at‑risk machines** based on log patterns.
  - Saves AI results to the database and shows them on a **Trends** page.
- **Backend**: Python with **Flask**.
- **Data ingestion**:
  - Endpoint to upload a CSV with headers:  
    `timestamp, machine_id, temperature, vibration, status`
  - Validate input and store in SQLite.
- **LLM integration**:
  - AI returns a JSON array of objects like:
    ```json
    { "machine_id": "MCH-02", "risk_level": "high", "reason": "...", "affected_sensors": ["temperature", "vibration"] }
    ```
  - Must be **strictly JSON**, no extra text.
- **Validation layer**:
  - Reject malformed JSON or logically inconsistent responses like:
    - `risk_level: "high"` + `"all sensors normal"` or completely safe metrics.
  - Retry once or log errors when validation fails.
- **Frontend**:
  - Dashboard:
    - Raw logs table.
    - "Health Status" card from AI.
  - "Trends" page to show historical AI assessments and their at‑risk machines.

The AI was then asked to:

- Propose a detailed implementation plan (backend, frontend, DB schema, endpoints).
- Implement the plan step-by-step in the repo.
- Fix runtime and UX issues based on my feedback.

## 2. AI Generated Code vs. Manual Edits

### 2.1. AI-Generated Structure & Code

The following pieces were largely scaffolded and implemented by the AI based on the plan:

- **Backend structure**
  - `backend/app.py`: Flask app factory, CORS configuration, blueprint registration, `/health` endpoint.
  - `backend/config.py`: loading DB/LLM config from env variables.
  - `backend/db.py`: SQLAlchemy initialization.
  - `backend/models.py`:
    - `Log`, `RiskAssessment`, `RiskAssessmentItem`, `LlmError` models.
  - `backend/routes_logs.py`: CSV upload and log listing endpoints.
  - `backend/routes_ai.py`: LLM analysis and latest assessment endpoints.
  - `backend/routes_trends.py`: trends listing and detail endpoints.
  - `backend/services_risk_analysis.py`: metrics computation, prompt building, logical validation, persistence.
  - `backend/services_llm.py`: LLM HTTP integration, JSON parsing, retry logic, error logging.

- **Frontend structure**
  - Vite React TypeScript app under `frontend/`.
  - `src/App.tsx`: top-level routing shell (Dashboard + Trends).
  - `src/pages/DashboardPage.tsx`: dashboard screen.
  - `src/pages/TrendsPage.tsx`: trends/history screen.
  - `src/main.tsx`: React + React Router entry.
  - `src/App.css`: dashboard layout and styling (including dark/light mode tweaks).

- **README content**
  - `README.md` and this `README_AI.md` content were drafted by the AI, then written into files.

### 2.2. Manual Fixes & Adjustments

Several issues required adjustment or refinement, discovered when running or visually inspecting the app:

1. **Python import / module execution**
   - Initial relative imports (`from .config import get_config`) failed when running `python backend/app.py`.
   - **Fix**: Run the app as a module from the project root:
     - `python3 -m backend.app`
   - No code changes needed, but the invocation is important.

2. **Virtualenv and dependencies**
   - Initial attempts failed because `python` wasn’t found or dependencies weren’t installed.
   - **Fix**: Explicit `requirements.txt` + instructions to create and activate `.venv` and `pip install -r requirements.txt`.

3. **CORS / “Failed to fetch” from Vite**
   - Browser blocked `POST /api/logs/upload` and AI endpoints.
   - **Fix**: Added `flask_cors.CORS` in `backend/app.py`:
     - Enabled CORS for `/api/*` from the Vite dev origins (`http://127.0.0.1:5173`, `http://localhost:5173`, etc.).

4. **Time-window vs. all-history behavior**
   - Initial risk analysis followed the plan’s “last 24h” time window.
   - Logs in CSV were dated `2026-03-01` while the current date was `2026-03-11`, so the window was empty.
   - I changed this to **“use all historical data, no time window”**.
   - **Fix** in `services_risk_analysis.py`:
     - Removed time-window calculation; now:
       - Fetches all logs ordered by timestamp.
       - Uses earliest/latest timestamps as the `time_window_start` / `end` metadata only.

5. **Switch from local LLM (Ollama) to OpenAI**
   - Plan originally assumed a “self-hosted LLM endpoint”.
   - We initially integrated with **Ollama** (`http://localhost:11434/api/chat`), expecting an OpenAI-style chat API.
   - This caused:
     - Connection issues when Ollama wasn’t running.
     - Very slow responses on local hardware.
   - I decided to use **OpenAI** instead.
   - **Fixes**:
     - `config.py`: now **requires** `OPENAI_API_KEY`.
     - `config.py`: sets `LLM_ENDPOINT_URL` default to `https://api.openai.com/v1/responses`.
     - `services_llm.py`: rewritten to use the **OpenAI Responses API** instead of chat completions or Ollama.

6. **OpenAI Responses API specifics**
   - Several iterations were needed to make the payload compliant:
     - **Content block type**:
       - Error: `Invalid value: 'text'... Supported values are: 'input_text', ...`
       - **Fix**: Use `{"type": "input_text", "text": ...}` for both system and user messages.
     - **Unsupported parameters for `gpt-5-mini`**:
       - Error: `"Unsupported parameter: 'temperature' is not supported with this model."`
       - **Fix**: Removed `temperature` from the Responses payload.
   - Extraction of the model output:
     - Implemented `_extract_responses_text` to:
       - Prefer `output_text` if present.
       - Fall back to iterating over `output[].content[]` and return the first appropriate text block.

7. **React frontend runtime issues**
   - Missing React imports:
     - Initially forgot to import `useState` / `useEffect` in `App.tsx`, causing a white screen.
     - **Fix**: Added `import { useEffect, useState } from 'react'`.
   - TypeScript types for React Router:
     - After adding routing, TypeScript complained that `react-router-dom` types were missing.
     - **Fix**: Installed `react-router-dom` and `@types/react-router-dom`.

8. **Light/dark mode contrast**
   - The initial dark-themed styling looked okay in dark mode, but in **light mode**:
     - The app title and some text had low contrast.
     - Selected rows on the Trends page were hard to read.
   - **Fixes** in `App.css`:
     - Added a `@media (prefers-color-scheme: light)` section that:
       - Sets text to dark colors (`#0f172a` / `#475569`).
       - Switches card/table backgrounds to light surfaces.
       - Adjusts pill and chip colors for readability.
     - For the Trends table:
       - Introduced `.row-selected` class applied only to the currently selected row.
       - In light mode, uses a higher-contrast light blue (`rgba(191, 219, 254, 0.9)`) with dark text.
       - Ensured specificity so only one row is highlighted at a time (`tbody tr.row-selected`).

9. **Single-row selection behavior on Trends**
   - Initially, selection styling could interact poorly with striping (zebra rows).
   - **Fix**:
     - Applied `className="row-selected"` conditionally on the selected row in `TrendsPage.tsx`.
     - Updated CSS to ensure `.row-selected` overrides zebra colors cleanly in both dark and light modes.

10. **Copy & UX clarifications**
    - The Health Status card originally showed:
      - A bare `HIGH`/`MEDIUM`/`LOW` badge.
      - Chips labeled `temperature`, `vibration`, `status` without context.
    - This was confusing: it wasn’t obvious these were **risk drivers** / affected sensors.
    - **Fixes in `DashboardPage.tsx`**:
      - Changed badge label to `Risk: HIGH/MEDIUM/LOW` and added a tooltip.
      - Added helper text:
        - Explains that the badge is the risk level and the chips are **risk drivers** (affected sensors).
      - Prefixed chips section with “Drivers:” for clearer semantics.

11. **Additional logical validation for low risk**
    - Originally the logical checks only covered the case where:
      - Metrics were fully “safe” but the model claimed `risk_level == "high"`, and
      - Contradictory phrases like “all sensors normal” / “no issues” were present for medium/high risk.
    - To catch the opposite mismatch (machines that look risky but are marked as low risk), I added:
      - A `clearly_risky` condition in `services_risk_analysis._logical_validation` that becomes true if:
        - Max temperature is above a safe threshold, **or**
        - Max vibration is above a safe threshold, **or**
        - There are any `WARNING` or `ERROR` logs.
      - If `risk_level == "low"` and `clearly_risky` is true, a new issue is recorded:
        - “Low risk claimed despite elevated temperature/vibration and/or WARNING/ERROR logs.”
    - This is treated like other logical issues:
      - The assessment’s `validation_status` is set to `"logical_contradiction"`.
      - Notes are saved and surfaced in the Dashboard and Trends UI.


## 3. How the AI Logic is Verified

### 3.1. JSON Structure Validation

In `backend/services_llm.py`:

- `_parse_llm_json(raw_text: str)` enforces:
  - The LLM output must be valid JSON, parseable by `json.loads`.
  - The top-level object must be a **list**.
  - Each list element must be a **dict** with required keys:
    - `machine_id`
    - `risk_level`
    - `reason`
    - `affected_sensors`
  - `risk_level` must be one of: `"low"`, `"medium"`, `"high"`.
  - `affected_sensors` must be:
    - A **non-empty list**.
    - Each sensor must be one of: `"temperature"`, `"vibration"`, `"status"`.
- If any of these checks fail:
  - A `LlmValidationError` is raised.
  - The raw response and error details may be recorded in `llm_errors`.

### 3.2. Logical Consistency Checks

In `backend/services_risk_analysis.py`:

- `_compute_metrics(logs)` builds, per `machine_id`:
  - Count of points.
  - Average/max temperature.
  - Average/max vibration.
  - Counts of `WARNING` and `ERROR` statuses.

- `_logical_validation(item, metrics)` enforces:
  - If `risk_level == "high"` and:
    - `max_temperature` < safe threshold (e.g. 80°F),
    - `max_vibration` < safe threshold (e.g. 0.1g),
    - and no `WARNING` or `ERROR` logs:
    - → record an issue: _“High risk claimed but all metrics within safe thresholds.”_
  - If `risk_level` is `"medium"` or `"high"` and the `reason` contains phrases like:
    - `"all sensors normal"`
    - `"no issues"`
    - → record an issue about contradiction between reason and risk level.
  - If `risk_level == "low"` but the machine is **clearly risky** — e.g.:
    - Max temperature or vibration exceeds safe thresholds, **or**
    - There are any `WARNING` or `ERROR` logs:
    - → record an issue: _“Low risk claimed despite elevated temperature/vibration and/or WARNING/ERROR logs.”_

- These issues are accumulated:
  - If any exist and the JSON was otherwise valid:
    - `validation_status` is set to `"logical_contradiction"`.
    - `RiskAssessment.notes` is populated with a human-readable summary.
    - A corresponding `LlmError` row is inserted with `error_type="logical_contradiction"`.

### 3.3. Retry & Error Logging

`call_llm_with_retry(prompt)`:

- Calls `_call_llm(prompt)` once.
  - If parsing/validation succeeds:
    - Returns `"valid"` status.
  - If validation fails:
    - Strengthens the prompt with explicit JSON schema instructions.
    - Calls `_call_llm` a **second time**.
- If the second attempt still fails:
  - Inserts a `LlmError` row with:
    - `error_type="malformed_json"`.
    - `raw_response` and accumulated error details.
  - Returns a validation status of `"malformed_json"`.

The frontend surfaces this via:

- **Dashboard Health Status card**: shows `validation_status` and `notes` (if any).
- **Trends page**: each assessment row shows the saved `validation_status`; details pane shows notes and all machine-level items.


## 4. Summary

- The **overall structure** (backend, frontend, schema, endpoints) and the majority of code were generated by AI based on a high-level design prompt and a derived implementation plan.
- The AI logic is **defensively wrapped** in:
  - JSON shape validation,
  - Logical consistency checks against real sensor metrics,
  - A retry mechanism with stricter prompts,
  - Persistent logging of malformed or contradictory responses.
- Manual intervention was required primarily for:
  - Runtime integration nuances (Ollama vs OpenAI, Responses API details).
  - Environment wiring (`OPENAI_API_KEY`, venv, requirements).
  - UI polish (light/dark contrast, selection behavior, explanatory copy).
