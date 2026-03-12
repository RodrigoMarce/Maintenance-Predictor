# Maintenance Predictor

A small full-stack application that ingests industrial sensor logs (CSV), stores them in SQLite, calls an LLM to identify the **top 3 at‑risk machines**, validates the AI output, and surfaces both **current health** and **historical trends** in a React dashboard.

---

## 1. Architecture Overview

- **Backend**: Python + Flask  
  Endpoints for:
  - CSV ingestion into SQLite
  - Running LLM-based risk assessments
  - Fetching historical assessments (“Trends”)
  - Validation layer for strict JSON shape + logical consistency
- **Database**: SQLite (via SQLAlchemy)
- **LLM Integration**: OpenAI **Responses API** (e.g. `gpt-5-mini`)
- **Frontend**: React + TypeScript + Vite  
  - Dashboard with:
    - CSV upload
    - Raw logs table
    - Health Status card (top 3 at-risk machines)
  - Trends page with:
    - List of saved assessments
    - Detail view for each assessment and its at-risk machines

---

## 2. Prerequisites

- **Python**: 3.10+ (recommended)
- **Node.js**: 18+ and npm
- **OpenAI API key**: required for the LLM calls

You should be able to run:

```bash
python3 --version
node --version
npm --version
```

---

## 3. Environment Variables

Set these before starting the backend.

**Required:**

- **`OPENAI_API_KEY`**  
  Your OpenAI API key, used to call the Responses API.

**Optional (sensible defaults exist):**

- **`LLM_MODEL`** (default: `gpt-5-mini`)  
  The OpenAI model to use with the Responses API.

- **`LLM_ENDPOINT_URL`** (default: `https://api.openai.com/v1/responses`)  
  Override only if you want to point to a compatible endpoint.

- **`DB_PATH`** (default: `maintenance.db`)  
  SQLite file path. By default it will create/use `maintenance.db` in the project root.

- **`DATABASE_URL`** (default from `DB_PATH`: `sqlite:///maintenance.db`)  
  You can override this to point to another DB if desired.

### Example (Unix/macOS)

From the project root:

```bash
export OPENAI_API_KEY="sk-xxx"
export LLM_MODEL="gpt-5-mini"   # optional
# export DB_PATH="maintenance.db"  # optional
```

You can also prefix a single command:

```bash
OPENAI_API_KEY="sk-xxx" LLM_MODEL="gpt-5-mini" python3 -m backend.app
```

---

## 4. Setup & Installation

Assuming the repo is at:

```bash
/path/to/Maintenance-Predictor
```

### 4.1. Backend (Flask + SQLite)

From the project root:

```bash
cd Maintenance-Predictor

# (optional but recommended) create & activate a virtualenv
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt
```

This installs:

- `flask`
- `flask_sqlalchemy`
- `flask_cors`
- `requests`

### 4.2. Frontend (React + Vite)

From the project root:

```bash
cd frontend
npm install
```

This installs the React + Vite app and its dependencies (including `react-router-dom`).

---

## 5. Running the Application

### 5.1. Start the Backend

From the project root:

```bash
cd Maintenance-Predictor
source .venv/bin/activate      # if using a venv
export OPENAI_API_KEY="sk-xxx" # required
# optional overrides:
# export LLM_MODEL="gpt-5-mini"
python3 -m backend.app
```

The backend will start on:

- `http://127.0.0.1:8000`
- health check: `GET /health`

### 5.2. Start the Frontend

In a separate terminal:

```bash
cd Maintenance-Predictor/frontend
npm run dev
```

Vite will show a dev URL, typically:

- `http://127.0.0.1:5173`

Open this URL in your browser.

---

## 6. Usage Flow

### 6.1. Upload Logs

- Go to the **Dashboard** (default route).
- Use the “Upload Logs CSV” card to upload `manufacturing_floor_logs_1000.csv` or another CSV.
- Required headers:  
  `timestamp,machine_id,temperature,vibration,status`
- The “Raw Logs (all)” table will show all ingested rows.

### 6.2. Run AI Assessment (Health Status)

- In the **Health Status** card, click **“Run AI Assessment”**.
- Backend:
  - Reads all logs from SQLite
  - Summarizes per-machine metrics
  - Calls OpenAI Responses API with your `OPENAI_API_KEY`
  - Validates:
    - JSON shape (`machine_id`, `risk_level`, `reason`, `affected_sensors`)
    - `risk_level ∈ {low, medium, high}`
    - Logical consistency (e.g. no “high” risk with all metrics nominal)
  - Saves:
    - A `risk_assessments` row (overall assessment)
    - `risk_assessment_items` rows (per at-risk machine)
