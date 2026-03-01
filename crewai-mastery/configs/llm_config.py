

import os
os.environ["LITELLM_LOG"] = "ERROR"

import logging
logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)
logging.getLogger("litellm").setLevel(logging.CRITICAL)
logging.getLogger("httpx").setLevel(logging.CRITICAL)
logging.getLogger("httpcore").setLevel(logging.CRITICAL)

import warnings
warnings.filterwarnings("ignore", module="litellm")

import litellm
litellm.suppress_debug_info = True
litellm._logging._disable_debugging()

# ============================================================
# 🧠 MODEL REGISTRY — Pick your models here
# ============================================================
from crewai import LLM
from abc import ABC, abstractmethod

# Fast model — for simple tasks (classification, routing, formatting)
FAST_MODEL = "llama3.1"

# Smart model — for reasoning, analysis, writing
SMART_MODEL = "llama3.1"  # Change to "llama3.1:70b" if you have the RAM

# Code model — for code generation, debugging
CODE_MODEL = "codellama"  # or "deepseek-coder"

# Creative model — for writing, brainstorming
CREATIVE_MODEL = "mistral"

# Ollama base URL (default local)
OLLAMA_BASE_URL = "http://localhost:11434"

# ============================================================
# 🏭 LLM Factory — Creates configured LLM instances
# ============================================================
class LLMFactoryAbstract(ABC):
    @abstractmethod
    def create_llm(self, model_name: str, temperature: float=0.0, base_url: str = OLLAMA_BASE_URL):
        pass

class LLMFactory(LLMFactoryAbstract):
    def create_llm(self, model_name: str, temperature: float=0.7, base_url: str = OLLAMA_BASE_URL):
        return LLM(model=f"ollama/{model_name}", base_url=base_url, temperature=temperature)

def get_fast_llm(temperature: float = 0.3) -> LLM:
    """Quick model for simple tasks."""
    return LLMFactory().create_llm(model_name=FAST_MODEL, temperature=temperature)


def get_smart_llm(temperature: float = 0.7) -> LLM:
    """Powerful model for complex reasoning."""
    return LLMFactory().create_llm(model_name=SMART_MODEL, temperature=temperature)


def get_code_llm(temperature: float = 0.2) -> LLM:
    """Code-specialized model."""
    return LLMFactory().create_llm(model_name=CODE_MODEL, temperature=temperature)


def get_creative_llm(temperature: float = 0.9) -> LLM:
    """Creative writing model."""
    return LLMFactory().create_llm(model_name=CREATIVE_MODEL, temperature=temperature)

# ============================================================
# 🔍 Quick test
# ============================================================

if __name__ == "__main__":
    print("Testing Ollama connection...")
    llm = get_fast_llm()
    response = llm.call(messages=[{"role": "user", "content": "Say hello in one word."}])
    print(f"OK: {response}")
    #response = llm.invoke("Say 'hello' in one word.")
    #print(f"✅ Model responded: {response.content}")
    #print(f"   Using model: {FAST_MODEL}")