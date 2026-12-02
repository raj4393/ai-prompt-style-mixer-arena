"""Automated 5+ Minute 1080p Narrated Demo Video Generator
for the AI Prompt & Style Mixer Arena.

Pipeline:
1. Generates 8 chapter neural voiceover tracks using `edge-tts` (`en-US-AndrewNeural`)
   and measures their exact audio durations via MoviePy.
2. Ensures FastAPI backend (127.0.0.1:8000) and Vite React frontend (localhost:5173)
   are running (auto-launching in background subprocesses if needed).
3. Launches Chromium at 1920x1080 via Playwright with video recording enabled,
   injecting an animated cursor highlight ring and bottom-left chapter overlay.
4. Executes all 8 interactive chapters synchronized precisely to each chapter's
   measured TTS clip duration (padding to >= 312s total duration).
5. Composites the continuous 1080p browser recording with chapter-aligned audio
   tracks using MoviePy / imageio-ffmpeg and outputs `demo_walkthrough_5min.mp4`.
6. Verifies the final MP4 file for valid video + audio streams and >= 300s length.
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
import imageio_ffmpeg
from moviepy import AudioFileClip, CompositeAudioClip, VideoFileClip
from playwright.async_api import Page, async_playwright

# ==============================================================================
# Paths & Configuration
# ==============================================================================

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
WORK_DIR = ROOT_DIR / "demo_build_artifacts"
OUTPUT_MP4 = ROOT_DIR / "demo_walkthrough_5min.mp4"

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://localhost:5173"

TTS_VOICE = "en-US-AndrewNeural"
TTS_RATE = "-2%"
MIN_TOTAL_DURATION_SEC = 312.0  # Guarantee 5m12s+ (within 5:00 - 5:30 target)
VIEWPORT = {"width": 1920, "height": 1080}


# ==============================================================================
# 8-Chapter Narration Script (Target: ~780 words / ~315 seconds)
# ==============================================================================

CHAPTERS: List[Dict[str, str]] = [
    {
        "id": "01",
        "title": "Problem & Architecture Overview",
        "time_label": "0:00 – 0:40",
        "narration": (
            "Welcome to the AI Prompt and Style Mixer Arena, a production-grade workbench "
            "built to solve one of the biggest bottlenecks in LLM engineering. "
            "Standard single-prompt chat interfaces force engineers into slow, sequential guesswork, "
            "making it impossible to fairly compare system instructions, output formats, or model latencies side by side. "
            "This arena solves that with an obsidian dark-mode workbench powered by a FastAPI backend, "
            "the official Google GenAI SDK, and React. "
            "At the top, you have instant toggles for Word Diff, Blind Evaluation Mode, a multi-case Batch Suite, "
            "and persistent Match History, all backed by a single multiplexed Server-Sent Events stream."
        ),
    },
    {
        "id": "02",
        "title": "Battle Presets & Custom Preset Workflow",
        "time_label": "0:40 – 1:20",
        "narration": (
            "Instead of starting from a blank page, the Battle Presets bar lets you load realistic production scenarios in one click. "
            "Notice the smooth shared-element spring animation as we switch between Customer Support Escalation, "
            "a Senior Code Reviewer auditing Python code for f-string SQL injection and quadratic complexity bottlenecks, "
            "and a Content Repurposer turning raw engineering release notes into executive briefings or developer launch threads. "
            "Every preset populates both the shared input context and tailored Variant A and Variant B configurations. "
            "You can also click Save Current as Preset to persist your own prompt pairings directly in local storage for instant reuse."
        ),
    },
    {
        "id": "03",
        "title": "Side-by-Side Style Mixers",
        "time_label": "1:20 – 2:00",
        "narration": (
            "Now let us inspect the side-by-side Style Mixers, color-coded in electric cyan for Variant A "
            "and warm amber for Variant B. Each card provides independent controls for Target Model routing, "
            "including Gemini 3.5 Flash Lite, Gemini 3.1 Flash Lite, Gemini 3.8 Flash with automatic overload fallback, "
            "and frontier Gemini 4 Hydrogen. Below the model selector, you can fine-tune the System Persona, "
            "Tone Directive, strict Output Format such as Markdown Tables, Step-by-Step Guides, or Strict JSON, "
            "along with an optional Target Word Limit and sampling Temperature slider. "
            "Need to export a prompt to production code? Just click Copy Prompt for an instant compiled system prompt."
        ),
    },
    {
        "id": "04",
        "title": "Multiplexed Concurrent Streaming & Telemetry",
        "time_label": "2:00 – 2:50",
        "narration": (
            "Let us put our Senior Code Reviewer battle to the test by clicking Run Arena Stream. "
            "Under the hood, FastAPI spawns two concurrent asyncio tasks that push tagged delta events "
            "into a shared asyncio Queue over a single POST slash api slash stream-compare response. "
            "On the frontend, a fetch ReadableStream and TextDecoder parse both responses simultaneously in real time, "
            "while an AbortController lets you cancel the stream at any moment. "
            "Watch how Variant A renders a step-by-step mentoring guide while Variant B streams a structured Markdown audit table. "
            "At the bottom of each pane, the live telemetry bar displays Time to First Token in milliseconds, "
            "total latency, tokens per second throughput, token count, and estimated USD cost per one thousand runs."
        ),
    },
    {
        "id": "05",
        "title": "Word-Level Diff & Blind Mode A/B Voting",
        "time_label": "2:50 – 3:30",
        "narration": (
            "Once both variants finish streaming, raw reading alone can miss subtle phrasing differences. "
            "By toggling Word Diff ON in the header, the arena computes exact word-level diffs between Variant A and Variant B, "
            "highlighting additions in emerald green and removals in rose red. "
            "Next, to eliminate confirmation bias toward specific model names or presets, we can activate Blind Mode. "
            "Both panes immediately mask their model parameters and relabel themselves as Candidate Left and Candidate Right. "
            "Only after an engineer casts an unbiased human-in-the-loop preference vote do the hidden model identities "
            "and temperature settings reveal themselves."
        ),
    },
    {
        "id": "06",
        "title": "Hybrid Evaluation Engine & LLM-as-a-Judge",
        "time_label": "3:30 – 4:15",
        "narration": (
            "Human preference is valuable, but production prompt pipelines also require automated grading. "
            "Scrolling down to the evaluation section, clicking Evaluate and Score triggers our two-layer Hybrid Evaluation Engine. "
            "First, deterministic Python validators run strict programmatic checks—verifying exact word limits, "
            "Markdown table syntax, step sequencing, or valid JSON parsing—rendering crisp pass or fail pills for each variant. "
            "Second, our structured LLM-as-a-Judge returns a Pydantic JudgeScorecard with one-to-ten scores, "
            "the official Constraint Adherence Winner badge, key differentiating factors, and an engineering critique "
            "recommending which variant is safest for production deployment."
        ),
    },
    {
        "id": "07",
        "title": "3-Case Batch Regression Suite",
        "time_label": "4:15 – 4:50",
        "narration": (
            "Validating a prompt on a single example is rarely enough before shipping to customers. "
            "Opening the Batch Suite modal reveals our automated three-case regression runner. "
            "With one click on Run 3-Case Suite, the arena sequentially streams and evaluates Variant A against Variant B "
            "across Customer Support Escalation, Senior Code Review, and Content Repurposing test cases. "
            "As cases complete, the aggregate benchmark bar calculates each variant's overall win rate percentage "
            "alongside average Time to First Token, ensuring your prompt edits never introduce silent regressions."
        ),
    },
    {
        "id": "08",
        "title": "Run History, JSON Export & Closing Recap",
        "time_label": "4:50 – 5:20",
        "narration": (
            "Finally, every completed run is persisted automatically inside the slide-over History drawer. "
            "You can inspect past matchups, reload any historical configuration back into the workbench with one click, "
            "or export the entire benchmark log as a structured JSON artifact for team reviews and CI reporting. "
            "With multiplexed SSE streaming, deterministic constraint checks, structured LLM judging, and real-time cost telemetry, "
            "the AI Prompt and Style Mixer Arena turns prompt engineering from guesswork into a measurable engineering discipline. "
            "Thanks for watching."
        ),
    },
]


# ==============================================================================
# Server Management & Health Checks
# ==============================================================================


def is_url_reachable(url: str, timeout: float = 2.0) -> bool:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 400
    except Exception:
        return False


def get_backend_health() -> Dict[str, Any]:
    try:
        with urllib.request.urlopen(f"{BACKEND_URL}/api/health", timeout=3.0) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return {}


def ensure_servers_running() -> List[subprocess.Popen]:
    """Starts FastAPI backend and Vite frontend if they are not already reachable."""
    started_procs: List[subprocess.Popen] = []

    if not is_url_reachable(f"{BACKEND_URL}/api/health"):
        print("[Server] Starting FastAPI backend on http://127.0.0.1:8000 ...")
        python_exe = str(BACKEND_DIR / "venv" / "Scripts" / "python.exe")
        if not Path(python_exe).exists():
            python_exe = sys.executable

        backend_proc = subprocess.Popen(
            [python_exe, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"],
            cwd=str(BACKEND_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        started_procs.append(backend_proc)

        for _ in range(30):
            if is_url_reachable(f"{BACKEND_URL}/api/health"):
                print("[Server] FastAPI backend is ready.")
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("Timed out waiting for FastAPI backend on http://127.0.0.1:8000")
    else:
        print("[Server] FastAPI backend already running at http://127.0.0.1:8000.")

    if not is_url_reachable(FRONTEND_URL):
        print("[Server] Starting Vite frontend on http://localhost:5173 ...")
        npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
        frontend_proc = subprocess.Popen(
            [npm_cmd, "run", "dev", "--", "--port", "5173"],
            cwd=str(FRONTEND_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        started_procs.append(frontend_proc)

        for _ in range(40):
            if is_url_reachable(FRONTEND_URL):
                print("[Server] Vite frontend is ready.")
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("Timed out waiting for Vite frontend on http://localhost:5173")
    else:
        print("[Server] Vite frontend already running at http://localhost:5173.")

    return started_procs


# ==============================================================================
# Step 1: Generate TTS Audio Clips & Compute Exact Chapter Timing
# ==============================================================================


async def synthesize_all_chapters() -> List[Dict[str, Any]]:
    """Synthesizes edge-tts audio for each chapter and computes exact durations."""
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    chapter_plans: List[Dict[str, Any]] = []

    print(f"[TTS] Generating {len(CHAPTERS)} neural narration clips ({TTS_VOICE})...")
    for ch in CHAPTERS:
        mp3_path = WORK_DIR / f"chapter_{ch['id']}.mp3"
        if not mp3_path.exists():
            communicate = edge_tts.Communicate(ch["narration"], TTS_VOICE, rate=TTS_RATE)
            await communicate.save(str(mp3_path))

        clip = AudioFileClip(str(mp3_path))
        audio_dur = float(clip.duration)
        clip.close()

        # Give each chapter at least 1.2s visual breathing margin after narration finishes
        target_dur = audio_dur + 1.2
        chapter_plans.append({
            **ch,
            "audio_path": mp3_path,
            "audio_duration": audio_dur,
            "target_duration": target_dur,
        })
        print(f"  - Chapter {ch['id']} ({ch['title']}): audio={audio_dur:.2f}s -> slot={target_dur:.2f}s")

    total_slot = sum(c["target_duration"] for c in chapter_plans)
    if total_slot < MIN_TOTAL_DURATION_SEC:
        extra_per_ch = (MIN_TOTAL_DURATION_SEC - total_slot) / len(chapter_plans)
        for c in chapter_plans:
            c["target_duration"] += extra_per_ch
        total_slot = sum(c["target_duration"] for c in chapter_plans)

    print(f"[TTS] Total planned video duration: {total_slot:.2f}s ({total_slot / 60.0:.2f} min)")
    return chapter_plans


# ==============================================================================
# Browser Visual Helpers (Animated Cursor + Chapter Overlay + Smooth Scroll)
# ==============================================================================


OVERLAY_INIT_JS = """
(() => {
  if (document.getElementById('demo-overlay-root')) return;

  const root = document.createElement('div');
  root.id = 'demo-overlay-root';
  root.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:999999;font-family:Inter,system-ui,sans-serif;';

  // Animated Glowing Cursor
  const cursor = document.createElement('div');
  cursor.id = 'demo-cursor';
  cursor.style.cssText = `
    position: fixed;
    left: 960px;
    top: 540px;
    width: 24px;
    height: 24px;
    margin-left: -12px;
    margin-top: -12px;
    border-radius: 9999px;
    border: 2px solid #38BDF8;
    background: rgba(56, 189, 248, 0.18);
    box-shadow: 0 0 18px rgba(56, 189, 248, 0.75);
    transition: left 0.45s cubic-bezier(0.22, 1, 0.36, 1), top 0.45s cubic-bezier(0.22, 1, 0.36, 1), transform 0.15s ease;
    z-index: 1000001;
  `;

  // Click Ripple Ring
  const ripple = document.createElement('div');
  ripple.id = 'demo-ripple';
  ripple.style.cssText = `
    position: fixed;
    left: 960px;
    top: 540px;
    width: 46px;
    height: 46px;
    margin-left: -23px;
    margin-top: -23px;
    border-radius: 9999px;
    border: 2px solid #F59E0B;
    opacity: 0;
    transform: scale(0.4);
    transition: transform 0.45s ease-out, opacity 0.45s ease-out;
    z-index: 1000000;
  `;

  // Subtle Bottom-Left Chapter Title Overlay
  const banner = document.createElement('div');
  banner.id = 'demo-chapter-banner';
  banner.style.cssText = `
    position: fixed;
    left: 28px;
    bottom: 26px;
    background: rgba(13, 17, 28, 0.90);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-left: 4px solid #38BDF8;
    border-radius: 14px;
    padding: 12px 18px;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.65);
    color: #F8FAFC;
    min-width: 310px;
    max-width: 480px;
    transition: opacity 0.35s ease, transform 0.35s ease;
  `;
  banner.innerHTML = `
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:4px;">
      <span id="demo-ch-badge" style="font-family:'JetBrains Mono',monospace;font-size:10px;font-weight:700;letter-spacing:0.08em;color:#38BDF8;background:rgba(56,189,248,0.12);padding:2px 8px;border-radius:9999px;border:1px solid rgba(56,189,248,0.3);">CHAPTER 01 / 08</span>
      <span id="demo-ch-time" style="font-family:'JetBrains Mono',monospace;font-size:10px;color:#94A3B8;">0:00 – 0:40</span>
    </div>
    <div id="demo-ch-title" style="font-size:14px;font-weight:700;color:#FFFFFF;letter-spacing:-0.01em;">Initializing Arena...</div>
  `;

  root.appendChild(ripple);
  root.appendChild(cursor);
  root.appendChild(banner);
  document.body.appendChild(root);
})();
"""


async def ensure_overlay(page: Page) -> None:
    await page.evaluate(OVERLAY_INIT_JS)


async def set_chapter_banner(page: Page, ch_id: str, title: str, time_label: str) -> None:
    await ensure_overlay(page)
    await page.evaluate(
        """([chId, title, timeLabel]) => {
            const badge = document.getElementById('demo-ch-badge');
            const tm = document.getElementById('demo-ch-time');
            const ttl = document.getElementById('demo-ch-title');
            if (badge) badge.textContent = `CHAPTER ${chId} / 08`;
            if (tm) tm.textContent = timeLabel;
            if (ttl) ttl.textContent = title;
        }""",
        [ch_id, title, time_label],
    )


async def smooth_hover_locator(page: Page, locator, duration_ms: int = 550) -> Tuple[float, float]:
    """Smoothly glides the visual cursor and Playwright mouse to the target locator."""
    await locator.scroll_into_view_if_needed()
    await page.wait_for_timeout(180)
    box = await locator.bounding_box()
    if not box:
        return (960.0, 540.0)
    x = box["x"] + box["width"] / 2.0
    y = box["y"] + box["height"] / 2.0

    await page.evaluate(
        """([x, y]) => {
            const c = document.getElementById('demo-cursor');
            if (c) {
                c.style.left = x + 'px';
                c.style.top = y + 'px';
            }
        }""",
        [x, y],
    )
    await page.mouse.move(x, y, steps=18)
    await page.wait_for_timeout(duration_ms)
    return (x, y)


async def smooth_click_locator(page: Page, locator, pause_after_ms: int = 600) -> None:
    """Glides cursor to locator, plays visual click ripple, clicks, and waits."""
    x, y = await smooth_hover_locator(page, locator, duration_ms=420)
    await page.evaluate(
        """([x, y]) => {
            const c = document.getElementById('demo-cursor');
            const r = document.getElementById('demo-ripple');
            if (c) {
                c.style.transform = 'scale(0.75)';
                setTimeout(() => { c.style.transform = 'scale(1)'; }, 180);
            }
            if (r) {
                r.style.transition = 'none';
                r.style.left = x + 'px';
                r.style.top = y + 'px';
                r.style.opacity = '0.9';
                r.style.transform = 'scale(0.4)';
                void r.offsetWidth;
                r.style.transition = 'transform 0.45s ease-out, opacity 0.45s ease-out';
                r.style.opacity = '0';
                r.style.transform = 'scale(1.6)';
            }
        }""",
        [x, y],
    )
    await locator.click()
    await page.wait_for_timeout(pause_after_ms)


async def smooth_scroll_to(page: Page, y_pos: int, pause_ms: int = 700) -> None:
    await page.evaluate(
        """(yPos) => { window.scrollTo({ top: yPos, behavior: 'smooth' }); }""",
        y_pos,
    )
    await page.wait_for_timeout(pause_ms)


async def pad_chapter_time(page: Page, ch_start_wall: float, target_duration: float) -> None:
    """Waits cleanly until the chapter's exact target duration is reached."""
    elapsed = time.perf_counter() - ch_start_wall
    remaining = target_duration - elapsed
    if remaining > 0.05:
        await page.wait_for_timeout(int(remaining * 1000))


