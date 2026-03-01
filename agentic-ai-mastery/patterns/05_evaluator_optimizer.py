"""
═══════════════════════════════════════════════════════════
PATTERN 5: EVALUATOR-OPTIMIZER
═══════════════════════════════════════════════════════════

     ┌──────────────┐
     │  GENERATOR   │ ◄──── "fix these issues" ────┐
     │  (writes)    │                               │
     └──────┬───────┘                               │
            ▼                                       │
     ┌──────────────┐                               │
     │  EVALUATOR   │── score < 8 ─────────────────►┘
     │  (scores)    │
     └──────┬───────┘
            │ score ≥ 8
            ▼
        ✅ DONE!

WHAT:  Generate → Score → Feedback → Regenerate → Loop until quality.
WHEN:  Quality is critical. First drafts aren't good enough.
KEY:   Evaluator must be STRICT but give SPECIFIC feedback.

DESIGN NOTE:
  Evaluator outputs FREE TEXT (not pydantic).
  We parse scores manually from the text.
  Local LLMs can't reliably produce List[str] in JSON.

RUN:  uv run python patterns/05_evaluator_optimizer.py
═══════════════════════════════════════════════════════════
"""

import os, sys, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.llm_config import llm
from crewai import Agent, Task, Crew


# ─── What we're documenting ───

API_SPEC = """
Endpoint: POST /api/v1/transactions/analyze
Purpose: Real-time fraud analysis for financial transactions
Auth: Bearer JWT (1h expiry) | Rate: 1000 req/min

Request:  { transaction_id, amount, currency, merchant_id, customer_id, timestamp, ip_address?, device_fingerprint? }
Response: { fraud_score (0-100), risk_level (low/med/high/critical), flags[], recommendation (approve/review/block) }
Errors:   400 (bad body), 401 (bad token), 429 (rate limited), 500 (server error)
"""


# ─── Generator ───

writer = Agent(
    role="API Documentation Writer",
    goal="Write Stripe-quality API documentation",
    backstory="""Wrote docs for Stripe, Twilio, GitHub. Great docs need: clear descriptions,
    auth guide, real curl examples, Python + JS code samples, every error explained, rate limits, edge cases.""",
    llm=llm,
)


# ─── Evaluator (outputs free text with scores) ───

evaluator = Agent(
    role="Documentation Reviewer",
    goal="Score docs strictly and give specific feedback",
    backstory="""Scoring rules:
    9-10: Stripe quality, production ready
    7-8:  Good but missing elements
    5-6:  Mediocre, missing examples
    3-4:  Poor, confuses developers
    NEVER give 9+ unless: real curl, Python AND JS examples, every error explained, rate limits, 2+ edge cases.""",
    llm=llm,
)


# ═══════════════════════════════════════════
# SCORE PARSER (extract numbers from free text)
# ═══════════════════════════════════════════

def parse_score(text: str) -> dict:
    """Extract scores from evaluator's free text response."""
    t = text.lower()

    def find_score(pattern):
        match = re.search(pattern, t)
        if match:
            try:
                val = int(match.group(1))
                return max(1, min(10, val))
            except ValueError:
                pass
        return 5  # default

    overall = find_score(r'overall[:\s]*(\d+)')
    completeness = find_score(r'completeness[:\s]*(\d+)')
    clarity = find_score(r'clarity[:\s]*(\d+)')
    examples = find_score(r'examples?[:\s]*(\d+)')

    # If no overall found, take minimum of the others
    if 'overall' not in t:
        overall = min(completeness, clarity, examples)

    return {
        "overall": overall,
        "completeness": completeness,
        "clarity": clarity,
        "examples": examples,
        "passes": overall >= THRESHOLD,
        "raw_feedback": text,
    }


# ═══════════════════════════════════════════
# THE LOOP
# ═══════════════════════════════════════════

THRESHOLD = 8
MAX_LOOPS = 3


