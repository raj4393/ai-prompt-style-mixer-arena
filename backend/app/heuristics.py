"""Deterministic Python heuristic validators for prompt constraint adherence."""

import json
import re
from typing import List
from app.schemas import DeterministicCheck, FormatOption, VariantConfig


def run_deterministic_checks(text: str, config: VariantConfig) -> List[DeterministicCheck]:
    """Runs deterministic code-level checks on generated text based on variant configuration."""
    checks: List[DeterministicCheck] = []
    clean_text = (text or "").strip()
    words = re.findall(r"\b\w+\b", clean_text)
    word_count = len(words)

    # 1. Target Word Limit Validator
    if config.target_word_limit is not None and config.target_word_limit > 0:
        target = config.target_word_limit
        # Allow +/- 15% tolerance or minimum 12 words tolerance
        tolerance = max(12, int(target * 0.15))
        min_allowed = max(1, target - tolerance)
        max_allowed = target + tolerance

        passed = min_allowed <= word_count <= max_allowed
        details = (
            f"Expected ~{target} words (allowed: {min_allowed}-{max_allowed}). "
            f"Actual: {word_count} words ({'+' if word_count > target else ''}{word_count - target})."
        )
        checks.append(DeterministicCheck(
            name="Target Word Limit",
            passed=passed,
            details=details
        ))

    # 2. Output Format Validator
    fmt = config.output_format

    if fmt == FormatOption.JSON:
        # Check strict JSON syntax
        # Strip potential markdown fences ```json ... ```
        json_candidate = clean_text
        if json_candidate.startswith("```"):
            json_candidate = re.sub(r"^```(?:json)?\n?", "", json_candidate)
            json_candidate = re.sub(r"\n?```$", "", json_candidate)
        json_candidate = json_candidate.strip()

        try:
            parsed = json.loads(json_candidate)
            checks.append(DeterministicCheck(
                name="Strict JSON Syntax",
                passed=True,
                details=f"Valid JSON syntax parsed successfully ({type(parsed).__name__} with {len(parsed) if isinstance(parsed, (dict, list)) else 1} items)."
            ))
        except Exception as err:
            checks.append(DeterministicCheck(
                name="Strict JSON Syntax",
                passed=False,
                details=f"Invalid JSON syntax: {str(err)[:100]}"
            ))

    elif fmt == FormatOption.TABLE:
        # Check for Markdown table structure (header divider |---| and table rows |)
        has_table_divider = bool(re.search(r"\|[-:\s]+\|[-:\s]+\|", clean_text))
        pipe_lines = [l for l in clean_text.splitlines() if l.strip().startswith("|") and l.strip().endswith("|")]

        passed = has_table_divider and len(pipe_lines) >= 3
        details = f"Table syntax detected: {len(pipe_lines)} table rows, divider: {'Valid' if has_table_divider else 'Missing'}."
        checks.append(DeterministicCheck(
            name="Markdown Table Structure",
            passed=passed,
            details=details
        ))

    elif fmt == FormatOption.STEPS:
        # Check for numbered step indicators (1., 2., Step 1, etc.)
        numbered_steps = len(re.findall(r"(?:^|\n)(?:\d+\.|\*\*Step\s+\d+[:\*]|\bStep\s+\d+[:\b])", clean_text))
        passed = numbered_steps >= 2
        details = f"Detected {numbered_steps} sequential step indicators."
        checks.append(DeterministicCheck(
            name="Step-by-Step Sequence",
            passed=passed,
            details=details
        ))

    elif fmt == FormatOption.BULLETS:
        # Check for bullet point indicators (-, *, •)
        bullet_items = len(re.findall(r"(?:^|\n)\s*[-*•]\s+", clean_text))
        passed = bullet_items >= 2
        details = f"Detected {bullet_items} bullet list items."
        checks.append(DeterministicCheck(
            name="Bullet Point Structure",
            passed=passed,
            details=details
        ))

    elif fmt == FormatOption.PARAGRAPH:
        # Check that response is a single cohesive paragraph without multiple blank-line breaks
        paragraphs = [p for p in re.split(r"\n\s*\n", clean_text) if p.strip()]
        passed = len(paragraphs) <= 1
        details = f"Found {len(paragraphs)} paragraph block(s)."
        checks.append(DeterministicCheck(
            name="Single Paragraph Constraint",
            passed=passed,
            details=details
        ))

    # 3. Tone & Persona Health Check (Basic safety & completeness)
    checks.append(DeterministicCheck(
        name="Content Completeness",
        passed=word_count >= 15,
        details=f"Generated {word_count} words across {clean_text.count(chr(10)) + 1} lines."
    ))

    return checks