# ==============================================================================
# 8 Synchronized Chapter Playwright Choreographies
# ==============================================================================


async def run_chapter_01(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])
    await smooth_scroll_to(page, 0, pause_ms=600)
    await page.wait_for_timeout(2000)

    # Hover header badges sequentially
    header_targets = [
        page.get_by_text("Official Google GenAI SDK", exact=True).first,
        page.get_by_role("button", name="Word Diff").first,
        page.get_by_role("button", name="Blind Mode").first,
        page.get_by_role("button", name="Batch Suite").first,
        page.get_by_role("button", name="History").first,
    ]
    for loc in header_targets:
        await smooth_hover_locator(page, loc, duration_ms=1400)

    # Pan smoothly over the preset bar and workbench overview
    await smooth_hover_locator(page, page.locator("h3", has_text="Battle Presets").first, duration_ms=1600)
    await smooth_hover_locator(page, page.get_by_text("Shared Input Prompt / Context").first, duration_ms=1600)
    await pad_chapter_time(page, ch_start, plan["target_duration"])


async def run_chapter_02(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])
    await smooth_scroll_to(page, 0, pause_ms=500)

    # Click through all three battle preset cards
    await smooth_click_locator(page, page.get_by_text("Customer Support Escalation").first, pause_after_ms=3200)
    await smooth_click_locator(page, page.get_by_text("Content Repurposer").first, pause_after_ms=3200)
    await smooth_click_locator(page, page.get_by_text("Senior Code Reviewer").first, pause_after_ms=3200)

    # Demonstrate Save Current as Preset modal
    await smooth_click_locator(page, page.get_by_role("button", name="Save Current as Preset"), pause_after_ms=1200)
    title_input = page.get_by_placeholder("e.g., Enterprise SQL Optimizer")
    await smooth_hover_locator(page, title_input, duration_ms=500)
    await title_input.type("AppSec SQLi & O(n²) Audit", delay=45)

    desc_input = page.get_by_placeholder("Brief summary of the two competing prompt strategies...")
    await smooth_hover_locator(page, desc_input, duration_ms=500)
    await desc_input.type("Socratic mentorship vs structured CVSS security audit table.", delay=35)

    await smooth_click_locator(page, page.get_by_role("button", name="Save Preset"), pause_after_ms=2200)

    # Switch back to built-in Senior Code Reviewer so Chapter 3 & 4 show Variant A (Steps) vs Variant B (Table)
    await smooth_click_locator(page, page.get_by_text("Senior Code Reviewer").first, pause_after_ms=1200)
    await pad_chapter_time(page, ch_start, plan["target_duration"])


