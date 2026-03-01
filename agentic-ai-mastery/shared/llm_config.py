import logging
logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)
"""
Centralized LLM config — change model HERE, all files use it.
"""
import os
from abc import ABC, abstractmethod
os.environ["OPENAI_API_KEY"] = "NA"

from crewai import LLM

class LLMFactory(ABC):
    @abstractmethod
    def get_llm(self):
        pass

class LLMImplement(LLMFactory):
    def get_llm(self, model="ollama/llama3.2", base_url="http://localhost:11434"):
        return LLM(model=model, base_url=base_url)

def get_llm(model="ollama/llama3.2", base_url="http://localhost:11434"):
    """Switch models in ONE place:
        get_llm()                       → llama3.2 (fast, free)
        get_llm("ollama/llama3.1:8b")  → better quality
        get_llm("ollama/mistral")      → mistral local
    """
    return LLM(model=model, base_url=base_url)

llm = LLMImplement().get_llm()