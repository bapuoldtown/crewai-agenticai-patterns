"""
Module 04: Human-in-the-Loop (FIXED)
======================================

KEY FIXES:
  - max_iter=3 on all agents (prevents infinite loops)
  - No tools on researcher (prevents tool spam)
  - verbose=False on agents (clean output)
  - Clear instructions on when to press Enter

HOW HUMAN INPUT WORKS:
  - Agent does its work → shows result
  - You get prompted: "Provide feedback..."
  - Type your feedback OR just press Enter to accept
  - IMPORTANT: After typing feedback, agent reworks, then press Enter to move on

RUN:
  uv run python src/04_human_collab/human_in_loop.py
"""

import sys
sys.path.insert(0, ".")

from crewai import Agent, Task, Crew, Process
from configs.llm_config import get_smart_llm


llm = get_smart_llm()


# ============================================================
# Agents — all have max_iter=3 to prevent loops
# ============================================================

# Agent 1: Fully autonomous — no human input, no tools
researcher = Agent(
    role="Incident Researcher",
    goal="Research Kafka incidents using your own knowledge",
    backstory="""You are an SRE specialist who researches production 
    incidents. You know Kafka deeply — consumer lag, broker issues, 
    mTLS, rebalancing, and monitoring. Use YOUR OWN knowledge, 
    do NOT use any tools. Just think and provide your analysis.""",
    llm=llm,
    tools=[],                  # NO tools — use LLM knowledge only
    verbose=False,             # Clean output
    max_iter=3,                # Safety limit
    allow_delegation=False,
)

# Agent 2: Needs human validation
diagnosis_agent = Agent(
    role="Incident Diagnosis Specialist",
    goal="Diagnose the root cause and propose a fix, with human validation",
    backstory="""You are a senior engineer who diagnoses production issues. 
    Present your top 3 hypotheses clearly and briefly.
    Then wait for human input to confirm which is correct.
    Keep your response SHORT — max 10 lines.""",
    llm=llm,
    tools=[],
    verbose=False,
    max_iter=3,
    allow_delegation=False,
)

# Agent 3: Needs human approval
action_agent = Agent(
    role="Incident Response Coordinator",
    goal="Create a remediation plan and get human approval",
    backstory="""You coordinate incident response. Present a clear, 
    SHORT action plan (max 10 lines) with:
    1. Immediate fix
    2. Verification steps
    3. Prevention measures
    Keep it concise and actionable.""",
    llm=llm,
    tools=[],
    verbose=False,
    max_iter=3,
    allow_delegation=False,
)


# ============================================================
# Tasks
# ============================================================

# Task 1: Autonomous research (NO human input)
research_task = Task(
    description="""Research this Kafka incident using YOUR OWN KNOWLEDGE only:
    
    INCIDENT: Consumer group 'payment-processor' has lag > 5000 messages
    on topic 'transactions.completed.v2' across all partitions.
    
    Provide a SHORT report (max 15 lines):
    1. Top 3 possible causes
    2. Key metrics to check
    3. One historical pattern for this type of issue
    
    Do NOT use any tools. Use your own knowledge.""",
    expected_output="Short incident research report, max 15 lines.",
    agent=researcher,
)

# Task 2: Diagnosis WITH human input
diagnosis_task = Task(
    description="""Based on the research, diagnose the root cause.
    
    Present BRIEFLY (max 10 lines):
    1. Most likely cause
    2. Second most likely
    3. Third possibility
    
    Then ask: "Which hypothesis is correct?"
    
    IMPORTANT: Keep your response SHORT.""",
    expected_output="3 hypotheses in max 10 lines.",
    agent=diagnosis_agent,
    context=[research_task],
    human_input=True,           # PAUSES for human
)

# Task 3: Action plan WITH human approval
action_task = Task(
    description="""Create a SHORT remediation plan (max 10 lines):
    
    1. Immediate action (1-2 lines)
    2. Root cause fix (1-2 lines)  
    3. How to verify it worked (1-2 lines)
    4. Prevention (1-2 lines)
    
    IMPORTANT: Keep it SHORT and actionable.""",
    expected_output="Short remediation plan, max 10 lines.",
    agent=action_agent,
    context=[diagnosis_task],
    human_input=True,           # PAUSES for human approval
)


# ============================================================
# Crew
# ============================================================

crew = Crew(
    agents=[researcher, diagnosis_agent, action_agent],
    tasks=[research_task, diagnosis_task, action_task],
    process=Process.sequential,
    verbose=True,               # Show task flow only
)


if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  HUMAN-IN-THE-LOOP INCIDENT RESPONSE")
    print("=" * 50)
    print()
    print("  Flow:")
    print("    1. Research      (automatic)")
    print("    2. Diagnosis     (you validate)")
    print("    3. Action Plan   (you approve)")
    print()
    print("  HOW TO RESPOND:")
    print("    - Type feedback  → agent reworks")
    print("    - Press Enter    → accept & move on")
    print()
    print("=" * 50 + "\n")

    result = crew.kickoff()

    print("\n" + "=" * 50)
    print("  FINAL APPROVED PLAN")
    print("=" * 50)
    print(result.raw)