async def run_chapter_03(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])
    await smooth_scroll_to(page, 380, pause_ms=700)

    # Highlight Variant A controls
    await smooth_hover_locator(page, page.locator("span", has_text="Variant A").first, duration_ms=1500)
    selects = page.locator("select")
    # Variant A Target Model select (index 0)
    await smooth_hover_locator(page, selects.nth(0), duration_ms=1800)
    # Inspect options briefly by switching to gemini-3.8-flash then back or keeping 3.5-flash-lite
    await selects.nth(0).select_option("gemini-3.8-flash")
    await page.wait_for_timeout(1200)
    await selects.nth(0).select_option("gemini-3.5-flash-lite")
    await page.wait_for_timeout(1000)

    # Variant A Persona, Tone, Format, Word Limit, Temperature
    await smooth_hover_locator(page, page.locator("textarea").nth(1), duration_ms=1400)
    await smooth_hover_locator(page, selects.nth(1), duration_ms=1400)
    await smooth_hover_locator(page, page.locator("input[type='number']").first, duration_ms=1200)
    await smooth_hover_locator(page, page.locator("input[type='range']").first, duration_ms=1200)

    # Variant B controls (Amber)
    await smooth_hover_locator(page, page.locator("span", has_text="Variant B").first, duration_ms=1400)
    await smooth_hover_locator(page, selects.nth(2), duration_ms=1400)
    await smooth_hover_locator(page, selects.nth(3), duration_ms=1400)
    await smooth_hover_locator(page, page.locator("input[type='range']").nth(1), duration_ms=1200)

    # Copy Compiled System Prompt toast demonstration
    copy_btn = page.get_by_role("button", name="Copy Prompt").first
    await smooth_click_locator(page, copy_btn, pause_after_ms=2200)

    await pad_chapter_time(page, ch_start, plan["target_duration"])


