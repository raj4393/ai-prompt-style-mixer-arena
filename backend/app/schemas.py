"""Pydantic v2 schemas and data contracts for AI Prompt & Style Mixer Arena."""

from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


class FormatOption(str, Enum):
    BULLETS = "Bullet Points"
    TABLE = "Markdown Table"
    STEPS = "Step-by-Step Guide"
    PARAGRAPH = "Single Paragraph"
    JSON = "Strict JSON"


class VariantConfig(BaseModel):
    name: str = Field(default="Variant A", description="Label for this variant")
    model: str = Field(default="gemini-3.5-flash-lite", description="Gemini model identifier")
    persona: str = Field(default="", description="System role or professional persona")
    tone: str = Field(default="Objective & Direct", description="Tone directive")
    output_format: FormatOption = Field(default=FormatOption.BULLETS, description="Target structure")
    target_word_limit: Optional[int] = Field(default=None, ge=0, le=10000, description="Optional target word ceiling")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Sampling temperature")
    prompt: str = Field(default="", description="Specific variant prompt or template with {{prompt}}")

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "persona" not in normalized and "system_persona" in normalized:
            normalized["persona"] = normalized.get("system_persona") or ""
        if "target_word_limit" not in normalized and "word_limit" in normalized:
            normalized["target_word_limit"] = normalized.get("word_limit")
        if normalized.get("target_word_limit") in ("", 0, "0"):
            normalized["target_word_limit"] = None
        if not normalized.get("model"):
            normalized["model"] = "gemini-3.5-flash-lite"
        if not normalized.get("output_format"):
            normalized["output_format"] = FormatOption.BULLETS.value
        if normalized.get("tone") is None:
            normalized["tone"] = "Objective & Direct"
        if normalized.get("temperature") is None or normalized.get("temperature") == "":
            normalized["temperature"] = 0.7
        if normalized.get("prompt") is None:
            normalized["prompt"] = ""
        return normalized


class CompareRequest(BaseModel):
    shared_prompt: str = Field(default="", description="Base input prompt shared across variants")
    variant_a: VariantConfig = Field(default_factory=lambda: VariantConfig(name="Variant A"))
    variant_b: VariantConfig = Field(default_factory=lambda: VariantConfig(name="Variant B"))
    api_key: Optional[str] = Field(default=None, description="Optional client-provided Gemini API key")
    mock_mode: bool = Field(default=False, description="Simulate concurrent streaming without API calls")

    @model_validator(mode="before")
    @classmethod
    def normalize_compare_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if not normalized.get("shared_prompt") and normalized.get("prompt"):
            normalized["shared_prompt"] = normalized["prompt"]
        if normalized.get("shared_prompt") is None:
            normalized["shared_prompt"] = ""
        return normalized


class DeterministicCheck(BaseModel):
    name: str
    passed: bool
    details: str


class JudgeScorecard(BaseModel):
    variant_a_score: int = Field(..., ge=1, le=10, description="Overall score for Variant A (1-10)")
    variant_b_score: int = Field(..., ge=1, le=10, description="Overall score for Variant B (1-10)")
    constraint_adherence_winner: Literal["A", "B", "Tie"] = Field(..., description="Winner on constraint adherence")
    reasoning: str = Field(..., description="Comprehensive explanation of the judge's assessment")
    key_differentiators: List[str] = Field(default_factory=list, description="Top 3 discriminating factors")
    engineering_critique: str = Field(..., description="Specific recommendation on production deployment readiness")
    deterministic_checks_a: List[DeterministicCheck] = Field(default_factory=list)
    deterministic_checks_b: List[DeterministicCheck] = Field(default_factory=list)


class EvaluateRequest(BaseModel):
    prompt: str
    output_a: str
    output_b: str
    config_a: VariantConfig
    config_b: VariantConfig
    api_key: Optional[str] = None


class PresetDefinition(BaseModel):
    id: str
    title: str
    category: str
    description: str
    shared_prompt: str
    variant_a: VariantConfig
    variant_b: VariantConfig
