"""Comprehensive unit test suite for AI Prompt & Style Mixer Arena backend.
Tests prompt compilation, variable interpolation, pricing & telemetry,
deterministic heuristic validators, and preset catalog integrity.
"""

import asyncio
import pytest

from app.pricing import MODEL_PRICING, calculate_telemetry, estimate_tokens
from app.heuristics import run_deterministic_checks
from app.gemini_service import (
    compile_system_instruction,
    compile_full_prompt,
    execute_with_retry,
    is_transient_overload_error,
)
from app.schemas import CompareRequest, FormatOption, VariantConfig
from app.main import BUILTIN_PRESETS


# ==========================================
# 1. Prompt Compilation & Templates
# ==========================================


def test_compile_system_instruction():
    config = VariantConfig(
        name="Test Variant",
        persona="Staff Security Auditor",
        tone="Critical & Exhaustive",
        output_format=FormatOption.TABLE,
        target_word_limit=150,
        temperature=0.2
    )
    compiled = compile_system_instruction(config)
    assert "ROLE & PERSONA:\nStaff Security Auditor" in compiled
    assert "Critical & Exhaustive" in compiled
    assert "STRUCTURAL FORMAT:\nFormat the response primarily as a well-aligned Markdown table" in compiled
    assert "LENGTH CONSTRAINT:\nKeep the response strictly around 150 words" in compiled


def test_compile_full_prompt_variable_interpolation():
    template = "Summarize this bug report:\n{{prompt}}\nProvide root cause."
    shared = "Memory leak in connection pool."
    resolved = compile_full_prompt(template, shared)
    assert "Summarize this bug report:\nMemory leak in connection pool.\nProvide root cause." == resolved

    v_prompt = "Analyze performance."
    resolved_fallback = compile_full_prompt(v_prompt, shared)
    assert "Analyze performance.\n\n[Context/Input]:\nMemory leak in connection pool." == resolved_fallback


# ==========================================
# 2. Telemetry & Pricing Calculations
# ==========================================


def test_calculate_telemetry_and_pricing():
    prompt = "Explain quantum superposition in distributed systems."
    output = "Quantum superposition describes systems existing across multiple state distributions concurrently."
    
    telemetry_lite = calculate_telemetry(
        model="gemini-3.5-flash-lite",
        prompt_text=prompt,
        output_text=output,
        ttft_ms=120.5,
        latency_ms=450.0
    )
    assert telemetry_lite["ttft_ms"] == 120.5
    assert telemetry_lite["latency_ms"] == 450.0
    assert telemetry_lite["in_tokens"] > 0
    assert telemetry_lite["out_tokens"] > 0
    assert telemetry_lite["tok_per_sec"] > 0
    assert telemetry_lite["est_cost_1k"] >= 0.0

    telemetry_flash = calculate_telemetry(
        model="gemini-3.8-flash",
        prompt_text=prompt,
        output_text=output,
        ttft_ms=250.0,
        latency_ms=800.0
    )
    assert telemetry_flash["est_cost_1k"] > telemetry_lite["est_cost_1k"]


# ==========================================
# 3. Deterministic Heuristic Validators
# ==========================================


def test_deterministic_checks_word_limit():
    config = VariantConfig(target_word_limit=50)
    good_text = " ".join(["word"] * 50)
    checks_pass = run_deterministic_checks(good_text, config)
    word_check = next(c for c in checks_pass if c.name == "Target Word Limit")
    assert word_check.passed is True

    bad_text = "Just five little words here."
    checks_fail = run_deterministic_checks(bad_text, config)
    word_check_fail = next(c for c in checks_fail if c.name == "Target Word Limit")
    assert word_check_fail.passed is False


def test_deterministic_checks_strict_json():
    config = VariantConfig(output_format=FormatOption.JSON)

    valid_json = '{\n  "status": "ok",\n  "count": 42\n}'
    checks_valid = run_deterministic_checks(valid_json, config)
    json_check = next(c for c in checks_valid if c.name == "Strict JSON Syntax")
    assert json_check.passed is True

    invalid_json = 'This is not json: { broken '
    checks_invalid = run_deterministic_checks(invalid_json, config)
    json_check_fail = next(c for c in checks_invalid if c.name == "Strict JSON Syntax")
    assert json_check_fail.passed is False


