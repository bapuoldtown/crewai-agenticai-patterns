"""
Module 01: Hello Crew — Your First Multi-Agent System
=====================================================

CONCEPTS:
  - Agent: A persona with a role, goal, and backstory
  - Task:  A specific job assigned to an agent
  - Crew:  A team of agents working on tasks together

RUN:
  uv run python src/01_basics/hello_crew.py
"""

import sys
sys.path.insert(0, ".")

from crewai import Agent, Task, Crew, Process
from configs.llm_config import get_smart_llm


# ============================================================
# STEP 1: Create a LLM (Ollama running locally)
# ============================================================

llm = get_smart_llm()


# ============================================================
# STEP 2: Define Agents (who does the work?)
# ============================================================

researcher = Agent(
    role="Senior Research Analyst",
    goal="Find and summarize the most important information on a given topic",
    backstory="""You are an expert researcher with 15 years of experience 
    analyzing technology trends. You are thorough, precise, and always 
    back your findings with evidence.""",
    llm=llm,
    verbose=True,      # Print what the agent is thinking
    allow_delegation=False,  # This agent works alone (for now)
)

writer = Agent(
    role="Technical Content Writer",
    goal="Transform research findings into clear, engaging content",
    backstory="""You are a skilled technical writer who can take complex 
    topics and make them accessible. You write in a clear, concise style 
    with practical examples.""",
    llm=llm,
    verbose=True,
    allow_delegation=False,
)


# ============================================================
# STEP 3: Define Tasks (what needs to be done?)
# ============================================================

research_task = Task(
    description="""Research the topic: 'Benefits of event-driven architecture with Kafka'.
    
    Cover these points:
    1. What is event-driven architecture?
    2. Why Kafka for event streaming?
    3. Top 3 real-world use cases
    
    Keep it factual and concise.""",
    expected_output="A structured research summary with key findings, 3-5 paragraphs.",
    agent=researcher,
)

writing_task = Task(
    description="""Using the research findings provided, write a short blog post 
    about event-driven architecture with Kafka.
    
    Requirements:
    - Title + 3 sections
    - Include a practical example
    - End with a key takeaway
    - Keep it under 500 words""",
    expected_output="A well-formatted blog post, ready to publish.",
    agent=writer,
)


# ============================================================
# STEP 4: Create & Run the Crew
# ============================================================

crew = Crew(
    agents=[researcher, writer],
    tasks=[research_task, writing_task],
    process=Process.sequential,  # Tasks run one after another
    verbose=True,
)

if __name__ == "__main__":
    print("\n🚀 Starting your first CrewAI crew...\n")
    result = crew.kickoff()

    print("\n" + "=" * 60)
    print("📝 FINAL OUTPUT")
    print("=" * 60)
    print(result.raw)