async def run_chapter_04(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])
    await smooth_scroll_to(page, 260, pause_ms=600)

    # Click Run Arena Stream
    run_btn = page.get_by_role("button", name="Run Arena Stream")
    await smooth_click_locator(page, run_btn, pause_after_ms=700)

    # Scroll cleanly down to frame both StreamPane windows and their telemetry bars
    await smooth_scroll_to(page, 780, pause_ms=1200)

    # Wait until streaming completes on BOTH variants and telemetry metrics populate
    try:
        await page.locator("text=/ 1k").nth(1).wait_for(state="visible", timeout=25000)
    except Exception:
        await page.wait_for_timeout(3000)

    # Hover telemetry bar metrics across Variant A and Variant B
    await smooth_hover_locator(page, page.locator("text=TTFT").first, duration_ms=2000)
    await smooth_hover_locator(page, page.locator("text=tok/s").first, duration_ms=2000)
    await smooth_hover_locator(page, page.locator("text=/ 1k").first, duration_ms=2000)
    await smooth_hover_locator(page, page.locator("text=/ 1k").nth(1), duration_ms=2000)

    await pad_chapter_time(page, ch_start, plan["target_duration"])


async def run_chapter_05(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])
    await smooth_scroll_to(page, 720, pause_ms=600)

    # Toggle Word Diff ON
    diff_btn = page.get_by_role("button", name="Word Diff")
    await smooth_click_locator(page, diff_btn, pause_after_ms=4000)

    # Hover inside the diff panes so viewer sees emerald additions / rose removals
    diff_add = page.locator("span.bg-emerald-500\\/20").first
    if await diff_add.count() > 0:
        await smooth_hover_locator(page, diff_add, duration_ms=2200)
    diff_rem = page.locator("span.bg-rose-500\\/20").first
    if await diff_rem.count() > 0:
        await smooth_hover_locator(page, diff_rem, duration_ms=2200)

    # Toggle Word Diff OFF so Markdown tables/steps look clean for Blind Mode
    await smooth_click_locator(page, diff_btn, pause_after_ms=1500)

    # Toggle Blind Mode ON
    blind_btn = page.get_by_role("button", name="Blind Mode")
    await smooth_click_locator(page, blind_btn, pause_after_ms=3000)

    # Scroll down slightly to show masked Candidate Left / Candidate Right + Voting Bar
    await smooth_scroll_to(page, 1080, pause_ms=1200)
    await smooth_hover_locator(page, page.get_by_text("Candidate Left").first, duration_ms=1800)
    await smooth_hover_locator(page, page.get_by_text("Candidate Right").first, duration_ms=1800)

    # Cast Human-in-the-Loop Blind Vote
    vote_left = page.get_by_role("button", name="Vote Candidate Left")
    await smooth_click_locator(page, vote_left, pause_after_ms=2500)

    # Turn Blind Mode OFF cleanly after reveal
    await smooth_click_locator(page, blind_btn, pause_after_ms=1000)
    await pad_chapter_time(page, ch_start, plan["target_duration"])


