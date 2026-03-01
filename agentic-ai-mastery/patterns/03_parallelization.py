"""
═══════════════════════════════════════════════════════════
PATTERN 3: PARALLELIZATION
═══════════════════════════════════════════════════════════

         ┌──────── SAME CODE ────────┐
         ▼            ▼              ▼
    ┌─────────┐ ┌─────────┐ ┌─────────┐
    │SECURITY │ │PERFORM- │ │ QUALITY │
    │ REVIEW  │ │ANCE     │ │ REVIEW  │
    └────┬────┘ └────┬────┘ └────┬────┘
         └───────────┼───────────┘
                     ▼
            ┌─────────────────┐
            │   AGGREGATOR    │
            │ Merge → Verdict │
            └─────────────────┘

WHAT:  Multiple agents analyze SAME input for DIFFERENT aspects.
WHEN:  Independent sub-analyses. Code review, risk assessment.
KEY:   context=[task1, task2, task3] on the aggregator.

vs CHAINING: Chaining = steps DEPEND on each other (A→B→C)
             Parallel = steps are INDEPENDENT  (A+B+C→Merge)

DESIGN NOTE:
  Individual reviewers output FREE TEXT (local LLMs are bad at JSON).
  Only the aggregator uses output_pydantic for the final verdict.
  This is a production pattern: let specialists think freely,
  structure only at the merge point.

RUN:  uv run python patterns/03_parallelization.py
═══════════════════════════════════════════════════════════
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.llm_config import llm
from crewai import Agent, Task, Crew
from pydantic import BaseModel, Field


# ─── The code ALL reviewers analyze simultaneously ───

CODE = """
import hashlib, sqlite3, requests, os, json
from functools import lru_cache

class UserService:
    def __init__(self):
        self.db = sqlite3.connect('users.db')
        self.api_key = "sk-prod-1234567890abcdef"
    
    def create_user(self, username, password, email):
        pwd = hashlib.md5(password.encode()).hexdigest()
        self.db.execute(f"INSERT INTO users VALUES ('{username}', '{pwd}', '{email}')")
        self.db.commit()
    
    def authenticate(self, username, password):
        pwd = hashlib.md5(password.encode()).hexdigest()
        user = self.db.execute(
            f"SELECT * FROM users WHERE username='{username}' AND password='{pwd}'"
        ).fetchone()
        return {"auth": True, "user": user} if user else {"auth": False}
    
    @lru_cache(maxsize=None)
    def get_all_users(self):
        return self.db.execute("SELECT * FROM users").fetchall()
    
    def send_welcome_email(self, email, name):
        for attempt in range(5):
            try:
                requests.post("https://api.email.com/send",
                    json={"to": email, "body": f"Hi {name}"},
                    headers={"Authorization": f"Bearer {self.api_key}"}, timeout=30)
                return True
            except:
                pass
        return False
    
    def delete_user(self, uid):
        self.db.execute(f"DELETE FROM users WHERE id = {uid}")
        os.system(f"rm -rf /data/users/{uid}")
"""


# ═══════════════════════════════════════════
# 3 PARALLEL REVIEWERS (free text — no pydantic)
#
# Why no output_pydantic on reviewers?
# Local LLMs (llama3.2) return nested JSON objects
# instead of flat string lists, which breaks Pydantic.
# Production pattern: let specialists write freely,
# structure only at the merge point (aggregator).
# ═══════════════════════════════════════════

sec_reviewer = Agent(
    role="Security Reviewer",
    goal="Find ALL security vulnerabilities",
    backstory="OWASP Top 10 expert. Checks: SQL injection, hardcoded secrets, weak crypto, command injection.",
    llm=llm,
)

sec_task = Task(
    description=f"""Review this code ONLY for security vulnerabilities:

```python
{CODE}
```

For each vulnerability:
- WHAT: vulnerability name
- WHERE: which function
- SEVERITY: critical/high/medium/low
- FIX: one-line fix description

End with: OVERALL RISK: CRITICAL/HIGH/MEDIUM/LOW""",
    expected_output="Security findings with severity and overall risk level",
    agent=sec_reviewer,
)


perf_reviewer = Agent(
    role="Performance Engineer",
    goal="Find ALL performance and scalability issues",
    backstory="Checks: unbounded caches, connection pooling, retry storms, blocking I/O, memory leaks.",
    llm=llm,
)

perf_task = Task(
    description=f"""Review this code ONLY for performance issues:

