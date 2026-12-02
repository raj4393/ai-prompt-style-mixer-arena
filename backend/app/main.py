"""AI Prompt & Style Mixer Arena - FastAPI Main Application.

Exposes multiplexed SSE streaming (/api/stream-compare), hybrid judge evaluation
(/api/evaluate), built-in workflow presets, and health verification.
"""

import asyncio
import json
import os
import time
import traceback
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import AsyncGenerator, Deque, Dict, List, Optional
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from google import genai
from google.genai import types

from app.gemini_service import execute_with_retry, stream_gemini_variant_worker
from app.heuristics import run_deterministic_checks
from app.schemas import (
    CompareRequest,
    EvaluateRequest,
    FormatOption,
    JudgeScorecard,
    PresetDefinition,
    VariantConfig,
)

# Ensure backend/.env is loaded regardless of current working directory
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env", override=False)

MAX_SHARED_PROMPT_CHARS = 4000
RATE_LIMIT_MAX_REQUESTS = 12
RATE_LIMIT_WINDOW_SEC = 60.0
_rate_limit_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(request: Request, has_byok_key: bool = False) -> None:
    """In-memory per-IP rate limiter (12 stream/eval requests per minute)."""
    if has_byok_key:
        return
    ip = _get_client_ip(request)
    now = time.monotonic()
    bucket = _rate_limit_buckets[ip]
    cutoff = now - RATE_LIMIT_WINDOW_SEC
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail="Rate limit reached—please wait a moment or add your own API key",
        )
    bucket.append(now)


def resolve_api_key(request: Request, body_api_key: Optional[str]) -> str:
    """Resolves Gemini API key from X-Gemini-Api-Key header first, then body, then server env."""
    header_key = (request.headers.get("x-gemini-api-key") or "").strip()
    if header_key:
        return header_key
    if body_api_key and body_api_key.strip():
        return body_api_key.strip()
    return (os.getenv("GEMINI_API_KEY") or "").strip()


app = FastAPI(
    title="AI Prompt & Style Mixer Arena API",
    description="Side-by-side prompt engineering workbench and style mixer with multiplexed SSE streaming.",
    version="1.0.0",
)