def test_deterministic_checks_markdown_table():
    config = VariantConfig(output_format=FormatOption.TABLE)

    valid_table = (
        "| Service | Latency | Status |\n"
        "| :--- | :--- | :--- |\n"
        "| Auth | 12ms | Green |\n"
        "| DB | 45ms | Yellow |\n"
    )
    checks_valid = run_deterministic_checks(valid_table, config)
    table_check = next(c for c in checks_valid if c.name == "Markdown Table Structure")
    assert table_check.passed is True

    invalid_table = "Just a paragraph without any table pipe symbols."
    checks_invalid = run_deterministic_checks(invalid_table, config)
    table_check_fail = next(c for c in checks_invalid if c.name == "Markdown Table Structure")
    assert table_check_fail.passed is False


def test_deterministic_checks_steps_and_bullets():
    steps_config = VariantConfig(output_format=FormatOption.STEPS)
    steps_text = "1. First step\n2. Second step\n3. Third step"
    steps_checks = run_deterministic_checks(steps_text, steps_config)
    assert any(c.name == "Step-by-Step Sequence" and c.passed for c in steps_checks)

    bullets_config = VariantConfig(output_format=FormatOption.BULLETS)
    bullets_text = "- Bullet item 1\n- Bullet item 2\n- Bullet item 3"
    bullets_checks = run_deterministic_checks(bullets_text, bullets_config)
    assert any(c.name == "Bullet Point Structure" and c.passed for c in bullets_checks)


# ==========================================
# 4. Preset Catalog Integrity
# ==========================================


def test_builtin_presets_catalog():
    assert len(BUILTIN_PRESETS) == 3
    preset_ids = [p.id for p in BUILTIN_PRESETS]
    assert "customer_escalation" in preset_ids
    assert "code_reviewer" in preset_ids
    assert "content_repurposer" in preset_ids

    for preset in BUILTIN_PRESETS:
        assert len(preset.shared_prompt) > 20
        assert preset.variant_a.name != preset.variant_b.name
        assert preset.variant_a.temperature >= 0.0
        assert preset.variant_b.temperature >= 0.0


# ==========================================
# 5. Gemini 4 Hydrogen Pricing & Retry Logic
# ==========================================


def test_gemini_4_hydrogen_pricing():
    assert "gemini-4-hydrogen" in MODEL_PRICING
    assert MODEL_PRICING["gemini-4-hydrogen"]["input_per_m"] == 1.50
    assert MODEL_PRICING["gemini-4-hydrogen"]["output_per_m"] == 7.50

    telemetry_h2 = calculate_telemetry(
        model="gemini-4-hydrogen",
        prompt_text="A" * 400,   # 100 in tokens
        output_text="B" * 400,   # 100 out tokens
        ttft_ms=150.0,
        latency_ms=500.0,
    )
    # 100/1M * 1.50 + 100/1M * 7.50 = 0.0009 per run -> 0.90 per 1k runs
    assert telemetry_h2["est_cost_1k"] == pytest.approx(0.9, rel=1e-3)


def test_is_transient_overload_error():
    class MockAPIError(Exception):
        def __init__(self, msg, code=None):
            super().__init__(msg)
            self.code = code

    assert is_transient_overload_error(MockAPIError("503 UNAVAILABLE: model overloaded", code=503)) is True
    assert is_transient_overload_error(MockAPIError("429 RESOURCE_EXHAUSTED", code=429)) is True
    assert is_transient_overload_error(MockAPIError("Service temporarily unavailable")) is True
    assert is_transient_overload_error(MockAPIError("400 INVALID_ARGUMENT: bad request", code=400)) is False


def _drive_coro_sync(coro):
    """Drives a coroutine that awaits only immediate/mocked awaitables without an OS socket loop."""
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    raise RuntimeError("Coroutine yielded unexpectedly during synchronous test")