```python
{CODE}
```

For each issue:
- WHAT: the performance problem
- WHERE: which function
- IMPACT: what breaks at scale
- FIX: one-line fix description

End with: SCALABILITY SCORE: X/10""",
    expected_output="Performance issues with scalability score",
    agent=perf_reviewer,
)


quality_reviewer = Agent(
    role="Software Architect",
    goal="Evaluate code design and maintainability",
    backstory="Clean Code advocate. Checks: SOLID, error handling, type hints, testability.",
    llm=llm,
)

quality_task = Task(
    description=f"""Review this code ONLY for code quality:

```python
{CODE}
```

For each issue:
- WHAT: the quality problem
- WHERE: which function
- WHY: why it matters
- FIX: one-line fix description

End with: MAINTAINABILITY: X/10""",
    expected_output="Quality issues with maintainability score",
    agent=quality_reviewer,
)


# ═══════════════════════════════════════════
# AGGREGATOR — only place we need structured output
# Reads 3 free-text reviews → produces typed verdict
# ═══════════════════════════════════════════

class FinalVerdict(BaseModel):
    decision: str = Field(description="APPROVE or NEEDS_CHANGES or REJECT")
    fix_1: str = Field(description="Most critical fix needed")
    fix_2: str = Field(description="Second most critical fix")
    fix_3: str = Field(description="Third most critical fix")
    summary: str = Field(description="2-3 sentence summary", max_length=500)

aggregator = Agent(
    role="Engineering Manager",
    goal="Synthesize all 3 reviews into one merge decision",
    backstory="1 CRITICAL security finding = auto-REJECT. All must pass for APPROVE.",
    llm=llm,
)

agg_task = Task(
    description="""Read all 3 code reviews. Give a FINAL VERDICT.

Rules:
- REJECT if any CRITICAL security vulnerability
- NEEDS_CHANGES if fixable issues found
- APPROVE only if all reviewers pass

Respond with ONLY this exact JSON format:
{"decision": "REJECT", "fix_1": "most critical fix here", "fix_2": "second fix here", "fix_3": "third fix here", "summary": "2-3 sentence summary here"}""",
    expected_output="JSON with decision, fix_1, fix_2, fix_3, summary",
    agent=aggregator,
    output_pydantic=FinalVerdict,
    context=[sec_task, perf_task, quality_task],  # ◄── ALL 3 reviews feed in
)


# ═══════════════════════════════════════════
# RUN
# ═══════════════════════════════════════════

crew = Crew(
    agents=[sec_reviewer, perf_reviewer, quality_reviewer, aggregator],
    tasks=[sec_task, perf_task, quality_task, agg_task],
)

print("=" * 60)
print("⚡ PARALLELIZATION: 3 Reviewers + Aggregator")
print("   Same code → 3 independent lenses → Merged verdict")
print("=" * 60 + "\n")

try:
    result = crew.kickoff()
except Exception as e:
    print(f"\n⚠️  Error: {e}")
    result = None

# ─── Show results ───
print("\n" + "=" * 60)
print("📊 INDIVIDUAL REVIEWS")
print("=" * 60)

if sec_task.output:
    print(f"\n  🔴 SECURITY REVIEW:")
    print(f"  {'─' * 40}")
    for line in str(sec_task.output)[:600].split('\n'):
        print(f"  {line}")

if perf_task.output:
    print(f"\n  🟡 PERFORMANCE REVIEW:")
    print(f"  {'─' * 40}")
    for line in str(perf_task.output)[:600].split('\n'):
        print(f"  {line}")

if quality_task.output:
    print(f"\n  🔵 QUALITY REVIEW:")
    print(f"  {'─' * 40}")
    for line in str(quality_task.output)[:600].split('\n'):
        print(f"  {line}")

print("\n" + "=" * 60)
print("⚖️  FINAL VERDICT")
print("=" * 60)

if agg_task.output and agg_task.output.pydantic:
    v = agg_task.output.pydantic
    icon = "✅" if v.decision == "APPROVE" else "⚠️" if v.decision == "NEEDS_CHANGES" else "❌"
    print(f"\n  {icon} {v.decision}")
    print(f"  {v.summary}")
    print(f"\n  Top 3 fixes:")
    print(f"    1. {v.fix_1}")
    print(f"    2. {v.fix_2}")
    print(f"    3. {v.fix_3}")
elif result:
    print(f"\n  {result}")
else:
    print("\n  Could not produce verdict")