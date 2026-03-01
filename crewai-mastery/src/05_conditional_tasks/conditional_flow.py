"""
Module 05: Conditional Tasks — Smarter Multi-Agent Routing
============================================================

CONCEPTS:
  - Conditional tasks: Run different tasks based on previous results
  - Dynamic routing: Classifier output determines which path to take
  - Callbacks: Execute custom logic after a task completes
  - Two-phase execution: Classify first, then route

FLOW:
  ┌──────────┐     ┌───────────┐
  │ Classify  │────▶│ severity? │
  └──────────┘     └─────┬─────┘
                         │
                ┌────────┼────────┐
                ▼        ▼        ▼
            CRITICAL   MEDIUM     LOW
            (full      (targeted  (auto
            response)  analysis)  resolve)

RUN:
  uv run python src/05_conditional_tasks/conditional_flow.py

Step 1 — Agent finishes the task and produces raw text:
Agent output: "Severity: MEDIUM, Category: consumer_lag, 
Summary: Payment service lag spike, Requires human: false"
Step 2 — CrewAI sees output_pydantic and parses it into your model:
python# CrewAI does this automatically behind the scenes:
parsed = IncidentClassification(
    severity="MEDIUM",
    category="consumer_lag",
    summary="Payment service lag spike",
    requires_human=False,
)
Step 3 — CrewAI sees callback and calls your function with the output:
python# CrewAI automatically calls:
on_classification_complete(output)
#                          ^^^^^ this output object has TWO things:
#                                output.raw     → the raw text string
#                                output.pydantic → the parsed IncidentClassification object
Step 4 — Inside your callback, you read the structured data:
pythondef on_classification_complete(output):
    if output.pydantic:
        # Pydantic parsing worked! Access clean fields:
        output.pydantic.severity       # "MEDIUM"
        output.pydantic.category       # "consumer_lag"
        output.pydantic.summary        # "Payment service lag spike"
        output.pydantic.requires_human # False
    else:
        # Pydantic parsing failed, fall back to raw text
        output.raw  # the messy text string
```

---

**The full chain visualized:**
```
Agent brain (LLM)
    ↓ produces raw text
CrewAI parses with output_pydantic
    ↓ creates IncidentClassification object
CrewAI calls callback(output)
    ↓ output.pydantic = the parsed object
    ↓ output.raw = the original text
Your callback saves severity
    ↓
Python if/else uses severity to route
```

---

**Think of it like a form:**
```
Without output_pydantic + callback:
    Agent writes a letter → you read it manually → ???

With output_pydantic + callback:
    Agent fills a FORM    → CrewAI validates the form
                          → callback gets the clean form data
                          → your code uses form.severity to route
The if output.pydantic: check is important because sometimes the LLM returns messy text that doesn't fit the Pydantic model. In that case output.pydantic is None and you fall back to output.raw.

"""

import sys
sys.path.insert(0, ".")

from crewai import Agent, Task, Crew, Process
from pydantic import BaseModel, Field
from typing import Optional
from configs.llm_config import get_smart_llm, get_fast_llm

# ============================================================
# STEP 1: Output models for structured routing
# ============================================================

class IncidentClassification(BaseModel):
    """Classification result that determines the routing."""
    severity: str = Field(description="CRITICAL, MEDIUM, or LOW")
    category: str = Field(description="Type: cert_expiry, consumer_lag, broker_down, config_error")
    summary: str = Field(description="One-line summary of the incident")
    requires_human: bool = Field(description="Whether human approval is needed")


class Resolution(BaseModel):
    """Final resolution output."""
    incident_summary: str
    severity: str
    actions_taken: list[str]
    root_cause: str
    prevention: str

# ============================================================
# STEP 2: Create specialized agents
# ALL have: verbose=False, max_iter=3, tools=[]
# ============================================================

llm = get_smart_llm()
fast_llm = get_fast_llm()

# Classifier — fast model, just categorizes
classifier = Agent(
    role="Incident Classifier",
    goal="Quickly classify incidents by severity and type",
    backstory="""You are a triage specialist. You quickly assess incidents 
    and classify them. You are fast and accurate. Do NOT use any tools.
    
    Classification rules:
    - CRITICAL: Data loss risk, broker down, security breach
    - MEDIUM: Performance degradation, high lag (>5000), cert expiring in <7 days
    - LOW: Config warnings, lag < 1000, informational alerts""",
    llm=fast_llm,
    tools=[],               # No tools needed for classification
    verbose=False,           # Clean output
    max_iter=3,              # Safety limit
    allow_delegation=False,
)

# Critical handler — full investigation
critical_handler = Agent(
    role="Critical Incident Commander",
    goal="Handle critical incidents with full investigation and immediate action",
    backstory="""You are the on-call incident commander for critical issues.
    You coordinate immediate response, investigate root cause, and ensure 
    nothing is missed. Use YOUR OWN knowledge. Keep response under 20 lines.""",
    llm=llm,
    tools=[],               # Use LLM knowledge, no tool loops
    verbose=False,
    max_iter=3,
    allow_delegation=False,
)

# Medium handler — targeted analysis
medium_handler = Agent(
    role="Performance Analyst",
    goal="Analyze medium-severity performance issues and recommend fixes",
    backstory="""You handle non-critical but important performance issues.
    Identify the specific problem and recommend a focused fix.
    Use YOUR OWN knowledge. Keep response under 15 lines.""",
    llm=llm,
    tools=[],               # Use LLM knowledge, no tool loops
    verbose=False,
    max_iter=3,
    allow_delegation=False,
)

# Low handler — auto-resolve
low_handler = Agent(
    role="Auto-Resolution Bot",
    goal="Automatically resolve low-severity issues with standard procedures",
    backstory="""You handle routine, low-severity issues automatically.
    Apply standard fix, log it, move on. Keep response under 10 lines.""",
    llm=fast_llm,
    tools=[],               # No tools needed
    verbose=False,
    max_iter=3,
    allow_delegation=False,
)

