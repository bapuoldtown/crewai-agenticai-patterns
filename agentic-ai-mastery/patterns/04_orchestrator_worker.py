"""
═══════════════════════════════════════════════════════════
PATTERN 4: ORCHESTRATOR-WORKER
═══════════════════════════════════════════════════════════

          ┌────────────────────────────┐
          │      ORCHESTRATOR          │
          │  Analyze → Decompose       │
          │  → Assign → Synthesize     │
          └──────────────┬─────────────┘
              ┌──────────┼──────────┐
              ▼          ▼          ▼
         ┌────────┐ ┌────────┐ ┌────────┐
         │Architect│ │Security│ │  Data  │
         └────────┘ └────────┘ └────────┘

WHAT:  Central manager DYNAMICALLY decomposes work for specialists.
WHEN:  Complex tasks where steps can't be predicted upfront.
KEY:   Orchestrator decides at RUNTIME what workers are needed.

vs CHAINING:  Chaining = steps FIXED at design time (always A→B→C)
              Orchestrator = steps DYNAMIC (depends on the input)

RUN:  uv run python patterns/04_orchestrator_worker.py
═══════════════════════════════════════════════════════════
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.llm_config import llm
from crewai import Agent, Task, Crew


# ─── Orchestrator ───

orchestrator = Agent(
    role="Technical Project Manager",
    goal="Decompose complex projects, delegate to specialists, resolve conflicts, synthesize into a plan",
    backstory="""Former VP Eng at a unicorn. You: analyze requirements → identify needed expertise →
    delegate to workers → resolve conflicting recommendations → create phased roadmap.""",
    llm=llm, allow_delegation=True,
)


# ─── Workers (specialists) ───

architect = Agent(
    role="Solutions Architect",
    goal="Design scalable, resilient system architectures",
    backstory="AWS SA Pro. 10M+ user systems. Expert: microservices, event-driven, CQRS, CAP theorem.",
    llm=llm,
)

security_expert = Agent(
    role="Security Architect",
    goal="Design zero-trust security with regulatory compliance",
    backstory="CISSP. Built security for 2 banks. Expert: encryption, IAM, PCI-DSS, GDPR, threat modeling.",
    llm=llm,
)

data_engineer = Agent(
    role="Data Engineer",
    goal="Design high-throughput data pipelines and ML infrastructure",
    backstory="Built 1B+ events/day platforms. Expert: Kafka, Spark, feature stores, real-time scoring.",
    llm=llm,
)

platform_eng = Agent(
    role="Platform Engineer",
    goal="Design CI/CD, infrastructure, and observability",
    backstory="CKA + Terraform certified. Expert: K8s, GitOps, Prometheus/Grafana, chaos engineering.",
    llm=llm,
)


# ─── The Project (complex, needs multiple experts) ───

PROJECT = """
PROJECT: Real-Time Fraud Detection Platform for a Digital Bank

REQUIREMENTS:
  - 10,000 transactions/second peak
  - Detect fraud in <100ms
  - False positive rate <2%
  - Real-time analyst dashboard

COMPLIANCE: PCI-DSS, SOX, GDPR

CONSTRAINTS:
  - Existing PostgreSQL customer DB
  - ML model retrained weekly
  - Multi-region (US-East + EU-West)
  - Handle 5x traffic on Black Friday
  - 6 engineers, 4-month timeline
"""


# ─── Worker Tasks ───

arch_task = Task(
    description=f"Design system architecture:\n{PROJECT}\nInclude: components, data flow, tech stack, <100ms latency strategy, scaling plan.",
    expected_output="System architecture with components and data flow",
    agent=architect,
)

sec_task = Task(
    description=f"Design security architecture:\n{PROJECT}\nInclude: top 5 threats, PCI-DSS approach, encryption, IAM, GDPR.",
    expected_output="Security architecture with compliance mapping",
    agent=security_expert,
)

data_task = Task(
    description=f"Design data pipelines:\n{PROJECT}\nInclude: real-time ingestion (10K TPS), feature engineering, ML training, scoring (<100ms), storage.",
    expected_output="Data pipeline with tech choices and throughput estimates",
    agent=data_engineer,
)

platform_task = Task(
    description=f"Design deployment strategy:\n{PROJECT}\nInclude: K8s plan, CI/CD, multi-region, monitoring/alerting, DR (RPO/RTO).",
    expected_output="Platform strategy with CI/CD and DR",
    agent=platform_eng,
)

# Orchestrator synthesizes EVERYTHING
synthesis_task = Task(
    description="""Synthesize ALL specialist analyses into a unified project plan:

1. EXECUTIVE SUMMARY (5 sentences for the CTO)
2. KEY ARCHITECTURE DECISIONS (with trade-offs for each)
3. RISK REGISTER (top 5 risks across all analyses)
4. PHASED ROADMAP:
   Phase 1 (Month 1): Foundation & infra
   Phase 2 (Month 2): Core ML pipeline
   Phase 3 (Month 3): Dashboard & analytics
   Phase 4 (Month 4): Hardening & go-live
5. WHERE SPECIALISTS DISAGREE — and your resolution
6. GO/NO-GO CRITERIA for each phase""",
    expected_output="Comprehensive project plan with phased roadmap",
    agent=orchestrator,
    context=[arch_task, sec_task, data_task, platform_task],
)


# ═══════════════════════════════════════════
# RUN
# ═══════════════════════════════════════════

crew = Crew(
    agents=[orchestrator, architect, security_expert, data_engineer, platform_eng],
    tasks=[arch_task, sec_task, data_task, platform_task, synthesis_task],
    
)

print("=" * 60)
print("🎯 ORCHESTRATOR-WORKER: Fraud Platform Design")
print("   Manager decomposes → Workers analyze → Manager synthesizes")
print("=" * 60)
print("\n  🏗️  Architect → System design")
print("  🔒 Security  → Compliance + threats")
print("  📊 Data Eng  → Pipelines + ML")
print("  ⚙️  Platform  → CI/CD + monitoring")
print("  📋 Manager   → Synthesize all")
print("=" * 60 + "\n")

result = crew.kickoff()

print("\n" + "=" * 60)
print("📋 FINAL PROJECT PLAN")
print("=" * 60)
print(result)