"""Google GenAI SDK service and concurrent multiplexed streaming workers.

Strictly follows:
from google import genai
from google.genai import types
NEVER uses deprecated google-generativeai.
"""

import asyncio
import os
import time
from typing import Awaitable, Callable, Optional, TypeVar
from google import genai
from google.genai import types

from app.pricing import calculate_telemetry
from app.schemas import FormatOption, VariantConfig

T = TypeVar("T")

MAX_TRANSIENT_RETRIES = 2
BASE_RETRY_DELAY_SEC = 0.75
OVERLOAD_PRIMARY_MODEL = "gemini-3.8-flash"
OVERLOAD_FALLBACK_MODEL = "gemini-3.5-flash-lite"


def is_transient_overload_error(exc: Exception) -> bool:
    """Returns True if an exception represents a 503 UNAVAILABLE or transient overload error."""
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if status_code in (429, 503):
        return True
    msg = str(exc).lower()
    transient_markers = (
        "503",
        "unavailable",
        "overloaded",
        "high demand",
        "temporarily unavailable",
        "resource_exhausted",
        "429",
    )
    return any(marker in msg for marker in transient_markers)


async def execute_with_retry(
    operation: Callable[[], Awaitable[T]],
    max_retries: int = MAX_TRANSIENT_RETRIES,
    base_delay: float = BASE_RETRY_DELAY_SEC,
    should_retry: Optional[Callable[[Exception], bool]] = None,
) -> T:
    """Executes an async SDK call with exponential backoff on 503 UNAVAILABLE / overload errors."""
    for attempt in range(max_retries + 1):
        try:
            return await operation()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            retry_allowed = should_retry(exc) if should_retry else is_transient_overload_error(exc)
            if attempt < max_retries and retry_allowed:
                await asyncio.sleep(base_delay * (2 ** attempt))
                continue
            raise


def compile_system_instruction(config: VariantConfig) -> str:
    """Compiles persona, tone, format constraints, and word limits into a structured system prompt."""
    parts = []

    if config.persona.strip():
        parts.append(f"ROLE & PERSONA:\n{config.persona.strip()}")

    if config.tone.strip():
        parts.append(f"TONE DIRECTIVE:\nMaintain a strictly {config.tone.strip()} tone throughout.")

    # Output format instructions
    fmt_directives = {
        FormatOption.BULLETS: "Format the response exclusively using clean, prioritized Markdown bullet points.",
        FormatOption.TABLE: "Format the response primarily as a well-aligned Markdown table with clear column headers.",
        FormatOption.STEPS: "Structure the response as a numbered, sequential Step-by-Step Guide.",
        FormatOption.PARAGRAPH: "Provide the entire answer as a single, cohesive, self-contained paragraph with no bullet points or subheaders.",
        FormatOption.JSON: "Respond with strictly valid JSON only. Do not include markdown preamble or post-amble conversational text.",
    }
    format_directive = fmt_directives.get(config.output_format, "")
    if format_directive:
        parts.append(f"STRUCTURAL FORMAT:\n{format_directive}")

    if config.target_word_limit is not None and config.target_word_limit > 0:
        parts.append(f"LENGTH CONSTRAINT:\nKeep the response strictly around {config.target_word_limit} words (do not exceed {int(config.target_word_limit * 1.15)} words).")

    return "\n\n".join(parts)


def compile_full_prompt(variant_prompt: str, shared_prompt: str) -> str:
    """Resolves variable substitution for {{prompt}} or merges variant and shared prompts."""
    v_prompt = (variant_prompt or "").strip()
    s_prompt = (shared_prompt or "").strip()

    if s_prompt and v_prompt:
        if "{{prompt}}" in v_prompt:
            return v_prompt.replace("{{prompt}}", s_prompt)
        if "{{input}}" in v_prompt:
            return v_prompt.replace("{{input}}", s_prompt)
        return f"{v_prompt}\n\n[Context/Input]:\n{s_prompt}"
    if v_prompt:
        return v_prompt
    if s_prompt:
        return s_prompt
    return "Provide a comprehensive and well-structured response."


