"""
Module 02: Sequential Pipeline — Chained Agents with Output Passing
====================================================================

CONCEPTS:
  - Sequential process: Task A → Task B → Task C
  - Output passing: Each task gets the previous task's output as context
  - Task context: Explicitly link tasks so agents can read prior results
  - Structured outputs: Use Pydantic models for typed results

RUN:
  uv run python src/02_sequential/sequential_pipeline.py
"""
import sys
sys.path.insert(0, ".")

from crewai import Agent, Task, Crew, Process
from pydantic import BaseModel, Field
from configs.llm_config import get_smart_llm, get_fast_llm
from tools.custom_tools import search_knowledge_base, calculate_metrics


# ============================================================
# STEP 1: Define structured output models
# ============================================================

class ResearchReport(BaseModel):
    """Typed output from the researcher."""
    topic: str = Field(description="The topic researched")
    key_findings: list[str] = Field(description="List of key findings")
    risk_level: str = Field(description="low, medium, or high")
    recommendation: str = Field(description="Action recommendation")


class ExecutiveSummary(BaseModel):
    """Typed output from the writer."""
    title: str = Field(description="Report title")
    summary: str = Field(description="2-3 sentence executive summary")
    action_items: list[str] = Field(description="List of action items")


# ============================================================
# STEP 2: Create agents with different capabilities
# ============================================================

llm = get_smart_llm()

# Agent 1: Data Collector — gathers raw information
data_collector = Agent(
    role="Data Collection Specialist",
    goal="Gather all relevant data and metrics on a given topic",
    backstory="You are meticulous about collecting accurate data. You always search available sources and compile raw findings.",
    llm=llm,
    tools=[search_knowledge_base, calculate_metrics],
    verbose=True,
    allow_delegation=False,
)

# Agent 2: Analyst — processes and analyzes collected data
analyst = Agent(
    role="Senior Technical Analyst",
    goal="Analyze data and produce structured findings with risk assessments",
    backstory="You are an expert at analyzing technical data and identifying patterns, risks, and opportunities. You always provide evidence-based recommendations.",
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

# Agent 3: Report Writer — creates final deliverable
report_writer = Agent(
    role="Executive Report Writer",
    goal="Create clear, actionable executive summaries from analysis",
    backstory="You specialize in turning complex analysis into concise executive reports. Decision makers rely on your clarity.",
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

# Task 1: Collect data
collect_task = Task(
    description="""Collect information about Kafka consumer lag monitoring.
    
    Use the Search Knowledge Base tool to find information about:
    - Kafka monitoring best practices  
    - Key metrics to track
    
    Also use Calculate Metrics on these sample lag values: 
    100,250,180,5200,150,130,4800,160
    
    Compile all raw data you find.""",
    expected_output="Raw data compilation with search results and calculated metrics.",
    agent=data_collector,
)

# Task 2: Analyze (receives Task 1 output via context)
analyze_task = Task(
    description="""Analyze the collected data about Kafka consumer lag.
    
    Based on the data collected in the previous task:
    1. Identify if there are anomalies in the lag metrics
    2. Assess the risk level (low/medium/high)
    3. Determine root cause possibilities
    4. Provide a recommendation
    
    Be specific and data-driven.""",
    expected_output="Structured analysis with risk assessment and recommendations.",
    agent=analyst,
    context=[collect_task],  # 👈 KEY: This task can read collect_task's output
    output_pydantic=ResearchReport,  # 👈 Typed output
)

# Task 3: Write report (receives Task 2 output via context)
report_task = Task(
    description="""Create an executive summary from the analysis.
    
    Using the analysis from the previous task:
    1. Write a clear title
    2. Summarize findings in 2-3 sentences
    3. List concrete action items (max 5)
    
    Keep it concise — this is for leadership.""",
    expected_output="Executive summary with title, summary, and action items.",
    agent=report_writer,
    context=[analyze_task],  # 👈 Reads the analyst's output
    output_pydantic=ExecutiveSummary,  # 👈 Typed output
)

# ============================================================
# STEP 4: Assemble sequential crew
# ============================================================

crew = Crew(
    agents=[data_collector, analyst, report_writer],
    tasks=[collect_task, analyze_task, report_task],
    process=Process.sequential,  # 👈 Run in order: collect → analyze → report
    verbose=True,
)

if __name__ == "__main__":
    print("\n🚀 Starting Sequential Pipeline...\n")
    print("Pipeline: Data Collection → Analysis → Executive Report\n")

    result = crew.kickoff()

    print("\n" + "=" * 60)
    print("📊 FINAL EXECUTIVE SUMMARY")
    print("=" * 60)

    # Access structured output
    if result.pydantic:
        summary = result.pydantic
        print(f"\n📌 Title: {summary.title}")
        print(f"\n📝 Summary: {summary.summary}")
        print(f"\n✅ Action Items:")
        for i, item in enumerate(summary.action_items, 1):
            print(f"   {i}. {item}")
    else:
        print(result.raw)