async def run_chapter_06(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])
    await smooth_scroll_to(page, 1280, pause_ms=800)

    # Trigger Evaluate & Score explicitly
    eval_btn = page.get_by_role("button", name="Evaluate & Score")
    if await eval_btn.count() > 0:
        await smooth_click_locator(page, eval_btn, pause_after_ms=2500)

    # Scroll down to frame Hybrid Judge Evaluation Scorecard completely
    await smooth_scroll_to(page, 1480, pause_ms=1000)

    # Hover scorecard header, deterministic checks, reasoning, and recommendation
    await smooth_hover_locator(page, page.get_by_text("Hybrid Judge Evaluation Scorecard").first, duration_ms=2200)
    await smooth_hover_locator(page, page.get_by_text("Variant A Constraint Checks").first, duration_ms=2400)
    await smooth_hover_locator(page, page.get_by_text("Variant B Constraint Checks").first, duration_ms=2400)
    await smooth_hover_locator(page, page.get_by_text("Judge Reasoning").first, duration_ms=2200)
    await smooth_hover_locator(page, page.get_by_text("Engineering Recommendation").first, duration_ms=2400)

    await pad_chapter_time(page, ch_start, plan["target_duration"])


async def run_chapter_07(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])

    # Open Batch Suite modal from sticky header
    batch_btn = page.get_by_role("button", name="Batch Suite")
    await smooth_click_locator(page, batch_btn, pause_after_ms=1200)

    # Click Run 3-Case Suite
    run_suite_btn = page.get_by_role("button", name="Run 3-Case Suite")
    await smooth_click_locator(page, run_suite_btn, pause_after_ms=1000)

    # Wait for all 3 cases to finish
    try:
        await page.locator("text=3 / 3 Completed").wait_for(state="visible", timeout=40000)
    except Exception:
        await page.wait_for_timeout(4000)

    # Hover aggregate win rate bar and average TTFT metrics
    await smooth_hover_locator(page, page.get_by_text("Aggregate Regression Benchmark").first, duration_ms=2400)
    await smooth_hover_locator(page, page.get_by_text("Avg Variant A TTFT").first, duration_ms=1800)
    await smooth_hover_locator(page, page.get_by_text("Avg Variant B TTFT").first, duration_ms=1800)
    await smooth_hover_locator(page, page.get_by_role("button", name="Export Run Report (.json)").first, duration_ms=1600)

    await pad_chapter_time(page, ch_start, plan["target_duration"])
    await smooth_click_locator(page, page.get_by_role("button", name="Close").first, pause_after_ms=600)