async def mock_stream_worker(
    variant_label: str,
    config: VariantConfig,
    full_prompt: str,
    queue: asyncio.Queue
) -> None:
    """Simulates realistic streaming for testing and offline environments."""
    t0 = time.perf_counter()
    await queue.put({
        "type": "start",
        "variant": variant_label,
        "name": config.name,
        "model": config.model,
        "timestamp": time.time(),
    })

    # Prepare tailored mock lines matching format
    if config.output_format == FormatOption.TABLE:
        chunks = [
            "| Assessment Area | Priority | Recommendation | Impact |\n",
            "| :--- | :--- | :--- | :--- |\n",
            f"| **Constraint Adherence** | High | Configured for `{config.model}` | Low Latency |\n",
            "| **Security Policy** | Critical | Enforce strict input validation | Zero Vulnerabilities |\n",
            "| **Operational Latency** | Medium | Maintain sub-50ms queue depth | High Throughput |\n",
            "\n*Table generated under high-precision simulated evaluation.*"
        ]
    elif config.output_format == FormatOption.JSON:
        chunks = [
            "{\n",
            f'  "variant": "{variant_label}",\n',
            f'  "model": "{config.model}",\n',
            f'  "temperature": {config.temperature},\n',
            '  "status": "success",\n',
            '  "summary": "Simulated strict JSON execution compliant with schema requirements."\n',
            "}\n"
        ]
    elif config.output_format == FormatOption.STEPS:
        chunks = [
            f"### Implementation Plan for {config.name}\n\n",
            "1. **Audit Current State**: Inspect existing configuration and evaluate baseline bottlenecks.\n",
            "2. **Implement Guardrails**: Apply parameter adjustments (`temp=" + str(config.temperature) + "`).\n",
            "3. **Verify Compliance**: Validate deterministic constraints and regression test cases.\n",
            "4. **Deploy & Benchmark**: Monitor real-time token throughput and error rates.\n"
        ]
    else:
        chunks = [
            f"### Response from {config.name} ({config.model})\n\n",
            f"Analyzing prompt: *\"{full_prompt[:75]}...\"*\n\n",
            "- **Key Directive**: Applied persona directives with tone: " + config.tone + ".\n",
            "- **Resource Allocation**: High-throughput multiplexed execution via asyncio concurrent workers.\n",
            "- **Performance Profile**: Streaming chunks delivered with bounded sub-100ms latency.\n",
            "- **Production Synthesis**: Verification confirms full adherence to prompt constraints.\n"
        ]

    ttft_ms = 0.0
    accumulated_text = ""

    for idx, chunk in enumerate(chunks):
        await asyncio.sleep(0.04)  # 40ms simulation delay per chunk
        if idx == 0:
            ttft_ms = (time.perf_counter() - t0) * 1000.0

        accumulated_text += chunk
        await queue.put({
            "type": "delta",
            "variant": variant_label,
            "text": chunk,
            "index": idx,
            "timestamp": time.time(),
        })

    latency_ms = (time.perf_counter() - t0) * 1000.0
    telemetry = calculate_telemetry(config.model, full_prompt, accumulated_text, ttft_ms, latency_ms)

    await queue.put({
        "type": "metrics",
        "variant": variant_label,
        "name": config.name,
        "model": config.model,
        "metrics": telemetry,
        "timestamp": time.time(),
    })

    await queue.put({
        "type": "done",
        "variant": variant_label,
        "finish_reason": "STOP",
        "timestamp": time.time(),
    })


