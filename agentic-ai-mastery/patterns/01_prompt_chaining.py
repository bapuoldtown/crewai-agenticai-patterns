"""
═══════════════════════════════════════════════════════════
PATTERN 1: PROMPT CHAINING
═══════════════════════════════════════════════════════════

  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
  │ PARSE    │───►│ CLASSIFY │───►│ ROOT     │───►│ WRITE    │
  │ LOGS     │    │ ERRORS   │    │ CAUSE    │    │ REPORT   │
  └──────────┘    └──────────┘    └──────────┘    └──────────┘
    output ──────► context ──────► context ──────► context

WHAT:  Sequential pipeline. Each step feeds the next.
WHEN:  Clear stages. Each stage needs different expertise.
KEY:   context=[previous_task]

USE CASE: Production Log Analysis Pipeline
  Raw logs → Parsed data → Error classification → RCA → Incident report

RUN:  uv run python patterns/01_prompt_chaining.py
═══════════════════════════════════════════════════════════
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.llm_config import llm
from crewai import Agent, Task, Crew
from pydantic import BaseModel, Field
from typing import List

# ─── Structured Output: Each step has typed output ───

class ParsedLogs(BaseModel):
    total_lines: int
    error_count: int
    warning_count: int
    critical_count: int
    services_affected: List[str] = Field(description="Services with errors")
    unique_errors: List[str] = Field(description="Distinct error messages")
    time_range: str

class ErrorClassification(BaseModel):
    primary_failure: str = Field(description="The main failure type")
    cascade_chain: List[str] = Field(description="How errors cascaded: A → B → C")
    is_cascading: bool
    trigger_event: str = Field(description="What started the cascade")

class RootCause(BaseModel):
    root_cause: str
    evidence: List[str] = Field(description="Log lines proving this")
    five_whys: List[str] = Field(description="5 Whys analysis chain")
    severity: str = Field(description="P1/P2/P3/P4")

# ─── Input Data ───

LOGS = """
2024-01-15 10:23:45 ERROR [PaymentService] Connection timeout to payment gateway (attempt 3/3) timeout=5000ms
2024-01-15 10:23:46 ERROR [PaymentService] Failed to process payment for order #12847
2024-01-15 10:24:15 ERROR [PaymentService] Connection timeout to payment gateway (attempt 3/3) timeout=5000ms
2024-01-15 10:24:16 ERROR [PaymentService] Failed to process payment for order #12848
2024-01-15 10:24:30 WARN  [PaymentService] Retry queue depth: 47 (threshold: 20)
2024-01-15 10:25:00 ERROR [AuthService] JWT token validation failed - token expired
2024-01-15 10:25:30 ERROR [PaymentService] Circuit breaker OPEN for payment-gateway (15 failures in 60s)
2024-01-15 10:25:31 ERROR [OrderService] Cannot complete order #12849 - payment service unavailable
2024-01-15 10:25:45 ERROR [OrderService] Cannot complete order #12850 - payment service unavailable
2024-01-15 10:26:00 WARN  [MonitorService] P99 latency > 5000ms for /api/checkout (current: 8234ms)
2024-01-15 10:26:30 WARN  [MonitorService] Error rate 34.2% for PaymentService (threshold: 10%)
2024-01-15 10:27:00 CRITICAL [HealthCheck] PaymentService health check FAILED - 3 consecutive failures
2024-01-15 10:27:01 INFO  [K8s] Liveness probe failed → pod restart initiated
"""

# ═══════════════════════════════════════════
# STEP 1: Parse Logs → Structured Data
# ═══════════════════════════════════════════

parser = Agent(
    role="Log Parser",
    goal="Extract structured data from raw logs — miss nothing",
    backstory="Expert log analyst. Parses any format. Never misses an error or warning.",
    llm=llm, verbose=False,
)

parse_task = Task(
    description=f"""Parse these production logs. Count ALL errors, warnings, critical entries.
List ALL affected services. List ALL unique error types. Note the time range.