async def run_chapter_08(page: Page, plan: Dict[str, Any]) -> None:
    ch_start = time.perf_counter()
    await set_chapter_banner(page, plan["id"], plan["title"], plan["time_label"])

    # Open History Drawer
    history_btn = page.get_by_role("button", name="History")
    await smooth_click_locator(page, history_btn, pause_after_ms=1800)

    # Hover over saved matches and Export History button
    await smooth_hover_locator(page, page.get_by_text("Benchmark History").first, duration_ms=2000)
    export_hist_btn = page.locator("button[title='Export History (.json)']").first
    if await export_hist_btn.count() > 0:
        await smooth_hover_locator(page, export_hist_btn, duration_ms=2000)

    load_btn = page.get_by_role("button", name="Load Into Workbench").first
    if await load_btn.count() > 0:
        await smooth_hover_locator(page, load_btn, duration_ms=2200)

    # Wait remaining narration inside History drawer before clean closing shot
    elapsed = time.perf_counter() - ch_start
    if plan["target_duration"] - elapsed > 5.0:
        await page.wait_for_timeout(int((plan["target_duration"] - elapsed - 4.0) * 1000))

    # Close drawer cleanly via backdrop click for full obsidian dashboard closing shot
    await page.mouse.click(200, 500)
    await page.wait_for_timeout(500)
    await smooth_scroll_to(page, 0, pause_ms=800)
    await pad_chapter_time(page, ch_start, plan["target_duration"])