- Frontend Health Status card:
  - Shows **last updated** time
  - Shows **validation status** (`valid`, `malformed_json`, `logical_contradiction`, …)
  - Shows **top 3 at-risk machines**:
    - “Risk: HIGH/MEDIUM/LOW” badge
    - Reason text
    - “Drivers:” chips for `temperature`, `vibration`, `status` (risk drivers)

### 6.3. View Saved History (Trends)

- Click the **Trends** tab in the top navigation.
- Left side:
  - Table of saved assessments from `GET /api/trends`
  - Click a row to select it (row highlights and details update)
- Right side:
  - Detail for the selected assessment from `GET /api/trends/<id>`
  - Shows created time, data range, notes, and all at-risk machine items as saved in DB.

---

## 7. API Overview

Base URL (default): `http://127.0.0.1:8000`

### 7.1. Logs

- **`POST /api/logs/upload`**
  - `multipart/form-data` with field `file` (CSV).
  - Validates headers and data types, inserts into `logs` table.
  - Response example:

    ```json
    {
      "inserted": 980,
      "skipped": 20,
      "errors": 0
    }
    ```

- **`GET /api/logs`**
  - Query params:
    - `page` (default `1`)
    - `page_size` (default `50`, capped)
    - `machine_id` (optional)
    - `status` (optional, e.g. `WARNING`)
  - Returns paginated logs.

### 7.2. AI / Risk Assessment

- **`POST /api/ai/analyze`**
  - Body: currently unused (`{}` is fine) – assessment always runs over **all historical logs**.
  - On success:
    - Creates and returns a `risk_assessments` row with its `risk_assessment_items`.
  - On malformed or logically inconsistent LLM output:
    - Retries once with a stricter prompt.
    - If still invalid, records an `llm_errors` row and returns an error with context.

- **`GET /api/ai/latest`**
  - Returns the latest non-pending saved assessment and its items.
  - `404` if none exist.

### 7.3. Trends

- **`GET /api/trends`**
  - Returns a paginated list of saved assessments:
    - `id`, `created_at`, `time_window_start`, `time_window_end`,
      `validation_status`, `notes`.

- **`GET /api/trends/<id>`**
  - Returns full detail for one assessment, including:
    - Top-level metadata
    - All saved machine-level risk items

---

## 8. Validation & Error Handling

- **Schema validation**:
  - Response **must** be a JSON list of objects:

    ```json
    {
      "machine_id": "MCH-02",
      "risk_level": "high",
      "reason": "...",
      "affected_sensors": ["temperature", "vibration"]
    }
    ```

- **Logical checks**:
  - If `risk_level` is `high` but:
    - Max temperature and vibration are within “safe” thresholds, and
    - No `WARNING`/`ERROR` statuses,
    - then the result is flagged as `logical_contradiction`.
  - Phrases like “all sensors normal” or “no issues” in the `reason` with `medium`/`high` risk are also flagged.

- **Retries & logging**:
  - On malformed JSON: a second attempt with a stricter JSON-only prompt.
  - Persistent failures:
    - Recorded in `llm_errors` with type, raw response, and details.
    - Reflected in `risk_assessments.validation_status` and `notes`.

---

## 9. Development Notes

- **CORS** is enabled in `backend/app.py` for the Vite dev origins (`http://localhost:5173`, `http://127.0.0.1:5173`, etc.).
- The app is currently designed as a **development server** (Flask `debug=True`). For production, you should:
  - Run under a WSGI server (e.g. gunicorn, uWSGI).
  - Put a reverse proxy (e.g. nginx) in front if needed.
- Logs and assessments are kept in a single SQLite file (`maintenance.db` by default) for simplicity.

---

## 10. Quick Start Summary

1. Clone repo and `cd` into it.
2. Create and activate a Python venv, then:

   ```bash
   pip install -r requirements.txt
   ```

3. Install frontend deps:

   ```bash
   cd frontend
   npm install
   ```

4. Set `OPENAI_API_KEY` (and optionally `LLM_MODEL`), then from the project root:

   ```bash
   OPENAI_API_KEY="sk-xxx" python3 -m backend.app
   ```

5. In another terminal:

   ```bash
   cd frontend
   npm run dev
   ```

6. Open the Vite URL in your browser, upload the sample CSV, run AI Assessment, then inspect the **Trends** page to see saved results.

