"""Stage 2: Structured LLM Question Generation (Section 5.1)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GeneratedQuestionCandidate:
    topic_slug: str
    archetype: str
    elo_bucket: int
    question_latex: str
    options_json: dict[str, str]
    correct_option: str
    expected_answer_value: str
    solution_latex: str
    shortcut_latex: str
    sympy_verification_code: str


SYSTEM_PROMPT = """You are a competitive mathematics question author.
Return ONLY a compact valid JSON object (no markdown fences, keep solutions concise, double-escape ALL LaTeX backslashes like \\\\frac and \\\\times):
- question_latex (string)
- options_json (object with keys "A", "B", "C", "D"; distractors must model common student mistakes)
- correct_option ("A" | "B" | "C" | "D")
- expected_answer_value (exact plain string printed by sympy_verification_code, e.g. "36")
- solution_latex (concise 2-4 line step-by-step derivation)
- shortcut_latex (10-second competitive exam shortcut)
- sympy_verification_code (self-contained Python/SymPy script that prints ONLY expected_answer_value)
"""


def generate_candidate(
    topic_slug: str,
    archetype: str,
    elo_bucket: int,
    attempt: int = 0,
    previous_error: str | None = None,
) -> GeneratedQuestionCandidate:
    """
    Calls OpenRouter (`qwen/qwen3-235b-a22b-2507`) or AWS Bedrock (`qwen.qwen3-235b-a22b-2507-v1:0`)
    with STRICT single-attempt execution (no multiple retries). Defaults to mock for offline dry-runs.
    """
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    if provider == "mock":
        return _mock_generate(topic_slug, archetype, elo_bucket, attempt, previous_error)

    if provider in ("openrouter", "bedrock"):
        from common.llm_router import generate_text

        retry_note = f"\nPrevious SymPy verification error to fix: {previous_error}" if previous_error else ""
        prompt = (
            f"Generate 1 competitive math MCQ.\n"
            f"Topic: {topic_slug}\n"
            f"Archetype: {archetype}\n"
            f"Target Elo difficulty: {elo_bucket}\n"
            f"Attempt index: {attempt}{retry_note}"
        )
        llm_resp = generate_text(prompt=prompt, system_prompt=SYSTEM_PROMPT, json_mode=True)
        return parse_llm_json(llm_resp.text, topic_slug, archetype, elo_bucket)

    raise ValueError(f"Unsupported LLM_PROVIDER='{provider}'. Use 'openrouter', 'bedrock', or 'mock'.")


def _mock_generate(
    topic_slug: str,
    archetype: str,
    elo_bucket: int,
    attempt: int,
    previous_error: str | None,
) -> GeneratedQuestionCandidate:
    """Deterministic verified sample generator keyed by topic & archetype."""
    if topic_slug == "percentages":
        pct = 20 + (attempt * 5)
        base = 180
        ans = int(round(base * pct / 100))
        return GeneratedQuestionCandidate(
            topic_slug=topic_slug,
            archetype=archetype,
            elo_bucket=elo_bucket,
            question_latex=rf"What is ${pct}\%$ of ${base}$?",
            options_json={
                "A": str(ans - 6),
                "B": str(ans),
                "C": str(ans + 9),
                "D": str(base // 10),
            },
            correct_option="B",
            expected_answer_value=str(ans),
            solution_latex=rf"${pct}\% \text{{ of }} {base} = \frac{{{pct}}}{{100}} \times {base} = {ans}$.",
            shortcut_latex=rf"$10\%$ of ${base}$ is ${base // 10}$, multiply by ${pct / 10:g} \to {ans}$.",
            sympy_verification_code=f"from fractions import Fraction; print(int(Fraction({pct}, 100) * {base}))",
        )

    if topic_slug == "time-work":
        a, b = 10, 15
        ans = int(a * b // (a + b))
        return GeneratedQuestionCandidate(
            topic_slug=topic_slug,
            archetype=archetype,
            elo_bucket=elo_bucket,
            question_latex=rf"$A$ finishes a task in ${a}$ days and $B$ in ${b}$ days. Working together, how many days do they take?",
            options_json={"A": "5", "B": str(ans), "C": "8", "D": "12.5"},
            correct_option="B",
            expected_answer_value=str(ans),
            solution_latex=rf"Combined rate $= \frac{{1}}{{{a}}} + \frac{{1}}{{{b}}} = \frac{{1}}{{{ans}}} \implies {ans}$ days.",
            shortcut_latex=rf"Shortcut: $\frac{{ab}}{{a+b}} = \frac{{{a}\times {b}}}{{{a+b}}} = {ans}$ days.",
            sympy_verification_code=f"from fractions import Fraction; print(int(1 / (Fraction(1,{a}) + Fraction(1,{b}))))",
        )

    # Default number-system unit digit problem
    exp = 21 + attempt * 2
    ans = pow(3, exp, 10)
    return GeneratedQuestionCandidate(
        topic_slug=topic_slug,
        archetype=archetype,
        elo_bucket=elo_bucket,
        question_latex=rf"Find the unit digit of $3^{{{exp}}}$.",
        options_json={"A": "1", "B": "3", "C": "7", "D": "9"},
        correct_option={1: "A", 3: "B", 7: "C", 9: "D"}[ans],
        expected_answer_value=str(ans),
        solution_latex=rf"Powers of $3$ cycle every $4$: $3^1=3, 3^2=9, 3^3=7, 3^4=1$. Since ${exp} \bmod 4 = {exp % 4}$, unit digit is ${ans}$.",
        shortcut_latex=rf"Use ${exp} \bmod 4 = {exp % 4} \implies {ans}$.",
        sympy_verification_code=f"print(pow(3, {exp}, 10))",
    )


def parse_llm_json(raw_json: str, topic_slug: str, archetype: str, elo_bucket: int) -> GeneratedQuestionCandidate:
    import re

    cleaned = raw_json.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
        cleaned = cleaned.strip()

    # Extract outermost JSON object if extra prose surrounded it
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    try:
        data: dict[str, Any] = json.loads(cleaned)
    except json.JSONDecodeError:
        # Repair unescaped LaTeX backslashes (e.g. \frac -> \\frac) without retrying the LLM
        repaired = re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", cleaned)
        data = json.loads(repaired, strict=False)
    return GeneratedQuestionCandidate(
        topic_slug=topic_slug,
        archetype=archetype,
        elo_bucket=elo_bucket,
        question_latex=str(data["question_latex"]),
        options_json={k: str(v) for k, v in data["options_json"].items()},
        correct_option=str(data["correct_option"]),
        expected_answer_value=str(data["expected_answer_value"]).strip(),
        solution_latex=str(data["solution_latex"]),
        shortcut_latex=str(data["shortcut_latex"]),
        sympy_verification_code=str(data["sympy_verification_code"]),
    )