{LOGS}""",
    expected_output="Structured log summary with counts, services, and error types",
    agent=parser,
    output_pydantic=ParsedLogs, #---->Parsing output to pydantic models
)

# ═══════════════════════════════════════════
# STEP 2: Classify Errors (uses Step 1 output)
# ═══════════════════════════════════════════

classifier = Agent(
    role="Error Pattern Analyst",
    goal="Identify cascading failure patterns across microservices",
    backstory="Distributed systems expert. Traces domino effects between services. Always finds the trigger.",
    llm=llm, verbose=True,
)

classify_task = Task(
    description="""Using the parsed log data from the previous step, classify the errors:
    1. What is the PRIMARY failure? (the root issue, not symptoms)
    2. Trace the CASCADE: what failed first → what it broke → what THAT broke
    3. Is this a cascading failure? (one service bringing down others)
    4. What was the TRIGGER event that started everything?""",
    expected_output="Error classification with cascade chain",
    agent=classifier,
    output_pydantic=ErrorClassification,
    context=[parse_task],  # ◄── CHAINING: receives Step 1 output
)

# ═══════════════════════════════════════════
# STEP 3: Root Cause Analysis (uses Steps 1+2)
# ═══════════════════════════════════════════

rca_analyst = Agent(
    role="Root Cause Analyst",
    goal="Determine the definitive root cause backed by evidence",
    backstory="Senior SRE, 15 years experience. Uses 5 Whys. Always separates symptoms from causes.",
    llm=llm, verbose=False,
)

rca_task = Task(
    description="""Using the parsed logs AND error classification from previous steps:
    1. ROOT CAUSE: The single root cause (not a symptom!)
    2. EVIDENCE: Specific log lines that prove this
    3. 5 WHYS: Why did X happen? → Because Y. Why Y? → Because Z. Continue 5 levels.
    4. SEVERITY: P1 (customer-facing outage) / P2 (degraded) / P3 (internal) / P4 (cosmetic)""",
    expected_output="Root cause analysis with 5 Whys and evidence",
    agent=rca_analyst,
    output_pydantic=RootCause,
    context=[parse_task, classify_task],  # ◄── CHAINING: receives Steps 1 AND 2
)

# ═══════════════════════════════════════════
# STEP 4: Incident Report (uses ALL previous)
# ═══════════════════════════════════════════

writer = Agent(
    role="Incident Report Writer",
    goal="Write clear, actionable incident reports for engineers AND managers",
    backstory="Tech writer who makes complex outages understandable. Always includes action items with owners.",
    llm=llm, verbose=False,
)

report_task = Task(
    description="""Using ALL previous analysis (parsed logs, classification, root cause), write:
    1. EXECUTIVE SUMMARY (3 sentences — for managers)
    2. INCIDENT TIMELINE (minute by minute from the logs)
    3. ROOT CAUSE (from the RCA)
    4. IMPACT (services affected, user flows broken)
    5. IMMEDIATE ACTIONS (what to do RIGHT NOW)
    6. LONG-TERM PREVENTION (stop it from recurring)
    7. ACTION ITEMS (specific tasks with suggested owners)""",
    expected_output="Complete incident report ready for stakeholders",
    agent=writer,
    context=[parse_task, classify_task, rca_task],  # ◄── ALL previous steps
)

# ═══════════════════════════════════════════
# RUN THE CHAIN
# ═══════════════════════════════════════════

crew = Crew(
    agents=[parser, classifier, rca_analyst, writer],
    tasks=[parse_task, classify_task, rca_task, report_task],
    verbose=True,
)

print("=" * 60)
print("🔗 PROMPT CHAINING: Parse → Classify → RCA → Report")
print("   Each step feeds the next via context=[]")
print("=" * 60 + "\n")

result = crew.kickoff()

# ─── Show chained results ───
print("\n" + "=" * 60)
print("📊 CHAIN RESULTS")
print("=" * 60)

if parse_task.output and parse_task.output.pydantic:
    p = parse_task.output.pydantic
    print(f"\n  Step 1 PARSE: {p.error_count} errors, {p.warning_count} warns, {p.critical_count} critical")
    print(f"    Services: {', '.join(p.services_affected)}")

if classify_task.output and classify_task.output.pydantic:
    c = classify_task.output.pydantic
    print(f"\n  Step 2 CLASSIFY: {c.primary_failure}")
    print(f"    Cascade: {' → '.join(c.cascade_chain)}")

if rca_task.output and rca_task.output.pydantic:
    r = rca_task.output.pydantic
    print(f"\n  Step 3 RCA: {r.root_cause}")
    print(f"    Severity: {r.severity}")

print(f"\n  Step 4 REPORT:")
print("  " + "─" * 40)
print(result)