async def stream_gemini_variant_worker(
    variant_label: str,
    config: VariantConfig,
    shared_prompt: str,
    queue: asyncio.Queue,
    api_key: Optional[str] = None,
    mock_mode: bool = False
) -> None:
    """Streams a Gemini variant via the official Google GenAI SDK into a shared asyncio.Queue."""
    full_prompt = compile_full_prompt(config.prompt, shared_prompt)
    resolved_key = api_key or os.environ.get("GEMINI_API_KEY")

    if mock_mode or not resolved_key:
        if not mock_mode and not resolved_key:
            await queue.put({
                "type": "error",
                "variant": variant_label,
                "message": "Missing GEMINI_API_KEY. Set GEMINI_API_KEY in backend or provide an API key in Arena Settings.",
                "code": "MISSING_KEY",
                "timestamp": time.time(),
            })
            return
        await mock_stream_worker(variant_label, config, full_prompt, queue)
        return

    t0 = time.perf_counter()
    await queue.put({
        "type": "start",
        "variant": variant_label,
        "name": config.name,
        "model": config.model,
        "timestamp": time.time(),
    })

    system_instruction = compile_system_instruction(config)

    try:
        # Initialize official GenAI client
        client = genai.Client(api_key=resolved_key)

        config_args = {
            "temperature": float(config.temperature),
        }
        if system_instruction.strip():
            config_args["system_instruction"] = system_instruction.strip()

        if config.output_format == FormatOption.JSON:
            config_args["response_mime_type"] = "application/json"

        gen_config = types.GenerateContentConfig(**config_args)

        ttft_recorded = False
        ttft_ms = 0.0
        accumulated_text = ""
        chunk_idx = 0
        active_model = config.model

        async def run_stream_attempt(target_model: str) -> None:
            nonlocal ttft_recorded, ttft_ms, accumulated_text, chunk_idx
            stream = await client.aio.models.generate_content_stream(
                model=target_model,
                contents=full_prompt,
                config=gen_config,
            )

            async for chunk in stream:
                chunk_text = chunk.text or ""
                if not chunk_text:
                    continue

                if not ttft_recorded:
                    ttft_ms = (time.perf_counter() - t0) * 1000.0
                    ttft_recorded = True

                accumulated_text += chunk_text
                await queue.put({
                    "type": "delta",
                    "variant": variant_label,
                    "text": chunk_text,
                    "index": chunk_idx,
                    "timestamp": time.time(),
                })
                chunk_idx += 1

        try:
            # Retry up to MAX_TRANSIENT_RETRIES on 503 UNAVAILABLE / overload before any delta is emitted
            await execute_with_retry(
                lambda: run_stream_attempt(active_model),
                should_retry=lambda exc: chunk_idx == 0 and is_transient_overload_error(exc),
            )
        except Exception as primary_exc:
            # Automatically fall back from gemini-3.8-flash to gemini-3.5-flash-lite on 503 overload
            if (
                chunk_idx == 0
                and active_model == OVERLOAD_PRIMARY_MODEL
                and is_transient_overload_error(primary_exc)
            ):
                active_model = OVERLOAD_FALLBACK_MODEL
                await queue.put({
                    "type": "fallback",
                    "variant": variant_label,
                    "from_model": OVERLOAD_PRIMARY_MODEL,
                    "to_model": active_model,
                    "reason": str(primary_exc),
                    "timestamp": time.time(),
                })
                await execute_with_retry(
                    lambda: run_stream_attempt(active_model),
                    should_retry=lambda exc: chunk_idx == 0 and is_transient_overload_error(exc),
                )
            else:
                raise

        latency_ms = (time.perf_counter() - t0) * 1000.0
        telemetry = calculate_telemetry(
            active_model,
            full_prompt,
            accumulated_text,
            ttft_ms if ttft_recorded else latency_ms,
            latency_ms
        )

        await queue.put({
            "type": "metrics",
            "variant": variant_label,
            "name": config.name,
            "model": active_model,
            "metrics": telemetry,
            "timestamp": time.time(),
        })

        await queue.put({
            "type": "done",
            "variant": variant_label,
            "finish_reason": "STOP",
            "timestamp": time.time(),
        })

    except asyncio.CancelledError:
        await queue.put({
            "type": "cancelled",
            "variant": variant_label,
            "timestamp": time.time(),
        })
        raise
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        await queue.put({
            "type": "error",
            "variant": variant_label,
            "message": str(exc),
            "error_type": type(exc).__name__,
            "latency_ms": round(latency_ms, 1),
            "timestamp": time.time(),
        })
