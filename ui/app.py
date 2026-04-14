"""
app.py — Streamlit UI for the AI Educational Content Pipeline.

Layout:
  ┌──────────────────────────────────────────────────────────┐
  │  Sidebar: Input controls                                  │
  │  Main:    Pipeline step cards (Generator / Reviewer /    │
  │           Refined output)                                 │
  └──────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import sys
import os
import json

# ── Path fix so imports resolve from project root ──────────────────────────
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from models.schemas import GeneratorInput, GeneratorOutput, ReviewerOutput, PipelineResult
from pipeline.agent_pipeline import AgentPipeline, PipelineError

# ── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="EduAgent — AI Content Pipeline",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=DM+Sans:wght@400;500;600&display=swap');

    html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
    }
    h1, h2, h3 {
        font-family: 'DM Serif Display', serif;
    }

    /* Step cards */
    .step-card {
        background: #FAFAFA;
        border: 1px solid #E8E8E8;
        border-radius: 12px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.25rem;
    }
    .step-card-title {
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #888;
        margin-bottom: 0.5rem;
    }

    /* Status badges */
    .badge {
        display: inline-block;
        padding: 0.2rem 0.7rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.04em;
    }
    .badge-pass  { background: #D1FAE5; color: #065F46; }
    .badge-fail  { background: #FEE2E2; color: #991B1B; }
    .badge-info  { background: #DBEAFE; color: #1E40AF; }
    .badge-warn  { background: #FEF3C7; color: #92400E; }

    /* Score pill */
    .score-pill {
        font-size: 2rem;
        font-weight: 700;
        color: #1C1C1C;
    }

    /* MCQ question */
    .mcq-question {
        font-weight: 600;
        margin-bottom: 0.35rem;
        color: #1C1C1C;
    }
    .mcq-option { color: #555; margin-left: 1rem; }
    .mcq-answer { color: #065F46; font-weight: 600; margin-left: 1rem; }

    /* Divider */
    hr.subtle { border: none; border-top: 1px solid #EFEFEF; margin: 1rem 0; }

    /* Sidebar polish */
    section[data-testid="stSidebar"] { background: #F7F7F7; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def badge(label: str, kind: str = "info") -> str:
    return f'<span class="badge badge-{kind}">{label}</span>'


def render_generator_output(output: GeneratorOutput, title: str = "Generated Content") -> None:
    """Render explanation + MCQs in a styled card."""
    st.markdown(f'<div class="step-card-title">{title}</div>', unsafe_allow_html=True)
    st.markdown(f"**Explanation**\n\n{output.explanation}")
    st.markdown('<hr class="subtle">', unsafe_allow_html=True)
    st.markdown("**Multiple Choice Questions**")
    for i, mcq in enumerate(output.mcqs, 1):
        st.markdown(f'<div class="mcq-question">Q{i}. {mcq.question}</div>', unsafe_allow_html=True)
        for opt in mcq.options:
            css_class = "mcq-answer" if opt == mcq.answer else "mcq-option"
            prefix = "✓" if opt == mcq.answer else "○"
            st.markdown(
                f'<div class="{css_class}">{prefix} {opt}</div>',
                unsafe_allow_html=True,
            )
        st.markdown("")

    with st.expander("Raw JSON"):
        st.json(output.model_dump())


def render_reviewer_output(review: ReviewerOutput) -> None:
    """Render the reviewer decision, feedback, and suggestions."""
    status_badge = badge("PASS", "pass") if review.status == "pass" else badge("FAIL", "fail")
    score_color = "#065F46" if review.quality_score >= 7 else "#92400E" if review.quality_score >= 5 else "#991B1B"

    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.markdown(
            f'<div class="step-card-title">Review Decision</div>'
            f'{status_badge}',
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            f'<div class="step-card-title">Quality Score</div>'
            f'<span class="score-pill" style="color:{score_color}">'
            f'{review.quality_score:.1f}<span style="font-size:1rem;color:#aaa">/10</span></span>',
            unsafe_allow_html=True,
        )
    with col3:
        st.markdown(
            f'<div class="step-card-title">Confidence</div>'
            f'<span class="score-pill">{review.confidence * 100:.0f}'
            f'<span style="font-size:1rem;color:#aaa">%</span></span>',
            unsafe_allow_html=True,
        )

    st.markdown('<hr class="subtle">', unsafe_allow_html=True)

    if review.feedback:
        st.markdown("**Feedback**")
        for item in review.feedback:
            st.markdown(f"- {item}")

    if review.improvement_suggestions:
        st.markdown("**Improvement Suggestions**")
        for item in review.improvement_suggestions:
            st.markdown(f"- {item}")

    with st.expander("Raw JSON"):
        st.json(review.model_dump())


def render_pipeline_flow(result: PipelineResult) -> None:
    """Render the three-step pipeline as sequential cards."""

    # ── Step 1: Generator ────────────────────────────────────────────────
    with st.container():
        st.markdown(
            f'<div class="step-card">'
            f'<div class="step-card-title">Step 1 · Generator</div>',
            unsafe_allow_html=True,
        )
        render_generator_output(result.initial_output, title="Initial Output")
        st.markdown("</div>", unsafe_allow_html=True)

    # ── Step 2: Reviewer ─────────────────────────────────────────────────
    with st.container():
        st.markdown('<div class="step-card">', unsafe_allow_html=True)
        st.markdown('<div class="step-card-title">Step 2 · Reviewer</div>', unsafe_allow_html=True)
        render_reviewer_output(result.review)
        st.markdown("</div>", unsafe_allow_html=True)

    # ── Step 3: Refinement (conditional) ─────────────────────────────────
    if result.refinement_triggered and result.refined_output:
        with st.container():
            st.markdown(
                f'<div class="step-card" style="border-color:#BFDBFE;">'
                f'<div class="step-card-title">Step 3 · Refined Output '
                f'{badge("REGENERATED", "info")}</div>',
                unsafe_allow_html=True,
            )
            render_generator_output(result.refined_output, title="Refined Content")
            st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.markdown(
            f'<div class="step-card" style="border-color:#D1FAE5;">'
            f'<div class="step-card-title">Step 3 · Refinement '
            f'{badge("SKIPPED — content passed review", "pass")}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


# ── Sidebar ──────────────────────────────────────────────────────────────────

def render_sidebar() -> tuple[int, str]:
    with st.sidebar:
        st.markdown("## 🎓 EduAgent")
        st.markdown(
            "Generate grade-appropriate educational content and have it automatically reviewed."
        )
        st.markdown("---")

        grade = st.selectbox(
            "Grade Level",
            options=list(range(1, 13)),
            index=4,
            format_func=lambda g: f"Grade {g}",
        )

        topic = st.text_input(
            "Topic",
            placeholder="e.g. Photosynthesis, World War II, Fractions…",
            max_chars=200,
        )

        st.markdown("---")
        st.markdown(
            "**Pipeline**\n"
            "```\n"
            "Input\n"
            "  └► Generator\n"
            "       └► Reviewer\n"
            "            └► Decision\n"
            "                 ├► [pass] Final\n"
            "                 └► [fail] Refine → Final\n"
            "```"
        )

        run = st.button("⚡ Generate Content", use_container_width=True, type="primary")

    return grade, topic, run


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    grade, topic, run = render_sidebar()

    st.title("AI Educational Content Pipeline")
    st.markdown(
        "A two-agent system that **generates** educational content, "
        "**reviews** it against a rubric, and **refines** it on failure."
    )
    st.markdown("---")

    if not run:
        st.info("👈 Set a grade and topic in the sidebar, then click **Generate Content**.")
        return

    if not topic.strip():
        st.warning("Please enter a topic before generating.")
        return

    input_data = GeneratorInput(grade=grade, topic=topic.strip())

    with st.spinner("Running pipeline… this may take 15–30 seconds."):
        try:
            pipeline = AgentPipeline()
            result = pipeline.run(input_data)
        except PipelineError as exc:
            st.error(f"Pipeline error: {exc}")
            return
        except Exception as exc:
            st.error(f"Unexpected error: {exc}")
            return

    # Summary metrics strip
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Grade", f"Grade {result.input_data.grade}")
    col2.metric("Review", result.review.status.upper())
    col3.metric("Quality Score", f"{result.review.quality_score:.1f} / 10")
    col4.metric("Refined", "Yes" if result.refinement_triggered else "No")

    st.markdown("---")

    render_pipeline_flow(result)


if __name__ == "__main__":
    main()
