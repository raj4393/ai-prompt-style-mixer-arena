# AI Prompt & Style Mixer Arena

A side-by-side LLM prompt engineering, style mixing, and evaluation workbench built with **FastAPI**, the official **Google GenAI SDK (`google-genai`)**, **React 18**, **Vite**, **Tailwind CSS**, and **Framer Motion**.

Designed with a **Calm, Minimalist & Progressive Disclosure** interface (`#0B0D11` canvas, `#13161D` cards, rounded `20px` surfaces) so you can focus on prompt iteration and response quality without visual clutter.

---

## Key Features

- **Side-by-Side Multiplexed SSE Streaming (`POST /api/stream-compare`):** Streams Variant A and Variant B concurrently over a single Server-Sent Events stream backed by `asyncio.Queue`, parsed incrementally via `fetch()` + `ReadableStream` (`AbortController` cancellation supported).
- **Supported Gemini Models & Automatic Resilience:**
  - `gemini-3.5-flash-lite` (default across Variant A, Variant B, presets, and evaluation judge)
  - `gemini-3.1-flash-lite`
  - `gemini-3.8-flash` (with automatic fallback to `gemini-3.5-flash-lite` on `503 UNAVAILABLE` overload errors)
  - `gemini-4-hydrogen` (`$1.50 / $7.50` per 1M tokens)
  - Automatic exponential-backoff retries (up to 2 retries) on transient `503` / overload errors.
- **Progressive Disclosure Mixer Controls:** Keep `Target Model`, `Output Format`, `Word Limit`, and `Temperature` cleanly tucked inside each variant card's collapsible `Settings` accordion until needed, alongside single-line Battle Preset pills and inline `Word Diff` / `Blind Mode` controls.
- **Live Telemetry & Cost Estimator:** Displays TTFT (ms), total latency (ms), throughput (tok/s), estimated tokens, and projected cost per 1,000 runs.
- **Hybrid Evaluation Engine (`POST /api/evaluate`):** Combines deterministic Python checks (word limits, strict JSON, Markdown tables, numbered steps/bullets) with a structured Gemini LLM judge and concise Winner Banner (`View Detailed Rubric` toggle).
- **One-Click `</> Export Code`:** Every variant card includes an `Export Code` modal generating ready-to-run `Python (google-genai)` and `JavaScript (@google/genai)` snippets matching that variant's `model`, `system_instruction`, `temperature`, and prompt.
- **Bring Your Own API Key (BYOK):** Visitors can supply their own Gemini API key from the top-bar `API Key` modal. Keys are persisted only in browser `sessionStorage` (never `localStorage`), include a 1-click `Clear` button, and are sent via the `X-Gemini-Api-Key` header.
- **Production Safeguards:** In-memory per-IP rate limiting (12 requests/minute per IP returning `HTTP 429`, bypassed when using BYOK) and a `4,000`-character prompt length guard (`HTTP 400`).
- **Batch Suite & Run History:** Run multi-case regression comparisons, compare aggregate win rates/latency/cost, and reload or export past runs as JSON.

---

## Project Structure

```text
ai-prompt-style-mixer-arena/
├── backend/
│   ├── app/
│   │   ├── gemini_service.py   # Streaming workers, retry backoff, fallback logic
│   │   ├── heuristics.py       # Deterministic prompt/format validators
│   │   ├── main.py             # FastAPI endpoints, BYOK resolution, rate limiting, CORS
│   │   ├── presets.py          # Model catalog & built-in style presets
│   │   ├── pricing.py          # Token estimation & cost per 1k runs
│   │   └── schemas.py          # Pydantic v2 request/response schemas
│   ├── tests/
│   │   └── test_main.py        # Pytest test suite
│   ├── .env.example
│   ├── main.py                 # Uvicorn entrypoint (loads backend/.env)
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── App.jsx             # Arena workbench, BYOK modal, SSE consumer
    │   ├── VariantCard.jsx     # Collapsible settings, streamed output, Export Code modal
    │   ├── PresetBar.jsx       # Single-line battle preset pills & custom presets
    │   ├── JudgeScorecard.jsx  # Winner banner & collapsible detailed rubric
    │   ├── BatchRunner.jsx     # Batch regression suite
    │   └── HistoryDrawer.jsx   # Local run history & JSON export
    ├── .env.example
    ├── package.json
    └── vite.config.js
```

---

## Local Setup

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- A Google Gemini API key (or supply one in the UI via `API Key` / use Offline Simulation Mode)

### 1. Backend (FastAPI on port `8000`)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Configure environment variables
Copy-Item .env.example .env
# Edit backend/.env and set GEMINI_API_KEY=your_gemini_api_key_here

# Start the API server
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

On macOS/Linux:
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend (Vite + React on port `5173`)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Locally, Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Running Verification Checks

### Backend Tests
```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

### Frontend Production Build
```powershell
cd frontend
npm run build
```

---

## Cloud Deployment Notes

- **Frontend (e.g., Vercel):**
  - Copy `frontend/.env.example` or configure `VITE_API_URL` in your deployment environment variables to point to your deployed FastAPI backend URL (e.g. `https://your-backend.onrender.com`). Leave `VITE_API_URL` empty for local development with Vite's `/api` proxy.
- **Backend (e.g., Render / Railway / Fly.io):**
  - Set `GEMINI_API_KEY` (optional if relying strictly on visitor BYOK) and `ALLOWED_ORIGINS` (comma-separated frontend URLs, e.g. `https://your-app.vercel.app`). `*.vercel.app` preview origins are also permitted via CORS regex.
