import sys
def check_imports():
    """checl all required packages are available"""
    packages={
        "crewai": "crewai",
        "langchain": "langchain",
        "langchain_ollama": "langchain-ollama",
        "langgraph": "langgraph",
        "pydantic": "pydantic",
        }
    
    all_good=True
    for module, package in packages.items():
        try:
            __import__(module)
        except ImportError:
            print(f"The module {module} is not imported successfully")
            all_good=False
    return all_good

def check_ollama():
    try:
        from langchain_ollama import Ollama, ChatOllama
        llm = ChatOllama(model="llama3.1", base_url="http://localhost:11434")
        response = llm.invoke("Say 'hello' in exactly one word.")
        return True
    except Exception as e:
        error_msg = str(e)
        if "Connection" in error_msg or "refused" in error_msg:
            print(f"   ❌ Ollama is not running!")
            print(f"      Start it with: ollama serve")
        elif "model" in error_msg.lower() or "not found" in error_msg.lower():
            print(f"   ❌ Model not found!")
            print(f"      Pull it with: ollama pull llama3.1")
        else:
            print(f"   ❌ Error: {e}")
        return False

def run_mini_crew():
    from crewai import Agent, Task, Crew, Process
    from langchain_ollama import ChatOllama
    llm = ChatOllama(model="llama3.1", base_url="http://localhost:11434", temperature=0.3)
    agent = Agent(
        role="Test Agent",
        goal="Confirm the system works",
        backstory="You are a test agent. Just say 'System operational!' and nothing else.",
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )
    task = Task(
        description="Confirm the system is operational. Respond with: System operational!",
        expected_output="System operational!",
        agent=agent,
    )
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    result = crew.kickoff()
    return True

if __name__ == "__main__":
    # Step 1: Check packages
    if not check_imports():
        print("\nFix missing packages first, then re-run.")
        sys.exit(1)
    print("✅ All required packages are installed.")