def test_execute_with_retry_backoff_succeeds_and_exhausts(monkeypatch):
    recorded_delays = []

    async def fake_sleep(delay):
        recorded_delays.append(delay)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)

    class TransientError(Exception):
        code = 503

    class FatalError(Exception):
        code = 400

    # Case 1: Succeeds on 3rd attempt (after 2 retries with exponential backoff)
    attempts_ok = 0

    async def flaky_then_ok():
        nonlocal attempts_ok
        attempts_ok += 1
        if attempts_ok < 3:
            raise TransientError("503 UNAVAILABLE")
        return "recovered"

    res = _drive_coro_sync(execute_with_retry(flaky_then_ok, max_retries=2, base_delay=0.75))
    assert res == "recovered"
    assert attempts_ok == 3
    assert recorded_delays == [0.75, 1.5]

    # Case 2: Exhausts after 2 retries (3 total attempts)
    recorded_delays.clear()
    attempts_fail = 0

    async def always_503():
        nonlocal attempts_fail
        attempts_fail += 1
        raise TransientError("503 UNAVAILABLE")

    with pytest.raises(TransientError):
        _drive_coro_sync(execute_with_retry(always_503, max_retries=2, base_delay=0.75))
    assert attempts_fail == 3
    assert recorded_delays == [0.75, 1.5]

    # Case 3: Does not retry non-transient error
    recorded_delays.clear()
    attempts_fatal = 0

    async def bad_request():
        nonlocal attempts_fatal
        attempts_fatal += 1
        raise FatalError("400 INVALID_ARGUMENT")

    with pytest.raises(FatalError):
        _drive_coro_sync(execute_with_retry(bad_request, max_retries=2, base_delay=0.75))
    assert attempts_fatal == 1
    assert recorded_delays == []


def test_default_models_and_31_flash_lite():
    default_cfg = VariantConfig()
    assert default_cfg.model == "gemini-3.5-flash-lite"

    for preset in BUILTIN_PRESETS:
        assert preset.variant_a.model == "gemini-3.5-flash-lite"
        assert preset.variant_b.model == "gemini-3.5-flash-lite"

    assert "gemini-3.1-flash-lite" in MODEL_PRICING
    assert "gemini-3.5-flash-lite" in MODEL_PRICING


def test_stream_worker_fallback_from_38_flash_to_35_flash_lite(monkeypatch):
    import app.gemini_service as gs

    async def fake_sleep(_delay):
        return None

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)

    class Overload503Error(Exception):
        code = 503

    class FakeChunk:
        def __init__(self, text):
            self.text = text

    called_models = []

    class FakeAsyncModels:
        async def generate_content_stream(self, model, contents, config):
            called_models.append(model)
            if model == "gemini-3.8-flash":
                raise Overload503Error("503 UNAVAILABLE: overloaded")

            async def chunk_gen():
                yield FakeChunk("Fallback ")
                yield FakeChunk("output")

            return chunk_gen()

    class FakeClient:
        def __init__(self, api_key):
            self.aio = type("AIO", (), {"models": FakeAsyncModels()})()

    monkeypatch.setattr(gs.genai, "Client", FakeClient)

    class FakeQueue:
        def __init__(self):
            self.items = []

        async def put(self, item):
            self.items.append(item)

    queue = FakeQueue()
    cfg = VariantConfig(name="Test 3.8", model="gemini-3.8-flash")
    _drive_coro_sync(
        gs.stream_gemini_variant_worker(
            variant_label="A",
            config=cfg,
            shared_prompt="Test fallback",
            queue=queue,
            api_key="fake-key",
            mock_mode=False,
        )
    )

    # 3 attempts on gemini-3.8-flash (initial + 2 retries), then 1 on gemini-3.5-flash-lite
    assert called_models == [
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]
    event_types = [e["type"] for e in queue.items]
    assert "fallback" in event_types
    assert "delta" in event_types
    assert "metrics" in event_types
    assert "done" in event_types

    fallback_ev = next(e for e in queue.items if e["type"] == "fallback")
    assert fallback_ev["from_model"] == "gemini-3.8-flash"
    assert fallback_ev["to_model"] == "gemini-3.5-flash-lite"

    metrics_ev = next(e for e in queue.items if e["type"] == "metrics")
    assert metrics_ev["model"] == "gemini-3.5-flash-lite"
    assert metrics_ev["metrics"]["pricing_model"] == "gemini-3.5-flash-lite"