# ==============================================================================
# Step 2: Record Synchronized Walkthrough via Playwright
# ==============================================================================


async def record_browser_walkthrough(
    chapter_plans: List[Dict[str, Any]],
    has_api_key: bool,
) -> Tuple[Path, List[Tuple[float, float]], float]:
    """Records a continuous 1920x1080 Playwright session across all 8 chapters.

    Returns (webm_path, chapter_intervals_relative_to_ch1_start) and trimmed_offset.
    """
    video_tmp_dir = WORK_DIR / "raw_video"
    if video_tmp_dir.exists():
        shutil.rmtree(video_tmp_dir)
    video_tmp_dir.mkdir(parents=True, exist_ok=True)

    chapter_handlers = [
        run_chapter_01,
        run_chapter_02,
        run_chapter_03,
        run_chapter_04,
        run_chapter_05,
        run_chapter_06,
        run_chapter_07,
        run_chapter_08,
    ]

    chapter_timings: List[Tuple[float, float]] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context_start_wall = time.perf_counter()
        context = await browser.new_context(
            viewport=VIEWPORT,
            record_video_dir=str(video_tmp_dir),
            record_video_size=VIEWPORT,
        )
        page = await context.new_page()
        await page.goto(FRONTEND_URL, wait_until="networkidle")
        await page.wait_for_timeout(800)

        # Fresh browser context starts with clean localStorage; enable Mock Mode if no server key
        if not has_api_key:
            print("[Browser] No server GEMINI_API_KEY detected -> enabling Offline Simulation Mode.")
            settings_btn = page.locator("button[title='API Key & Offline Simulation Settings']")
            await settings_btn.click()
            await page.wait_for_timeout(300)
            mock_checkbox = page.locator("input[type='checkbox']").first
            if not await mock_checkbox.is_checked():
                await mock_checkbox.check()
            await page.get_by_role("button", name="Save Settings").click()
            await page.wait_for_timeout(400)

        await ensure_overlay(page)
        preroll_end = time.perf_counter() - context_start_wall

        for idx, plan in enumerate(chapter_plans):
            ch_t0 = (time.perf_counter() - context_start_wall) - preroll_end
            print(f"[Browser] Recording Chapter {plan['id']}: {plan['title']} (target={plan['target_duration']:.2f}s)...")
            await chapter_handlers[idx](page, plan)
            ch_t1 = (time.perf_counter() - context_start_wall) - preroll_end
            chapter_timings.append((ch_t0, ch_t1))
            print(f"[Browser] Chapter {plan['id']} recorded: {ch_t0:.2f}s -> {ch_t1:.2f}s (len={ch_t1 - ch_t0:.2f}s)")

        # Hold final frame briefly to ensure clean buffer flush
        await page.wait_for_timeout(800)
        video_obj = page.video
        await context.close()
        await browser.close()

        raw_webm = Path(await video_obj.path())
        return raw_webm, chapter_timings, preroll_end


