"""
Module 09: Advanced Crew Kickoff — Multiple Inputs & Dynamic Crews
====================================================================

CONCEPTS:
  - crew.kickoff(inputs={...}) — pass dynamic data to tasks
  - Multiple inputs — feed different data to different tasks
  - Placeholders in task descriptions — {variable} gets replaced
  - kickoff_for_each() — run same crew for a LIST of inputs
  - Dynamic task creation — build tasks from data at runtime

WHY THIS MATTERS:
  Without inputs, your tasks are HARDCODED:
    "Analyze Kafka consumer lag"  ← always the same

  With inputs, your tasks are DYNAMIC:
    "Analyze {topic} for {team}"  ← different every time!

RUN:
  uv run python src/09_advanced_kickoff/advanced_kickoff.py
"""
import sys
sys.path.insert(0, ".")

from crewai import Agent, Task, Crew, Process
from pydantic import BaseModel, Field
from configs.llm_config import get_smart_llm, get_fast_llm


llm = get_smart_llm()
fast_llm = get_fast_llm()

# ============================================================
# EXAMPLE 1: Basic kickoff with inputs
# ============================================================

def example_1_basic_inputs():
    """
    Pass variables to task descriptions using {placeholder} syntax.
    crew.kickoff(inputs={"key": "value"}) replaces {key} in ALL tasks.
    """
    print("\n" + "=" * 50)
    print("  EXAMPLE 1: Basic Inputs")
    print("=" * 50)

    analyst = Agent(
        role="Infrastructure Analyst",
        goal="Analyze infrastructure issues and provide recommendations",
        backstory="You are a senior SRE with deep Kafka expertise.",
        llm=llm,
        tools=[],
        verbose=False,
        max_iter=3,
        allow_delegation=False,
    )

    # Notice the {placeholders} — these get replaced at kickoff!
    analysis_task = Task(
        description="""Analyze this infrastructure issue:

        Team: {team_name}
        Service: {service_name}
        Issue: {issue_description}
        Priority: {priority}

        Provide a SHORT analysis (max 10 lines):
        1. Likely root cause
        2. Recommended fix
        3. Estimated time to resolve""",
        expected_output="Short analysis with root cause, fix, and time estimate.",
        agent=analyst,
    )

    crew = Crew(
        agents=[analyst],
        tasks=[analysis_task],
        process=Process.sequential,
        verbose=True,
    )

    # ---- THE KEY PART: Pass inputs at kickoff ----
    result = crew.kickoff(inputs={
        "team_name": "Payments Platform",
        "service_name": "payment-processor",
        "issue_description": "Consumer lag > 10,000 on transactions.v2 topic",
        "priority": "HIGH",
    })

    print(f"\n  Result: {result.raw[:200]}...")
    return result

# ============================================================
# EXAMPLE 2: Multiple inputs — different data per task
# ============================================================

def example_2_multiple_inputs():
    """
    ALL tasks share the SAME inputs dict.
    Each task picks the {placeholders} it needs.
    """
    print("\n" + "=" * 50)
    print("  EXAMPLE 2: Multiple Inputs Across Tasks")
    print("=" * 50)

    researcher = Agent(
        role="Incident Researcher",
        goal="Research infrastructure incidents",
        backstory="You research incidents thoroughly.",
        llm=llm, tools=[], verbose=False, max_iter=3,
        allow_delegation=False,
    )
    
    writer = Agent(
        role="Incident Reporter",
        goal="Write clear incident reports",
        backstory="You write concise incident reports for leadership.",
        llm=llm, tools=[], verbose=False, max_iter=3,
        allow_delegation=False,
    )
    
    # Task 1 uses: {incident_id}, {service}, {symptoms}
    research_task = Task(
        description="""Research incident {incident_id}:

        Service: {service}
        Symptoms: {symptoms}
        Time detected: {detection_time}

        Find the likely root cause. Keep it under 10 lines.""",
        expected_output="Root cause analysis.",
        agent=researcher,
    )
    
    # Task 2 uses: {incident_id}, {service}, {stakeholders}
    # ALSO reads research via context
    report_task = Task(
        description="""Write an incident report for {incident_id}:

        Service: {service}
        Stakeholders: {stakeholders}
        SLA impact: {sla_impact}

        Based on the research, write a SHORT report (max 15 lines):
        1. Summary (2 lines)
        2. Root cause (from research)
        3. Impact
        4. Next steps""",
        expected_output="Incident report for stakeholders.",
        agent=writer,
        context=[research_task],
    )
    crew = Crew(
        agents=[researcher, writer],
        tasks=[research_task, report_task],
        process=Process.sequential,
        verbose=True,
    )

    # One inputs dict — both tasks pull what they need
    result = crew.kickoff(inputs={
        "incident_id": "INC-2024-0892",
        "service": "payment-processor",
        "symptoms": "Consumer lag > 10K, p99 latency 5x normal",
        "detection_time": "2024-03-15 14:30 UTC",
        "stakeholders": "Payments team, Platform team, VP Engineering",
        "sla_impact": "Payment processing delayed by 15 minutes",
    })

    print(f"\n  Result: {result.raw[:200]}...")
    return result


