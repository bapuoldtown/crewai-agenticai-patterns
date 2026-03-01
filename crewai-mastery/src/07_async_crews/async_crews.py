"""
Module 10: Async Crew Kickoff — Run Crews Concurrently
========================================================

CONCEPTS:
  - kickoff_async() — start a crew WITHOUT waiting for it to finish
  - Run MULTIPLE crews in parallel (not sequential)
  - await results when ready
  - Real-world use: check 5 clusters simultaneously

WHY ASYNC?
  Synchronous (what you've been doing):
    Crew 1 runs... (2 min) → done → Crew 2 runs... (2 min) → done
    Total: 4 minutes

  Asynchronous (this module):
    Crew 1 starts → Crew 2 starts → both running at same time
    Total: ~2 minutes (parallel!)

RUN:
  uv run python src/10_async_crews/async_crews.py
"""

import sys
import asyncio
sys.path.insert(0, ".")

from crewai import Agent, Task, Crew, Process
from configs.llm_config import get_smart_llm, get_fast_llm


fast_llm = get_fast_llm()
smart_llm = get_smart_llm()


# ============================================================
# EXAMPLE 1: Basic async kickoff
# ============================================================

async def example_1_basic_async():
    """
    kickoff_async() returns immediately.
    You await the result when you need it.
    """
    print("\n" + "=" * 50)
    print("  EXAMPLE 1: Basic Async Kickoff")
    print("=" * 50)

    analyst = Agent(
        role="Quick Analyst",
        goal="Quickly analyze an alert",
        backstory="You analyze alerts fast. Keep response under 5 lines.",
        llm=fast_llm, tools=[], verbose=False, max_iter=3,
        allow_delegation=False,
    )

    task = Task(
        description="Analyze: Kafka consumer lag of {lag} messages on {topic}. "
                    "Give root cause and fix in 5 lines max.",
        expected_output="5-line analysis.",
        agent=analyst,
    )

    crew = Crew(
        agents=[analyst],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )

    # --- SYNC (blocking) ---
    # result = crew.kickoff(inputs={...})  ← waits until done

    # --- ASYNC (non-blocking) ---
    result = await crew.kickoff_async(inputs={
        "lag": "15000",
        "topic": "transactions.v2",
    })
    # ^^^ kickoff_async returns the result when awaited

    print(f"\n  Result: {result.raw[:200]}")
    return result


# ============================================================
# EXAMPLE 2: Multiple crews running in PARALLEL
# ============================================================

async def example_2_parallel_crews():
    """
    Run 3 different crews AT THE SAME TIME.
    Each crew analyzes a different cluster.
    """
    print("\n" + "=" * 50)
    print("  EXAMPLE 2: Parallel Crews (3 clusters at once)")
    print("=" * 50)

    def create_cluster_crew(cluster_name: str) -> Crew:
        """Factory: creates a crew for checking one cluster."""
        agent = Agent(
            role=f"{cluster_name} Analyst",
            goal=f"Check health of Kafka cluster {cluster_name}",
            backstory="You check cluster health. Report: Status, Broker count, Any issues. Max 5 lines.",
            llm=fast_llm, tools=[], verbose=False, max_iter=3,
            allow_delegation=False,
        )

        task = Task(
            description="""Check health of Kafka cluster: {cluster}
            Region: {region}
            Expected brokers: {broker_count}

            Report in 5 lines: Status, Brokers, Lag, Issues, Action needed.""",
            expected_output="5-line cluster health report.",
            agent=agent,
        )

        return Crew(
            agents=[agent],
            tasks=[task],
            process=Process.sequential,
            verbose=False,
        )

    # Create 3 crews — one per cluster
    clusters = [
        {"cluster": "prod-payments-msk", "region": "ap-south-1", "broker_count": "6"},
        {"cluster": "prod-orders-msk", "region": "ap-south-1", "broker_count": "3"},
        {"cluster": "prod-analytics-msk", "region": "us-east-1", "broker_count": "9"},
    ]

    crews = [create_cluster_crew(c["cluster"]) for c in clusters]

    # --- RUN ALL 3 IN PARALLEL ---
    print(f"\n  Starting {len(clusters)} crews in parallel...\n")

    tasks = [
        crew.kickoff_async(inputs=cluster_input)
        for crew, cluster_input in zip(crews, clusters)
    ]

    # Wait for ALL to finish
    results = await asyncio.gather(*tasks)

    # Print results
    for cluster, result in zip(clusters, results):
        print(f"  Cluster: {cluster['cluster']}")
        print(f"  {result.raw.strip()[:150]}")
        print()

    return results


# ============================================================
# EXAMPLE 3: Async with timeout — don't wait forever
# ============================================================

async def example_3_async_with_timeout():
    """
    Set a timeout — if crew takes too long, cancel it.
    Important for production: don't let slow LLMs block everything.
    """
    print("\n" + "=" * 50)
    print("  EXAMPLE 3: Async with Timeout")
    print("=" * 50)

    agent = Agent(
        role="Health Checker",
        goal="Quick health check",
        backstory="You do quick health checks. ONE line answer only.",
        llm=fast_llm, tools=[], verbose=False, max_iter=3,
        allow_delegation=False,
    )

    task = Task(
        description="Is Kafka cluster '{cluster}' healthy? ONE line answer.",
        expected_output="One line: HEALTHY or UNHEALTHY with reason.",
        agent=agent,
    )

    crew = Crew(
        agents=[agent], tasks=[task],
        process=Process.sequential, verbose=False,
    )

    try:
        # Timeout after 120 seconds
        result = await asyncio.wait_for(
            crew.kickoff_async(inputs={"cluster": "prod-payments"}),
            timeout=120.0,
        )
        print(f"\n  Result: {result.raw.strip()[:100]}")
    except asyncio.TimeoutError:
        print("\n  TIMEOUT! Crew took too long. Moving on.")

    return None


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  ASYNC CREWS — 3 Patterns")
    print("=" * 50)
    print()
    print("  1. Basic async     — kickoff_async()")
    print("  2. Parallel crews  — 3 clusters checked at once")
    print("  3. With timeout    — cancel slow crews")
    print()

    # Run one at a time — comment/uncomment:
    asyncio.run(example_1_basic_async())
    # asyncio.run(example_2_parallel_crews())
    # asyncio.run(example_3_async_with_timeout())

    print("\n  Done! Uncomment other examples to try them.")
    
    print("\n" + "=" * 50)
    print("  ASYNC CREWS — 3 Patterns")
    print("=" * 50)
    print()
    print("  1. Basic async     — kickoff_async()")
    print("  2. Parallel crews  — 3 clusters checked at once")
    print("  3. With timeout    — cancel slow crews")
    print()

    # Run one at a time — comment/uncomment:
    asyncio.run(example_2_parallel_crews())
    # asyncio.run(example_2_parallel_crews())
    # asyncio.run(example_3_async_with_timeout())

    print("\n  Done! Uncomment other examples to try them.")