# ==============================================================================
# Step 3: Composite Final Mastered 1080p MP4 with MoviePy
# ==============================================================================


def master_final_mp4(
    raw_webm: Path,
    preroll_offset: float,
    chapter_plans: List[Dict[str, Any]],
    chapter_timings: List[Tuple[float, float]],
) -> None:
    """Trims preroll, aligns chapter audio tracks to exact video timestamps, and exports 1080p MP4."""
    print("[Master] Loading raw browser capture:", raw_webm)
    full_clip = VideoFileClip(str(raw_webm))

    total_recorded_end = chapter_timings[-1][1]
    clip_start = min(preroll_offset, max(0.0, full_clip.duration - 1.0))
    clip_end = min(full_clip.duration, clip_start + total_recorded_end)

    trimmed_video = full_clip.subclipped(clip_start, clip_end)

    audio_clips: List[AudioFileClip] = []
    for plan, (ch_start, _ch_end) in zip(chapter_plans, chapter_timings):
        a_clip = AudioFileClip(str(plan["audio_path"])).with_start(ch_start)
        audio_clips.append(a_clip)

    composite_audio = CompositeAudioClip(audio_clips)
    final_video = trimmed_video.with_audio(composite_audio)

    print(f"[Master] Exporting mastered 1080p MP4 to {OUTPUT_MP4} (duration={final_video.duration:.2f}s)...")
    final_video.write_videofile(
        str(OUTPUT_MP4),
        fps=30,
        codec="libx264",
        audio_codec="aac",
        audio_bitrate="192k",
        preset="medium",
        threads=4,
        logger="bar",
    )

    # Clean up handles
    final_video.close()
    composite_audio.close()
    for a in audio_clips:
        a.close()
    trimmed_video.close()
    full_clip.close()


# ==============================================================================
# Step 4: Verification with ffprobe / MoviePy
# ==============================================================================


def verify_mastered_mp4(mp4_path: Path) -> None:
    if not mp4_path.exists():
        raise FileNotFoundError(f"Expected output MP4 not found: {mp4_path}")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    probe_cmd = [ffmpeg_exe, "-i", str(mp4_path)]
    probe_res = subprocess.run(probe_cmd, capture_output=True, text=True)
    probe_output = probe_res.stderr or probe_res.stdout

    clip = VideoFileClip(str(mp4_path))
    duration = float(clip.duration)
    size = clip.size
    has_audio = clip.audio is not None
    clip.close()

    print("\n" + "=" * 70)
    print("FINAL DEMO VIDEO VERIFICATION")
    print("=" * 70)
    print(f"File:        {mp4_path}")
    print(f"File Size:   {mp4_path.stat().st_size / (1024 * 1024):.2f} MB")
    print(f"Resolution:  {size[0]}x{size[1]}")
    print(f"Duration:    {duration:.2f} seconds ({duration / 60.0:.2f} minutes)")
    print(f"Has Audio:   {has_audio}")
    print("Stream Info (ffmpeg):")
    for line in probe_output.splitlines():
        if "Stream #" in line or "Duration:" in line:
            print("  " + line.strip())
    print("=" * 70)

    assert size[0] == 1920 and size[1] == 1080, f"Expected 1920x1080, got {size}"
    assert has_audio, "Output MP4 is missing an audio stream!"
    assert duration >= 300.0, f"Output MP4 duration {duration:.2f}s is below 300.0s (5 minutes)!"
    print("[Verify] SUCCESS: 1080p MP4 contains video + audio streams and exceeds 300s.")


# ==============================================================================
# Main Entrypoint
# ==============================================================================


async def async_main() -> None:
    started_procs: List[subprocess.Popen] = []
    try:
        started_procs = ensure_servers_running()
        health = get_backend_health()
        has_api_key = bool(health.get("has_api_key", False))
        print(f"[Health] Backend healthy={health.get('status')}, has_api_key={has_api_key}")

        chapter_plans = await synthesize_all_chapters()
        raw_webm, chapter_timings, preroll_offset = await record_browser_walkthrough(
            chapter_plans, has_api_key=has_api_key
        )
        master_final_mp4(raw_webm, preroll_offset, chapter_plans, chapter_timings)
        verify_mastered_mp4(OUTPUT_MP4)
    finally:
        for proc in started_procs:
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                else:
                    proc.terminate()
                    proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


if __name__ == "__main__":
    asyncio.run(async_main())