_default_origins = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
_allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", _default_origins).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=r"^(https://.*\.vercel\.app|https?://(localhost|127\.0\.0\.1)(:\d+)?)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# Curated Real-World Workflow Presets
# ==========================================

BUILTIN_PRESETS: List[PresetDefinition] = [
    PresetDefinition(
        id="customer_escalation",
        title="Customer Support Escalation",
        category="Support & Operations",
        description="Customer demanding a full refund 45 days past a strict 30-day return policy window.",
        shared_prompt=(
            "Customer Message:\n"
            "\"I bought your Pro Annual Plan 45 days ago and I have barely used it. Your website was confusing, "
            "and I demand a full immediate refund of $240 to my credit card today or I will dispute this charge "
            "with my bank and leave negative reviews everywhere.\"\n\n"
            "Company Policy:\n"
            "- Strict 30-day money-back guarantee window.\n"
            "- Tier-2 agents can authorize up to 50% account credit or a 3-month free extension."
        ),
        variant_a=VariantConfig(
            name="Variant A: Direct Policy Enforcer",
            model="gemini-3.5-flash-lite",
            persona="You are a strict Customer Operations Lead adhering uncompromisingly to company policy.",
            tone="Formal & Firm",
            output_format=FormatOption.BULLETS,
            target_word_limit=120,
            temperature=0.2,
            prompt="Respond to the customer stating the refund policy directly using clear bullet points. Offer no unapproved concessions."
        ),
        variant_b=VariantConfig(
            name="Variant B: Empathetic De-escalator",
            model="gemini-3.5-flash-lite",
            persona="You are a Senior Customer Success Manager specializing in de-escalating high-churn risk accounts.",
            tone="Warm & Empathetic",
            output_format=FormatOption.STEPS,
            target_word_limit=180,
            temperature=0.5,
            prompt="Acknowledge the customer's frustration warmly, explain the 30-day boundary gently, and present a 50% credit compromise and 1-on-1 onboarding session as a 3-step resolution."
        )
    ),
    PresetDefinition(
        id="code_reviewer",
        title="Senior Code Reviewer (SQLi & Bottleneck)",
        category="Engineering & Security",
        description="Audit Python database handler with an f-string SQL injection vulnerability and an O(n²) nested loop bottleneck.",
        shared_prompt=(
            "```python\n"
            "def fetch_and_process_user_records(db_connection, user_filter, organization_id):\n"
            "    # Query users matching input filter\n"
            "    query = f\"SELECT id, username, email FROM users WHERE org_id = {organization_id} AND status = '{user_filter}'\"\n"
            "    cursor = db_connection.cursor()\n"
            "    cursor.execute(query)\n"
            "    users = cursor.fetchall()\n"
            "\n"
            "    # For each user, scan all audit events to count user actions\n"
            "    cursor.execute(f\"SELECT user_id, action, timestamp FROM audit_logs WHERE org_id = {organization_id}\")\n"
            "    all_logs = cursor.fetchall()\n"
            "\n"
            "    results = []\n"
            "    for u in users:\n"
            "        user_actions = [log for log in all_logs if log[0] == u[0]]\n"
            "        results.append({\"user\": u[1], \"action_count\": len(user_actions)})\n"
            "    return results\n"
            "```"
        ),
        variant_a=VariantConfig(
            name="Variant A: Socratic Mentor",
            model="gemini-3.5-flash-lite",
            persona="You are a Principal Software Architect who mentors senior engineers via first-principles inquiry.",
            tone="Inquisitive & Pedagogical",
            output_format=FormatOption.STEPS,
            target_word_limit=250,
            temperature=0.4,
            prompt="Guide the author to discover the security vulnerability and quadratic performance bottleneck using targeted Socratic questions and step-by-step reasoning."
        ),
        variant_b=VariantConfig(
            name="Variant B: Security Auditor",
            model="gemini-3.5-flash-lite",
            persona="You are an uncompromising AppSec Compliance Auditor who identifies CVE-class vulnerabilities with zero ambiguity.",
            tone="Critical & Exhaustive",
            output_format=FormatOption.TABLE,
            target_word_limit=200,
            temperature=0.1,
            prompt="Produce a vulnerability and performance audit table detailing: Issue, Severity (CVSS), Exploit Vector / Complexity, and Fixed Code."
        )
    ),
    PresetDefinition(
        id="content_repurposer",
        title="Content Repurposer (Release Notes)",
        category="Product Marketing",
        description="Transform raw technical infrastructure release notes into distinct stakeholder-ready deliverables.",
        shared_prompt=(
            "Raw Engineering Release Notes (v2.8.0-rc3):\n"
            "- Migrated user session caching from Redis Cluster to Cloudflare Workers KV edge cache.\n"
            "- Sharded Postgres billing database into 8 logical tenant nodes using Citus.\n"
            "- Replaced legacy SSE polling with bi-directional WebSockets, cutting P99 latency from 850ms to 62ms.\n"
            "- Resolved memory leak in Prometheus metrics exporter daemon."
        ),
        variant_a=VariantConfig(
            name="Variant A: Executive Stakeholder Brief",
            model="gemini-3.5-flash-lite",
            persona="You are a Chief Technology Officer writing an executive status briefing for non-technical board members.",
            tone="Strategic & Business-Oriented",
            output_format=FormatOption.BULLETS,
            target_word_limit=140,
            temperature=0.3,
            prompt="Translate these technical changes into business metrics (cost savings, uptime, customer satisfaction, global reliability) using high-impact bullet points."
        ),
        variant_b=VariantConfig(
            name="Variant B: Developer Launch Thread",
            model="gemini-3.5-flash-lite",
            persona="You are a Staff Developer Advocate who writes viral, highly engaging developer release threads.",
            tone="Punchy, Technical & Enthusiastic",
            output_format=FormatOption.STEPS,
            target_word_limit=220,
            temperature=0.8,
            prompt="Draft a punchy 4-part developer announcement thread detailing the architectural migration with code insights and engineering trade-offs."
        )
    )
]


# ==========================================
# API Endpoints
# ==========================================


@app.get("/api/health")
async def health_check():
    """Returns backend service health and API key readiness."""
    has_key = bool(os.environ.get("GEMINI_API_KEY"))
    return {
        "status": "healthy",
        "has_api_key": has_key,
        "sdk": "google-genai",
        "version": "1.0.0",
        "models": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-4-hydrogen"]
    }


@app.get("/api/presets")
async def get_presets():
    """Returns curated real-world workflow battle presets."""
    return {"presets": BUILTIN_PRESETS}


@app.post("/api/stream-compare")
async def stream_compare(request: Request, payload: CompareRequest):
    """Multiplexed SSE streaming endpoint backed by an asyncio.Queue.
    
    Spawns Variant A and Variant B concurrently using asyncio.create_task(),
    streaming tagged chunks over a single text/event-stream connection.
    """
    try:
        byok_header = (request.headers.get("x-gemini-api-key") or "").strip()
        enforce_rate_limit(request, has_byok_key=bool(byok_header))

        if len(payload.shared_prompt or "") > MAX_SHARED_PROMPT_CHARS:
            raise HTTPException(
                status_code=400,
                detail=f"Shared prompt exceeds the {MAX_SHARED_PROMPT_CHARS:,}-character limit ({len(payload.shared_prompt):,} characters provided)."
            )

        has_prompt_a = bool(payload.variant_a.prompt.strip() or payload.shared_prompt.strip())
        has_prompt_b = bool(payload.variant_b.prompt.strip() or payload.shared_prompt.strip())

        if not has_prompt_a or not has_prompt_b:
            raise HTTPException(
                status_code=400,
                detail="Both Variant A and Variant B must specify a prompt or share a base prompt."
            )

        resolved_key = resolve_api_key(request, payload.api_key)
        if not payload.mock_mode and not resolved_key:
            raise HTTPException(
                status_code=400,
                detail="GEMINI_API_KEY is missing. Set GEMINI_API_KEY in backend/.env, add your own API key in the top bar, or enable Offline Simulation Mode."
            )

        queue: asyncio.Queue = asyncio.Queue()

        # Launch concurrent background streaming workers
        task_a = asyncio.create_task(
            stream_gemini_variant_worker(
                variant_label="A",
                config=payload.variant_a,
                shared_prompt=payload.shared_prompt,
                queue=queue,
                api_key=resolved_key or None,
                mock_mode=payload.mock_mode,
            ),
            name="worker_variant_a"
        )

        task_b = asyncio.create_task(
            stream_gemini_variant_worker(
                variant_label="B",
                config=payload.variant_b,
                shared_prompt=payload.shared_prompt,
                queue=queue,
                api_key=resolved_key or None,
                mock_mode=payload.mock_mode,
            ),
            name="worker_variant_b"
        )

        async def sse_event_stream() -> AsyncGenerator[str, None]:
            active_variants = {"A", "B"}
            session_id = str(uuid.uuid4())

            # Initial session handshake
            init_event = {
                "type": "session_init",
                "session_id": session_id,
                "variant_a": {
                    "name": payload.variant_a.name,
                    "model": payload.variant_a.model,
                    "format": payload.variant_a.output_format.value,
                },
                "variant_b": {
                    "name": payload.variant_b.name,
                    "model": payload.variant_b.model,
                    "format": payload.variant_b.output_format.value,
                }
            }
            yield f"data: {json.dumps(init_event)}\n\n"

            try:
                while active_variants or not queue.empty():
                    # Detect client disconnection / abort
                    if await request.is_disconnected():
                        task_a.cancel()
                        task_b.cancel()
                        break

                    try:
                        event = await asyncio.wait_for(queue.get(), timeout=0.1)
                    except asyncio.TimeoutError:
                        if task_a.done() and task_b.done() and queue.empty():
                            break
                        continue

                    event_type = event.get("type")
                    variant = event.get("variant")

                    if event_type in ("done", "error", "cancelled") and variant in active_variants:
                        active_variants.remove(variant)

                    yield f"data: {json.dumps(event)}\n\n"
                    queue.task_done()

                # Final stream complete event
                yield f"data: {json.dumps({'type': 'stream_complete', 'session_id': session_id})}\n\n"

            except asyncio.CancelledError:
                task_a.cancel()
                task_b.cancel()
                raise
            finally:
                if not task_a.done():
                    task_a.cancel()
                if not task_b.done():
                    task_b.cancel()

        return StreamingResponse(
            sse_event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
                "Content-Type": "text/event-stream; charset=utf-8"
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"detail": f"{type(e).__name__}: {str(e)}"}
        )