# ============================================================
# STEP 3: Task callback for routing logic
# ============================================================

classification_result = {}

def on_classification_complete(output):
    """Callback: runs after classification task finishes.
    Stores the result so we can route dynamically."""
    global classification_result

    if output.pydantic:
        classification_result = {
            "severity": output.pydantic.severity,
            "category": output.pydantic.category,
            "requires_human": output.pydantic.requires_human,
        }
    else:
        # Fallback: parse severity from raw text
        raw = output.raw.upper() if output.raw else ""
        severity = "MEDIUM"
        for level in ["CRITICAL", "LOW", "MEDIUM"]:
            if level in raw:
                severity = level
                break
        classification_result = {"severity": severity, "category": "unknown", "requires_human": False}

    print(f"\n  --> Classified as: {classification_result.get('severity', 'UNKNOWN')}")
    print(f"      Category: {classification_result.get('category', 'unknown')}\n")

# ============================================================
# STEP 4: Define all possible tasks
# ============================================================

# Always runs first
classify_task = Task(
    description="""Classify this incident:
    
    ALERT: Kafka consumer group 'payment-service' on topic 
    'transactions.v2' has lag of 15,000 messages. The lag has been 
    increasing for the past 30 minutes. No broker alerts triggered.
    
    Respond with:
    1. Severity: CRITICAL or MEDIUM or LOW
    2. Category: cert_expiry or consumer_lag or broker_down or config_error
    3. One-line summary
    4. Whether human approval is needed (true/false)""",
    expected_output="Classification with severity, category, summary, and requires_human.",
    agent=classifier,
    output_pydantic=IncidentClassification,
    callback=on_classification_complete,
)
# CRITICAL path
critical_task = Task(
    description="""CRITICAL incident — full investigation needed.
    
    Based on the classification, provide (max 20 lines):
    1. All possible root causes (top 3)
    2. Immediate containment actions
    3. Full remediation plan
    4. Post-incident review items
    
    Use your own knowledge. Be specific and actionable.""",
    expected_output="Full incident response plan.",
    agent=critical_handler,
    context=[classify_task],
    output_pydantic=Resolution,
)
# MEDIUM path
medium_task = Task(
    description="""MEDIUM severity — targeted analysis needed.
    
    Based on the classification, provide (max 15 lines):
    1. The specific bottleneck
    2. Targeted fix (step by step)
    3. Estimated time to resolution
    
    Use your own knowledge. Be focused.""",
    expected_output="Targeted fix recommendation.",
    agent=medium_handler,
    context=[classify_task],
    output_pydantic=Resolution,
)
# LOW path
low_task = Task(
    description="""LOW severity — auto-resolve.
    
    Based on the classification, provide (max 10 lines):
    1. Standard fix applied
    2. Resolution logged
    3. Any monitoring adjustments needed""",
    expected_output="Auto-resolution confirmation.",
    agent=low_handler,
    context=[classify_task],
    output_pydantic=Resolution,
)

def run_conditional_crew(incident_description: Optional[str] = None):
    """Run classification first, then route to the right handler."""
     # If custom incident provided, update the classify task
    if incident_description:
        classify_task.description = (
            f"Classify this incident:\n\n{incident_description}\n\n"
            "Respond with severity (CRITICAL/MEDIUM/LOW), category, summary, and requires_human."
        )
    
    # PHASE 1: Classify
    print("=" * 50)
    print("  PHASE 1: Classification")
    print("=" * 50)

    classify_crew = Crew(
        agents=[classifier],
        tasks=[classify_task],
        process=Process.sequential,
        verbose=True,
    )
    classify_crew.kickoff()
    
    # PHASE 2: Route based on classification
    severity = classification_result.get("severity", "MEDIUM").upper()
    print("=" * 50)
    print(f"  PHASE 2: Handling ({severity} path)")
    print("=" * 50)
    
    if severity == "CRITICAL":
        print("  --> Routing to: Critical Incident Commander")
        handler_crew = Crew(
            agents=[critical_handler],
            tasks=[critical_task],
            process=Process.sequential,
            verbose=True,
        )
    elif severity == "LOW":
        print("  --> Routing to: Auto-Resolution Bot")
        handler_crew = Crew(
            agents=[low_handler],
            tasks=[low_task],
            process=Process.sequential,
            verbose=True,
        )
    
    else:
        print("  --> Routing to: Performance Analyst")
        handler_crew = Crew(
            agents=[medium_handler],
            tasks=[medium_task],
            process=Process.sequential,
            verbose=True,
        )

    result = handler_crew.kickoff()
    return result

# ============================================================
# STEP 6: Run it!
# ============================================================

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  CONDITIONAL TASK FLOW")
    print("=" * 50)
    print()
    print("  Flow: Classify --> Route to severity handler")
    print()
    print("  Possible paths:")
    print("    CRITICAL --> Full investigation")
    print("    MEDIUM   --> Targeted analysis")
    print("    LOW      --> Auto-resolve")
    print()
    print("=" * 50 + "\n")

    result = run_conditional_crew()

    print("\n" + "=" * 50)
    print("  RESOLUTION")
    print("=" * 50)

    if result.pydantic:
        r = result.pydantic
        print(f"\n  Incident:   {r.incident_summary}")
        print(f"  Severity:   {r.severity}")
        print(f"  Root Cause: {r.root_cause}")
        print(f"\n  Actions Taken:")
        for i, action in enumerate(r.actions_taken, 1):
            print(f"    {i}. {action}")
        print(f"\n  Prevention: {r.prevention}")
    else:
        print(result.raw)