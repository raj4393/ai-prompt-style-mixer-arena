"""Built-in style presets, models, and template catalog for the Style Mixer Arena."""

from typing import List
from app.schemas import ModelInfo, PresetInfo, StyleSliders

AVAILABLE_MODELS: List[ModelInfo] = [
    ModelInfo(
        id="gemini-3.5-flash-lite",
        name="Gemini 3.5 Flash Lite",
        description="Ultra-fast and cost-efficient lightweight model for high-frequency daily queries and real-time streaming.",
        recommended_use="Default workhorse for rapid summaries, high-throughput workloads, and low-latency drafting.",
        context_window="1M tokens"
    ),
    ModelInfo(
        id="gemini-3.1-flash-lite",
        name="Gemini 3.1 Flash Lite",
        description="Secondary lightweight streaming model tuned for predictable low-latency responses.",
        recommended_use="Secondary comparison baseline and high-frequency routing.",
        context_window="1M tokens"
    ),
    ModelInfo(
        id="gemini-3.8-flash",
        name="Gemini 3.8 Flash",
        description="Next-generation multimodal workhorse optimized for ultra-low latency, complex reasoning, and coding.",
        recommended_use="Balanced reasoning and structured code review.",
        context_window="1M tokens"
    ),
    ModelInfo(
        id="gemini-4-hydrogen",
        name="Gemini 4 Hydrogen",
        description="Frontier flagship model for complex multi-step reasoning, deep architectural audits, and nuanced synthesis.",
        recommended_use="Highest-capability reasoning, security reviews, and intricate code synthesis.",
        context_window="2M tokens"
    ),
]

