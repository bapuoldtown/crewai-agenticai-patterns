"""
═══════════════════════════════════════════════════════════
PATTERN 2: ROUTING
═══════════════════════════════════════════════════════════

                ┌──────────────────┐
                │   ROUTER AGENT   │
                │  (classifies)    │
                └────────┬─────────┘
             ┌───────────┼───────────┐
             ▼           ▼           ▼
        ┌────────┐  ┌────────┐  ┌────────┐
        │Security│  │  Perf  │  │  Bug   │
        └────────┘  └────────┘  └────────┘

WHAT:  Classify input → Route to the RIGHT specialist.
WHEN:  Different request types need different expertise.
KEY:   Router is FAST (just classifies). Specialist is DEEP (solves it).

USE CASE: Smart Support Ticket Router
  Ticket → Classify (security/perf/bug/infra) → Route → Specialist handles

RUN:  uv run python patterns/02_routing.py
═══════════════════════════════════════════════════════════
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.llm_config import llm
from crewai import Agent, Task, Crew
from pydantic import BaseModel, Field
from enum import Enum


# ─── Router Output ───

class Category(str, Enum):
    SECURITY = "security"
    PERFORMANCE = "performance"
    BUG = "bug"
    INFRASTRUCTURE = "infrastructure"

class RoutingDecision(BaseModel):
    category: Category
    confidence: float = Field(ge=0, le=1)
    priority: str = Field(description="P1/P2/P3/P4")
    reasoning: str = Field(description="One short sentence why", max_length=200)


# ─── Router Agent (lightweight, fast) ───

router = Agent(
    role="Ticket Router",
    goal="Classify support tickets FAST into the right category",
    backstory="""Expert triage engineer. Rules:
    - SECURITY: vulnerabilities, breaches, data leaks, CVEs, unauthorized access
    - PERFORMANCE: slow responses, timeouts, high CPU/memory, latency
    - BUG: errors, crashes, wrong output, regressions, duplicates
    - INFRASTRUCTURE: servers down, DNS, certs, networking, scaling""",
    llm=llm,
)


# ─── Specialist Agents (deep expertise) ───

security_agent = Agent(
    role="Security Incident Responder",
    goal="Contain and remediate security incidents",
    backstory="CISSP certified. Process: assess blast radius → contain → root cause → fix → prevent.",
    llm=llm,
)

perf_agent = Agent(
    role="Performance Engineer",
    goal="Find and fix performance bottlenecks",
    backstory="APM expert. Thinks in P50/P95/P99. Identifies: app vs DB vs network vs infra layer.",
    llm=llm,
)

bug_agent = Agent(
    role="Senior Debugger",
    goal="Reproduce, diagnose, and fix bugs",
    backstory="10+ years production debugging. Process: reproduce → isolate → root cause → fix → regression test.",
    llm=llm,
)

infra_agent = Agent(
    role="Infrastructure Engineer",
    goal="Resolve infrastructure failures",
    backstory="AWS SA + CKA certified. Checks: service health → recent changes → resources → failover.",
    llm=llm,
)

SPECIALISTS = {
    Category.SECURITY: security_agent,
    Category.PERFORMANCE: perf_agent,
    Category.BUG: bug_agent,
    Category.INFRASTRUCTURE: infra_agent,
}


# ═══════════════════════════════════════════
# ROUTING FUNCTION: Classify → Handle
# ═══════════════════════════════════════════

def classify_from_text(text: str) -> Category:
    """Fallback: extract category from raw LLM text when JSON parsing fails."""
    t = text.lower()
    if "security" in t: return Category.SECURITY
    if "performance" in t: return Category.PERFORMANCE
    if "infrastructure" in t: return Category.INFRASTRUCTURE
    return Category.BUG


def route_ticket(ticket: str, ticket_id: int):
    print(f"\n{'━' * 60}")
    print(f"📩 TICKET #{ticket_id}")
    print(f"{'━' * 60}")
    print(f"  {ticket[:120]}...\n")

    # Phase 1: CLASSIFY (fast)
    route_task = Task(
        description=f"""Classify this ticket into exactly ONE category.
Respond with ONLY this JSON, nothing else:
{{"category": "security or performance or bug or infrastructure", "confidence": 0.9, "priority": "P1", "reasoning": "short reason"}}

Ticket:
{ticket}""",
        expected_output='JSON with category, confidence, priority, reasoning',
        agent=router,
        output_pydantic=RoutingDecision,
    )

    try:
        route_crew = Crew(agents=[router], tasks=[route_task], verbose=False)
        route_result = route_crew.kickoff()
        decision = route_result.pydantic
    except Exception:
        decision = None

    if decision:
        cat = decision.category
        print(f"  🔀 ROUTED → {cat.value.upper()} (conf: {decision.confidence}, {decision.priority})")
        print(f"     Why: {decision.reasoning}")
    else:
        # Fallback: parse category from raw text
        raw = str(route_task.output) if route_task.output else str(ticket)
        cat = classify_from_text(raw)
        print(f"  🔀 ROUTED → {cat.value.upper()} (fallback — JSON parse failed)")

    # Phase 2: HANDLE (deep)
    specialist = SPECIALISTS[cat]
    handle_task = Task(
        description=f"""Handle this {cat.value} ticket:

{ticket}

Provide:
1. ASSESSMENT — What's happening, how bad?
2. IMMEDIATE ACTIONS — Steps/commands to do NOW
3. ROOT CAUSE — Most likely cause
4. FIX — Resolution steps
5. PREVENTION — Stop recurrence""",
        expected_output="Complete specialist response with assessment and fix",
        agent=specialist,
    )

    try:
        handle_crew = Crew(agents=[specialist], tasks=[handle_task], verbose=False)
        response = handle_crew.kickoff()
    except Exception as e:
        response = f"Error during handling: {e}"

    print(f"\n  🔧 {specialist.role}:")
    print(f"  {'─' * 40}")
    print(f"  {str(response)[:600]}")

    return {"id": ticket_id, "category": cat.value, "priority": decision.priority if decision else "P2"}


# ═══════════════════════════════════════════
# TEST: 4 tickets → 4 different specialists
# ═══════════════════════════════════════════

tickets = [
    # → SECURITY
    """URGENT: /api/users/{id}/profile returns other users' PII when JWT payload
    is tampered. Confirmed 3 unauthorized data accesses. IDOR vulnerability.""",

    # → PERFORMANCE
    """Checkout P99 latency jumped from 450ms to 8200ms after deploy v2.8.3.
    DB CPU at 92%. Slow query from recommendation engine averaging 4.5 seconds.""",

    # → BUG
    """Users receive 3 duplicate order confirmation emails after checkout. Started
    after v2.8.1. Email service unchanged — order-service webhook fires 3 times.""",

    # → INFRASTRUCTURE
    """Multiple us-east-1 services returning 502. ALB health checks failing 4/6 targets.
    ECS tasks running but not responding. Network throughput dropped to zero at 14:23 UTC.""",
]

print("=" * 60)
print("🔀 ROUTING PATTERN: Smart Ticket Router")
print("   Classify → Route → Specialist handles")
print("=" * 60)

results = []
for i, t in enumerate(tickets, 1):
    results.append(route_ticket(t, i))

print("\n" + "=" * 60)
print("📊 ROUTING SUMMARY")
print("=" * 60)
for r in results:
    print(f"  Ticket #{r['id']}: {r['category'].upper()} ({r['priority']})")