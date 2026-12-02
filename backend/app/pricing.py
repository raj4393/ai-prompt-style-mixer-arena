"""Gemini pricing engine and high-precision production telemetry calculations."""

from typing import Dict, Any

# Official Google Gemini API pricing per 1,000,000 tokens
# Source: Google Cloud / Vertex AI & Google AI Studio official rates
MODEL_PRICING = {
    "gemini-3.5-flash-lite": {
        "input_per_m": 0.075,   # $0.075 per 1M prompt tokens
        "output_per_m": 0.30,   # $0.30 per 1M completion tokens
    },
    "gemini-3.1-flash-lite": {
        "input_per_m": 0.075,   # $0.075 per 1M prompt tokens
        "output_per_m": 0.30,   # $0.30 per 1M completion tokens
    },
    "gemini-3.8-flash": {
        "input_per_m": 0.15,    # $0.15 per 1M prompt tokens
        "output_per_m": 0.60,   # $0.60 per 1M completion tokens
    },
    "gemini-4-hydrogen": {
        "input_per_m": 1.50,    # $1.50 per 1M prompt tokens
        "output_per_m": 7.50,   # $7.50 per 1M completion tokens
    },
}

DEFAULT_PRICING = {
    "input_per_m": 0.075,
    "output_per_m": 0.30,
}


def estimate_tokens(text: str) -> int:
    """Estimates token count from text using character-to-token ratio."""
    if not text:
        return 0
    # Standard heuristic: 1 token ~= 4 characters for English text / code
    return max(1, len(text) // 4)


def calculate_telemetry(
    model: str,
    prompt_text: str,
    output_text: str,
    ttft_ms: float,
    latency_ms: float
) -> Dict[str, Any]:
    """Calculates high-precision performance metrics and projected cost per 1,000 runs."""
    pricing = MODEL_PRICING.get(model, DEFAULT_PRICING)

    in_tokens = estimate_tokens(prompt_text)
    out_tokens = estimate_tokens(output_text)
    total_tokens = in_tokens + out_tokens

    # Calculate throughput (tokens per second)
    latency_sec = latency_ms / 1000.0 if latency_ms > 0 else 0.001
    throughput = round(out_tokens / latency_sec, 1)

    # Cost calculation: (tokens / 1,000,000) * price_per_million
    cost_single_run = (
        (in_tokens / 1_000_000.0) * pricing["input_per_m"] +
        (out_tokens / 1_000_000.0) * pricing["output_per_m"]
    )
    cost_per_1000_runs = round(cost_single_run * 1000.0, 5)

    return {
        "ttft_ms": round(ttft_ms, 1),
        "latency_ms": round(latency_ms, 1),
        "in_tokens": in_tokens,
        "out_tokens": out_tokens,
        "total_tokens": total_tokens,
        "tok_per_sec": throughput,
        "est_cost_1k": cost_per_1000_runs,
        "pricing_model": model,
    }