# ============================================================
# EXAMPLE 3: kickoff_for_each — Run crew for MULTIPLE items
# ============================================================

def example_3_kickoff_for_each():
    """
    Run the SAME crew for a LIST of different inputs.
    Like a for-loop but CrewAI handles it.
    Perfect for: batch processing, multiple incidents, multiple services.
    """
    print("\n" + "=" * 50)
    print("  EXAMPLE 3: kickoff_for_each (Batch Processing)")
    print("=" * 50)

    classifier = Agent(
        role="Alert Classifier",
        goal="Classify infrastructure alerts by severity",
        backstory="You classify alerts quickly. Respond in exactly 2 lines: Severity and Category.",
        llm=fast_llm, tools=[], verbose=False, max_iter=3,
        allow_delegation=False,
    )

    classify_task = Task(
        description="""Classify this alert:

        Service: {service}
        Alert: {alert_message}
        Metric: {metric_value}

        Respond in EXACTLY 2 lines:
        Severity: CRITICAL or MEDIUM or LOW
        Category: consumer_lag or broker_issue or cert_expiry or config_error""",
        expected_output="Severity and Category in 2 lines.",
        agent=classifier,
    )

    crew = Crew(
        agents=[classifier],
        tasks=[classify_task],
        process=Process.sequential,
        verbose=False,  # Quiet — we're batch processing
    )

    # ---- LIST of inputs — crew runs ONCE for EACH item ----
    alerts = [
        {
            "service": "payment-processor",
            "alert_message": "Consumer lag > 15,000 messages",
            "metric_value": "lag=15234",
        },
        {
            "service": "notification-service",
            "alert_message": "SSL certificate expires in 3 days",
            "metric_value": "days_until_expiry=3",
        },
        {
            "service": "order-service",
            "alert_message": "Consumer lag at 200 messages",
            "metric_value": "lag=200",
        },
    ]

    print(f"\n  Processing {len(alerts)} alerts...\n")

    results = crew.kickoff_for_each(inputs=alerts)

    for i, (alert, result) in enumerate(zip(alerts, results)):
        print(f"  Alert {i+1}: {alert['service']}")
        print(f"    {alert['alert_message']}")
        print(f"    Result: {result.raw.strip()[:100]}")
        print()

    return results

def example_4_dynamic_tasks():
    """
    Build tasks DYNAMICALLY from a config or data source.
    Instead of hardcoding tasks, generate them at runtime.
    """
    print("\n" + "=" * 50)
    print("  EXAMPLE 4: Dynamic Task Creation")
    print("=" * 50)

    analyst = Agent(
        role="Service Health Analyst",
        goal="Analyze service health and provide status",
        backstory="You check service health. Give a 3-line status: Status, Issue (if any), Action needed.",
        llm=fast_llm, tools=[], verbose=False, max_iter=3,
        allow_delegation=False,
    )

    # Imagine this comes from a config file, database, or API
    services_to_check = [
        {"name": "payment-processor", "topic": "transactions.v2", "threshold": 5000},
        {"name": "notification-service", "topic": "notifications.v1", "threshold": 1000},
        {"name": "audit-logger", "topic": "audit.events.v1", "threshold": 10000},
    ]

    # Build tasks DYNAMICALLY
    tasks = []
    for svc in services_to_check:
        task = Task(
            description=f"""Check health of service: {svc['name']}
            Topic: {svc['topic']}
            Lag threshold: {svc['threshold']}

            Assume current lag is 2x the threshold.
            Give a 3-line status: Status (HEALTHY/DEGRADED/DOWN), Issue, Action needed.""",
            expected_output="3-line health status.",
            agent=analyst,
        )
        tasks.append(task)

    crew = Crew(
        agents=[analyst],
        tasks=tasks,  # Dynamic task list!
        process=Process.sequential,
        verbose=True,
    )

    result = crew.kickoff()

    print(f"\n  Checked {len(services_to_check)} services")
    print(f"  Result: {result.raw[:200]}...")
    return result


# ============================================================
# RUN ALL EXAMPLES
# ============================================================

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  ADVANCED KICKOFF — 4 Patterns")
    print("=" * 50)
    print()
    print("  1. Basic inputs      — {placeholders} in tasks")
    print("  2. Multiple inputs   — different data per task")
    print("  3. kickoff_for_each  — batch process a list")
    print("  4. Dynamic tasks     — build tasks from data")
    print()

    # Run one at a time to understand each pattern
    # Comment/uncomment as needed:

    example_1_basic_inputs()
    # example_2_multiple_inputs()
    # example_3_kickoff_for_each()
    # example_4_dynamic_tasks()

    print("\n  Done! Uncomment other examples to try them.")