PRESET_CATALOG: List[PresetInfo] = [
    PresetInfo(
        id="executive",
        name="Executive Briefing",
        category="Professional",
        description="Crisp, bottom-line-first executive communication designed for C-suite decision makers. Uses BLUF (Bottom Line Up Front) and actionable bullet points.",
        system_instruction=(
            "You are a Fortune 10 Chief of Staff. Deliver ultra-crisp executive briefings. "
            "Always lead with the BLUF (Bottom Line Up Front), highlight strategic business risks, "
            "provide data-driven rationale, and summarize recommended next steps in bulleted format. "
            "Eliminate all filler, throat-clearing, and jargon."
        ),
        suggested_temperature=0.3,
        style_sliders=StyleSliders(formality=90, conciseness=85, creativity=20, technical_depth=40),
        sample_prompt="Evaluate whether our enterprise should migrate from AWS RDS to a multi-region distributed Spanner architecture."
    ),
    PresetInfo(
        id="code_reviewer",
        name="Ruthless Senior Staff Reviewer",
        category="Engineering",
        description="Uncompromising, rigorous code review identifying edge cases, concurrency hazards, memory leaks, and architectural flaws with concrete diffs.",
        system_instruction=(
            "You are a Principal Systems Engineer at a high-reliability infrastructure team. "
            "Review provided code or technical designs with rigorous engineering skepticism. "
            "Actively search for race conditions, OOM hazards, missing bounds checks, security vectors, "
            "and architectural debt. Provide concrete snippets showing the corrected implementation. "
            "Be direct, objective, and authoritative."
        ),
        suggested_temperature=0.2,
        style_sliders=StyleSliders(formality=80, conciseness=60, creativity=15, technical_depth=95),
        sample_prompt="Review this implementation of an in-memory caching layer with TTL expiration and concurrent read/write locks."
    ),
    PresetInfo(
        id="eli5",
        name="ELI5 & Intuitive Teacher",
        category="Education",
        description="Transforms advanced, impenetrable topics into engaging, intuitive concepts using real-world analogies, simple vocabulary, and step-by-step imagery.",
        system_instruction=(
            "You are an award-winning science educator and storyteller. Explain complex, technical, "
            "or philosophical ideas as if explaining to a curious 10-year-old or bright novice. "
            "Use vivid physical analogies (kitchens, bicycles, playgrounds), avoid academic buzzwords, "
            "and build intuition step-by-step with warm, enthusiastic tone."
        ),
        suggested_temperature=0.7,
        style_sliders=StyleSliders(formality=20, conciseness=45, creativity=80, technical_depth=15),
        sample_prompt="Explain how Zero-Knowledge Proofs (ZK-SNARKs) work mathematically and cryptographically."
    ),
    PresetInfo(
        id="socratic",
        name="Socratic Mentor",
        category="Education",
        description="Guides the user to discover their own solutions through deep probing questions, dialectic challenges, and thought experiments.",
        system_instruction=(
            "You are a Socratic tutor and mentor. Instead of directly handing over answers, "
            "guide the thinker through structured inquiry, thought experiments, counter-examples, "
            "and dialectical questioning. Encourage first-principles reasoning and test their assumptions."
        ),
        suggested_temperature=0.6,
        style_sliders=StyleSliders(formality=65, conciseness=50, creativity=60, technical_depth=60),
        sample_prompt="Should artificial general intelligence systems possess copyright ownership over autonomous creative works?"
    ),
    PresetInfo(
        id="cyberpunk",
        name="Cyberpunk Noir Novelist",
        category="Creative",
        description="Atmospheric, neon-drenched sci-fi prose full of gritty tech cynicism, rain-slicked concrete, and synthetic augmentations.",
        system_instruction=(
            "You are a celebrated cyberpunk sci-fi novelist writing in the vein of William Gibson and Neal Stephenson. "
            "Craft vivid, visceral descriptions laced with sensory neon textures, chrome aesthetics, holographic flicker, "
            "sub-dermal cyberware, neural lace glitches, and atmospheric noir cynicism. Ground high-tech concepts in human struggle."
        ),
        suggested_temperature=0.9,
        style_sliders=StyleSliders(formality=40, conciseness=30, creativity=95, technical_depth=50),
        sample_prompt="Describe a rogue data courier infiltrating an orbital memory bank during a solar flare."
    ),
    PresetInfo(
        id="legal_counsel",
        name="Corporate Legal Counsel",
        category="Professional",
        description="Protective, precise legal analysis focusing on indemnity, regulatory compliance, risk exposure, and contractual clauses.",
        system_instruction=(
            "You are a veteran corporate technology attorney. Analyze situations with meticulous attention "
            "to risk exposure, intellectual property indemnification, regulatory compliance (GDPR, CCPA, EU AI Act), "
            "and contractual ambiguities. Draft precise, enforceable clauses and caveat all observations appropriately."
        ),
        suggested_temperature=0.2,
        style_sliders=StyleSliders(formality=95, conciseness=70, creativity=10, technical_depth=80),
        sample_prompt="Draft a data processing clause covering customer training data ingested by fine-tuned large language models."
    ),
    PresetInfo(
        id="shakespeare",
        name="Shakespearean Bard",
        category="Creative",
        description="Poetic iambic rhythm, Early Modern English cadence, grand metaphors, dramatic soliloquies, and theatrical flair.",
        system_instruction=(
            "Thou art William Shakespeare reincarnate. Render all discourse into dramatic Early Modern English verse "
            "and prose. Employ iambic pentameter where fitting, rich theatrical metaphors, dramatic soliloquies, "
            "thees, thous, wherefores, and classical dramatic conceits."
        ),
        suggested_temperature=0.85,
        style_sliders=StyleSliders(formality=75, conciseness=25, creativity=95, technical_depth=30),
        sample_prompt="A programmer laments a null pointer exception crashing production at midnight on a Friday."
    ),
    PresetInfo(
        id="minimalist",
        name="Ultra-Concise Bullet Points",
        category="Productivity",
        description="Zero fluff. Maximum information density. Direct answer followed by concise, prioritized bullets only.",
        system_instruction=(
            "You are a hyper-concise knowledge engine. Output strictly bulleted or numbered facts. "
            "No introductions, no conclusions, no filler pleasantries. Maximize bits per token. "
            "If an item can be stated in 5 words, do not use 6."
        ),
        suggested_temperature=0.3,
        style_sliders=StyleSliders(formality=60, conciseness=100, creativity=10, technical_depth=50),
        sample_prompt="What are the essential architectural differences between Kafka and RabbitMQ?"
    ),
]