def eval_optimize():
    prev_feedback = ""

    for i in range(1, MAX_LOOPS + 1):
        print(f"\n{'═' * 60}")
        print(f"🔄 ITERATION {i}/{MAX_LOOPS}")
        print(f"{'═' * 60}")

        # ── GENERATE ──
        fb = ""
        if prev_feedback:
            fb = f"\n\n⚠️ PREVIOUS VERSION REJECTED. Fix ALL of these:\n{prev_feedback}"

        write_task = Task(
            description=f"""Write complete API docs for:
{API_SPEC}

MUST include ALL 10 sections:
1. Overview & use case
2. Authentication guide
3. Request format (every field, validation rules)
4. Response format (every field explained)
5. curl example (complete, copy-paste ready)
6. Python example (requests library)
7. JavaScript example (fetch API)
8. Error codes (each with example response body + how to fix)
9. Rate limiting (limits, retry-after header, backoff strategy)
10. Edge cases & gotchas (at least 2)
{fb}""",
            expected_output="Complete API documentation with all 10 sections",
            agent=writer,
        )

        try:
            w_crew = Crew(agents=[writer], tasks=[write_task], verbose=False)
            docs = w_crew.kickoff()
        except Exception as e:
            print(f"  ⚠️ Generator error: {e}")
            docs = "Failed to generate docs"

        # ── EVALUATE (free text, no pydantic!) ──
        eval_task = Task(
            description=f"""Score this API documentation STRICTLY.

{docs}

Score each category 1-10:
- COMPLETENESS: X/10 (all 10 sections present?)
- CLARITY: X/10 (junior dev understands?)
- EXAMPLES: X/10 (curl + Python + JS, all runnable?)
- OVERALL: X/10 (minimum of above three)

Then list:
- MISSING: what sections are missing or incomplete
- FEEDBACK: specific improvements needed

IMPORTANT: Write scores as "OVERALL: 7" format.""",
            expected_output="Scores in X/10 format plus specific feedback",
            agent=evaluator,
        )

        try:
            e_crew = Crew(agents=[evaluator], tasks=[eval_task], verbose=False)
            eval_result = e_crew.kickoff()
            eval_text = str(eval_result)
        except Exception as e:
            print(f"  ⚠️ Evaluator error: {e}")
            eval_text = "overall: 5\nfeedback: evaluation failed"

        # ── PARSE SCORES ──
        scores = parse_score(eval_text)

        print(f"\n  📊 Overall: {scores['overall']}/10 | "
              f"Complete: {scores['completeness']}/10 | "
              f"Clarity: {scores['clarity']}/10 | "
              f"Examples: {scores['examples']}/10")

        if scores['passes']:
            print(f"\n  🎉 PASSED! {scores['overall']} >= {THRESHOLD}")
            return str(docs), scores, i

        # Extract feedback for next iteration
        prev_feedback = eval_text[-500:]  # last 500 chars likely has feedback
        print(f"  📝 Sending feedback to writer for next iteration...")

    print(f"\n  ⏱️ Max iterations ({MAX_LOOPS}) reached")
    return str(docs), scores, MAX_LOOPS


# ═══════════════════════════════════════════
# RUN
# ═══════════════════════════════════════════

print("=" * 60)
print("🔄 EVALUATOR-OPTIMIZER: API Doc Generator")
print(f"   Threshold: {THRESHOLD}/10 | Max loops: {MAX_LOOPS}")
print("   Generate → Score → Feedback → Regenerate")
print("=" * 60)

final_docs, final_scores, iters = eval_optimize()

print("\n" + "=" * 60)
print(f"📄 FINAL DOCS (after {iters} iteration{'s' if iters > 1 else ''})")
print("=" * 60)
print(final_docs[:2000])
if len(final_docs) > 2000:
    print(f"\n... [{len(final_docs)} chars total]")
print(f"\n✅ Final score: {final_scores['overall']}/10")