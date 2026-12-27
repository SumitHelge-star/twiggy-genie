"""Probe live tool-calling latency & reliability on current free-tier models."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))
from app.core.config import settings  # noqa: E402


@tool
def search_restaurants(city: str, query: str = "", max_price: int = 500) -> str:
    """Search restaurants in a city with an optional dish query and max price in INR."""
    return f"Found 3 restaurants in {city}."


MSG = [HumanMessage(content="Search for spicy veg biryani in Bengaluru under 300 rupees using search_restaurants.")]


def probe(label: str, llm) -> None:
    t0 = time.perf_counter()
    try:
        r = llm.bind_tools([search_restaurants]).invoke(MSG)
        ms = int((time.perf_counter() - t0) * 1000)
        calls = getattr(r, "tool_calls", None) or []
        usage = getattr(r, "usage_metadata", None) or {}
        print(f"OK   [{label}] {ms}ms calls={[(c['name'], c['args']) for c in calls]} tokens={usage.get('total_tokens')}")
    except Exception as exc:
        ms = int((time.perf_counter() - t0) * 1000)
        print(f"FAIL [{label}] {ms}ms {type(exc).__name__}: {str(exc)[:180]}")


def main() -> None:
    print("=== GEMINI PROBES ===")
    for gm in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest"):
        probe(f"gemini:{gm}", ChatGoogleGenerativeAI(model=gm, google_api_key=settings.GEMINI_API_KEY, timeout=25, max_retries=0))

    print("\n=== GROQ PROBES ===")
    for qm in ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"):
        probe(f"groq:{qm}", ChatGroq(model=qm, groq_api_key=settings.GROQ_API_KEY, timeout=25, max_retries=0))

    print("\n=== OPENROUTER FREE PROBES ===")
    for om in ("google/gemma-4-26b-a4b-it:free", "nvidia/nemotron-3.5-lightning:free", "scaledown/toolcall:free", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"):
        probe(f"openrouter:{om}", ChatOpenAI(model=om, api_key=settings.OPENROUTER_API_KEY, base_url=settings.OPENROUTER_BASE_URL, timeout=25, max_retries=0))


if __name__ == "__main__":
    main()