def test_compare_request_resilient_defaults_and_aliases():
    req = CompareRequest.model_validate({
        "prompt": "Compare caching layers",
        "variant_a": {
            "system_persona": "Strict Reviewer",
            "word_limit": 0,
            "model": "",
        },
        "variant_b": {},
    })
    assert req.shared_prompt == "Compare caching layers"
    assert req.variant_a.persona == "Strict Reviewer"
    assert req.variant_a.target_word_limit is None
    assert req.variant_a.model == "gemini-3.5-flash-lite"
    assert req.variant_b.model == "gemini-3.5-flash-lite"


def test_stream_compare_missing_api_key_returns_400(monkeypatch):
    from fastapi import HTTPException
    from starlette.requests import Request
    from app.main import stream_compare

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    scope = {"type": "http", "method": "POST", "path": "/api/stream-compare", "headers": []}
    req = Request(scope)
    payload = CompareRequest(shared_prompt="Hello world", mock_mode=False, api_key=None)

    with pytest.raises(HTTPException) as exc_info:
        _drive_coro_sync(stream_compare(req, payload))

    assert exc_info.value.status_code == 400
    assert "GEMINI_API_KEY is missing" in exc_info.value.detail


def test_stream_compare_unexpected_setup_exception_returns_json_500(monkeypatch):
    import json
    from starlette.requests import Request
    import app.main as app_main

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def broken_queue():
        raise RuntimeError("Simulated queue initialization failure")

    monkeypatch.setattr(app_main.asyncio, "Queue", broken_queue)
    scope = {"type": "http", "method": "POST", "path": "/api/stream-compare", "headers": []}
    req = Request(scope)
    payload = CompareRequest(shared_prompt="Hello world", mock_mode=True)

    resp = _drive_coro_sync(app_main.stream_compare(req, payload))
    assert resp.status_code == 500
    body = json.loads(resp.body.decode("utf-8"))
    assert body["detail"] == "RuntimeError: Simulated queue initialization failure"


def test_byok_header_priority_and_prompt_char_limit(monkeypatch):
    from fastapi import HTTPException
    from starlette.requests import Request
    import app.main as app_main

    app_main._rate_limit_buckets.clear()
    monkeypatch.setenv("GEMINI_API_KEY", "server-env-key")

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/stream-compare",
        "headers": [(b"x-gemini-api-key", b"user-byok-key")],
    }
    req = Request(scope)
    assert app_main.resolve_api_key(req, "body-key") == "user-byok-key"

    scope_no_hdr = {"type": "http", "method": "POST", "path": "/api/stream-compare", "headers": []}
    req_no_hdr = Request(scope_no_hdr)
    assert app_main.resolve_api_key(req_no_hdr, None) == "server-env-key"

    too_long_payload = CompareRequest(shared_prompt="x" * 4001, mock_mode=True)
    with pytest.raises(HTTPException) as exc_info:
        _drive_coro_sync(app_main.stream_compare(req_no_hdr, too_long_payload))
    assert exc_info.value.status_code == 400
    assert "4,000-character limit" in exc_info.value.detail


def test_per_ip_rate_limit_429_and_byok_bypass():
    from fastapi import HTTPException
    from starlette.requests import Request
    import app.main as app_main

    app_main._rate_limit_buckets.clear()
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/stream-compare",
        "headers": [],
        "client": ("10.0.0.42", 12345),
    }
    req = Request(scope)

    for _ in range(12):
        app_main.enforce_rate_limit(req, has_byok_key=False)

    with pytest.raises(HTTPException) as exc_info:
        app_main.enforce_rate_limit(req, has_byok_key=False)
    assert exc_info.value.status_code == 429
    assert exc_info.value.detail == "Rate limit reached—please wait a moment or add your own API key"

    # BYOK users bypass server quota rate limiting
    app_main.enforce_rate_limit(req, has_byok_key=True)
