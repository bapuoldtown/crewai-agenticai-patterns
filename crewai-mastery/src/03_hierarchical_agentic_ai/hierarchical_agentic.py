"""
Module 03: Hierarchical Crews — Manager Agents Delegating to Workers
=====================================================================

CONCEPTS:
  - Hierarchical process: A MANAGER agent decides which worker handles what
  - Delegation: Manager breaks down work and assigns to specialists
  - Manager LLM: Can use a smarter/larger model for the manager
  - Scalability: Add more workers without changing the flow

HOW IT WORKS:
  ┌─────────────────────┐
  │   Manager Agent      │  ← Uses smart/large LLM
  │   (Project Lead)     │  ← Reads all tasks, decides who does what
  └──────────┬──────────┘
             │ delegates
    ┌────────┼────────┐
    ▼        ▼        ▼
 Worker1  Worker2  Worker3   ← Can use smaller/faster LLMs
 (Research)(Code)  (Review)

RUN:
  uv run python src/03_hierarchical/hierarchical_crew.py
"""

import sys
sys.path.insert(0, ".")

from crewai import Agent, Task, Crew, Process
from configs.llm_config import get_smart_llm, get_fast_llm, get_code_llm
from tools.custom_tools import (
    search_knowledge_base,
    read_file,
    write_file,
    get_current_time,
)


# ============================================================
# STEP 1: Manager LLM (smarter model for orchestration)
# ============================================================

manager_llm = get_smart_llm(temperature=0.4)  # Lower temp = more focused decisions


# ============================================================
# STEP 2: Define Specialist Worker Agents
# ============================================================

# Worker 1: Infrastructure Researcher
infra_researcher = Agent(
    role="Infrastructure Research Specialist",
    goal="Research infrastructure topics and provide detailed technical findings",
    backstory="""You are a cloud infrastructure expert specializing in 
    AWS, Kafka, and distributed systems. You provide thorough, 
    accurate research with specific technical details.""",
    llm=get_fast_llm(),  # 👈 Fast model — research is straightforward
    tools=[search_knowledge_base],
    verbose=True,
    allow_delegation=False,  # Workers don't delegate further
)

# Worker 2: Solution Architect
solution_architect = Agent(
    role="Solution Architect",
    goal="Design technical solutions based on research findings",
    backstory="""You are a senior solution architect who designs scalable, 
    secure systems. You think about trade-offs, failure modes, and 
    operational complexity. You always justify your design choices.""",
    llm=get_smart_llm(),  # 👈 Smart model — architecture needs reasoning
    verbose=True,
    allow_delegation=False,
)

# Worker 3: Code Generator
code_generator = Agent(
    role="Senior Developer",
    goal="Write clean, production-ready code based on design specs",
    backstory="""You are an expert Python/infrastructure developer. 
    You write clean, well-documented code with proper error handling. 
    You follow best practices and include comments.""",
    llm=get_code_llm(),  # 👈 Code-specific model
    tools=[write_file],
    verbose=True,
    allow_delegation=False,
)

# Worker 4: Reviewer
reviewer = Agent(
    role="Technical Reviewer",
    goal="Review deliverables for quality, security, and completeness",
    backstory="""You are a meticulous code and architecture reviewer. 
    You check for security issues, performance problems, missing 
    error handling, and adherence to best practices.""",
    llm=get_smart_llm(),
    verbose=True,
    allow_delegation=False,
)


# ============================================================
# STEP 3: Define Tasks (Manager assigns these to workers)
# ============================================================

research_task = Task(
    description="""Research best practices for Kafka mTLS certificate management.
    
    Cover:
    1. How mTLS works with Kafka brokers
    2. Certificate rotation strategies  
    3. Common failure modes and troubleshooting
    
    Provide specific technical details.""",
    expected_output="Detailed research document on Kafka mTLS certificate management.",
    agent=infra_researcher,
)

design_task = Task(
    description="""Design a certificate verification utility based on the research.
    
    The utility should:
    1. Verify client certificates against broker requirements
    2. Check certificate expiry dates
    3. Validate the CA trust chain
    4. Report issues in a clear format
    
    Provide a high-level design with component descriptions.""",
    expected_output="Technical design document with components, data flow, and trade-offs.",
    agent=solution_architect,
    context=[research_task],
)

code_task = Task(
    description="""Implement the certificate verifier based on the design.
    
    Write a Python script that:
    1. Loads a PEM certificate file
    2. Extracts subject, issuer, expiry date
    3. Checks if the cert is expired
    4. Validates the certificate chain
    5. Outputs a clear status report
    
    Include error handling and docstrings.""",
    expected_output="Complete Python script for certificate verification.",
    agent=code_generator,
    context=[design_task],
)

review_task = Task(
    description="""Review the code implementation for:
    
    1. Security issues (hardcoded paths, missing validation)
    2. Error handling completeness
    3. Code quality and readability
    4. Missing edge cases
    
    Provide specific feedback with line-level suggestions.""",
    expected_output="Code review report with specific issues and recommendations.",
    agent=reviewer,
    context=[code_task],
)


# ============================================================
# STEP 4: Assemble Hierarchical Crew
# ============================================================

crew = Crew(
    agents=[infra_researcher, solution_architect, code_generator, reviewer],
    tasks=[research_task, design_task, code_task, review_task],

    # 👇 THE KEY DIFFERENCE: Hierarchical process
    process=Process.hierarchical,

    # 👇 Manager LLM — the "brain" that orchestrates
    manager_llm=manager_llm,

    # 👇 Memory lets agents remember context within the run
    memory=True,

    verbose=True,
)


if __name__ == "__main__":
    print("\n🚀 Starting Hierarchical Crew...\n")
    print("Manager will delegate tasks to specialist workers.\n")
    print("Team:")
    print("  📋 Manager (orchestrator)")
    print("  🔍 Infrastructure Researcher")
    print("  🏗️  Solution Architect")
    print("  💻 Code Generator")
    print("  🔎 Technical Reviewer")
    print()

    result = crew.kickoff()

    print("\n" + "=" * 60)
    print("📊 FINAL DELIVERABLE")
    print("=" * 60)
    print(result.raw)