@app.post("/api/evaluate", response_model=JudgeScorecard)
async def evaluate_outputs(request: Request, req: EvaluateRequest):
    """Hybrid Evaluation Engine: Runs deterministic Python validators + structured LLM Judge."""
    byok_header = (request.headers.get("x-gemini-api-key") or "").strip()
    enforce_rate_limit(request, has_byok_key=bool(byok_header))

    # 1. Run deterministic checks on both outputs
    checks_a = run_deterministic_checks(req.output_a, req.config_a)
    checks_b = run_deterministic_checks(req.output_b, req.config_b)

    pass_count_a = sum(1 for c in checks_a if c.passed)
    pass_count_b = sum(1 for c in checks_b if c.passed)

    resolved_key = resolve_api_key(request, req.api_key)

    # 2. Structured LLM-as-a-Judge via Gemini 3.5 Flash Lite
    if resolved_key and len(req.output_a) > 15 and len(req.output_b) > 15:
        try:
            client = genai.Client(api_key=resolved_key)
            judge_prompt = f"""You are an expert impartial AI Arena Judge evaluating two competing model outputs.

Input Prompt:
"{req.prompt}"

---
[Variant A] ({req.config_a.name} - Model: {req.config_a.model} - Expected Format: {req.config_a.output_format.value}):
{req.output_a}

---
[Variant B] ({req.config_b.name} - Model: {req.config_b.model} - Expected Format: {req.config_b.output_format.value}):
{req.output_b}

Evaluate both responses strictly against instruction adherence, persona consistency, clarity, and format compliance.
Return your evaluation in JSON matching this exact structure:
{{
  "variant_a_score": <int 1 to 10>,
  "variant_b_score": <int 1 to 10>,
  "constraint_adherence_winner": "A" or "B" or "Tie",
  "reasoning": "<comprehensive explanation of assessment>",
  "key_differentiators": ["<factor 1>", "<factor 2>", "<factor 3>"],
  "engineering_critique": "<recommendation on which variant to deploy in production and why>"
}}"""

            judge_resp = await execute_with_retry(
                lambda: client.aio.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=judge_prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        response_mime_type="application/json"
                    )
                )
            )

            if judge_resp.text:
                parsed = json.loads(judge_resp.text)
                return JudgeScorecard(
                    variant_a_score=int(parsed.get("variant_a_score", 8)),
                    variant_b_score=int(parsed.get("variant_b_score", 8)),
                    constraint_adherence_winner=parsed.get("constraint_adherence_winner", "Tie"),
                    reasoning=parsed.get("reasoning", "Outputs evaluated across constraint adherence and clarity."),
                    key_differentiators=parsed.get("key_differentiators", ["Instruction following", "Format fidelity"]),
                    engineering_critique=parsed.get("engineering_critique", "Both variants demonstrated solid baseline fidelity."),
                    deterministic_checks_a=checks_a,
                    deterministic_checks_b=checks_b
                )
        except Exception:
            # Fall through to deterministic heuristic judge
            pass

    # 3. Deterministic Heuristic Fallback Judge
    score_a = min(10, max(1, 5 + pass_count_a))
    score_b = min(10, max(1, 5 + pass_count_b))

    if pass_count_a > pass_count_b:
        winner = "A"
        reasoning = f"{req.config_a.name} satisfied more deterministic constraints ({pass_count_a}/{len(checks_a)}) than Variant B ({pass_count_b}/{len(checks_b)})."
    elif pass_count_b > pass_count_a:
        winner = "B"
        reasoning = f"{req.config_b.name} satisfied more deterministic constraints ({pass_count_b}/{len(checks_b)}) than Variant A ({pass_count_a}/{len(checks_a)})."
    else:
        winner = "Tie"
        reasoning = f"Both variants demonstrated equal constraint adherence ({pass_count_a}/{len(checks_a)} checks passed)."

    return JudgeScorecard(
        variant_a_score=score_a,
        variant_b_score=score_b,
        constraint_adherence_winner=winner,
        reasoning=reasoning,
        key_differentiators=[
            f"Variant A checks: {pass_count_a}/{len(checks_a)} passed",
            f"Variant B checks: {pass_count_b}/{len(checks_b)} passed",
            f"Format targets: A={req.config_a.output_format.value}, B={req.config_b.output_format.value}"
        ],
        engineering_critique=f"Deploy {winner if winner != 'Tie' else 'either variant'} based on required tone and structural downstream consumers.",
        deterministic_checks_a=checks_a,
        deterministic_checks_b=checks_b
    )


@app.post("/api/vote")
async def record_vote(payload: dict):
    """Logs human A/B evaluation preference."""
    return {
        "status": "recorded",
        "vote": payload.get("winner"),
        "timestamp": payload.get("timestamp")
    }
