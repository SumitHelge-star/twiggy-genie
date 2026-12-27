"""Verify live API connectivity, free-tier model availability, and tool calling.

NEVER prints or logs API keys.
"""
from __future__ import annotations

import sys
from pathlib import Path

import httpx
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.core.config import settings  # noqa: E402


@tool
def search_restaurants(city: str, query: str = "", max_price: int = 500) -> str:
    """Search restaurants in a city with an optional dish query and max price in INR."""
    return f"Found 3 restaurants in {city} matching '{query}' under ₹{max_price}."


def test_tool_call(label: str, llm) -> None:
    try:
        bound = llm.bind_tools([search_restaurants])
        resp = bound.invoke([HumanMessage(content="Search for spicy veg biryani in Bengaluru under 300 rupees using the search_restaurants tool.")])
        calls = getattr(resp, "tool_calls", None) or []
        usage = getattr(resp, "usage_metadata", None) or {}
        if calls:
            print(f"  TOOL CALL OK [{label}] -> name={calls[0]['name']} args={calls[0]['args']} usage={usage}")
        else:
            print(f"  TOOL CALL WARN [{label}] -> no tool_calls, content={str(resp.content)[:120]} usage={usage}")
    except Exception as exc:
        print(f"  TOOL CALL FAIL [{label}] -> {type(exc).__name__}: {str(exc)[:220]}")


def main() -> None:
    print("=== CONFIG PRESENCE (KEYS REDACTED) ===")
    print("LLM_PROVIDER:", settings.LLM_PROVIDER)
    print("GEMINI_API_KEY:", "SET" if settings.GEMINI_API_KEY else "MISSING", "| configured model:", settings.GEMINI_MODEL)
    print("GROQ_API_KEY:", "SET" if settings.GROQ_API_KEY else "MISSING", "| configured model:", settings.GROQ_MODEL)
    print("OPENROUTER_API_KEY:", "SET" if settings.OPENROUTER_API_KEY else "MISSING", "| configured model:", settings.OPENROUTER_MODEL)

    print("\n=== 1. GEMINI CONNECTIVITY & FLASH MODELS ===")
    gemini_models: list[str] = []
    if settings.GEMINI_API_KEY:
        r = httpx.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"key": settings.GEMINI_API_KEY},
            timeout=20,
        )
        print("HTTP", r.status_code)
        if r.status_code == 200:
            gemini_models = [
                m["name"].replace("models/", "")
                for m in r.json().get("models", [])
                if "flash" in m["name"].lower() and "generateContent" in m.get("supportedGenerationMethods", [])
            ]
            print("Available flash models:", gemini_models[:20])
        else:
            print("Error:", r.text[:250])

    print("\n=== 2. GROQ CONNECTIVITY & MODELS ===")
    groq_models: list[str] = []
    if settings.GROQ_API_KEY:
        r = httpx.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
            timeout=20,
        )
        print("HTTP", r.status_code)
        if r.status_code == 200:
            groq_models = sorted(m["id"] for m in r.json().get("data", []))
            print("Available models:", [m for m in groq_models if any(k in m.lower() for k in ("llama", "qwen", "gpt-oss", "mixtral", "gemma", "kimi"))][:25])
        else:
            print("Error:", r.text[:250])

    print("\n=== 3. OPENROUTER CONNECTIVITY & TOOL-CAPABLE FREE MODELS ===")
    or_tool_free: list[str] = []
    if settings.OPENROUTER_API_KEY:
        base = settings.OPENROUTER_BASE_URL.rstrip("/")
        r = httpx.get(
            f"{base}/models",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            timeout=25,
        )
        print("HTTP", r.status_code)
        if r.status_code == 200:
            data = r.json().get("data", [])
            for m in data:
                mid = m.get("id", "")
                params = m.get("supported_parameters") or []
                if ":free" in mid and "tools" in params:
                    or_tool_free.append(mid)
            or_tool_free.sort()
            print(f"Free tool-capable models ({len(or_tool_free)}):", or_tool_free[:25])
            print(f"Is configured OPENROUTER_MODEL ({settings.OPENROUTER_MODEL}) available & free-tool-capable?:", settings.OPENROUTER_MODEL in or_tool_free)
        else:
            print("Error:", r.text[:250])

    print("\n=== 4. LIVE TOOL-CALLING PROBES ===")
    if settings.GEMINI_API_KEY:
        from langchain_google_genai import ChatGoogleGenerativeAI
        for gm in [settings.GEMINI_MODEL]:
            llm = ChatGoogleGenerativeAI(
                model=gm,
                google_api_key=settings.GEMINI_API_KEY,
                temperature=0.0,
                timeout=20,
                max_retries=0,
            )
            test_tool_call(f"gemini:{gm}", llm)

    if settings.GROQ_API_KEY:
        from langchain_groq import ChatGroq
        for qm in [settings.GROQ_MODEL]:
            llm = ChatGroq(
                model=qm,
                groq_api_key=settings.GROQ_API_KEY,
                temperature=0.0,
                timeout=20,
                max_retries=0,
            )
            test_tool_call(f"groq:{qm}", llm)

    if settings.OPENROUTER_API_KEY:
        from langchain_openai import ChatOpenAI
        or_candidates = [settings.OPENROUTER_MODEL]
        if settings.OPENROUTER_MODEL not in or_tool_free and or_tool_free:
            # Pick a strong free tool-capable candidate too
            for pref in ("qwen", "llama-3.3", "gemini", "mistral", "gpt-oss", "stepfun", "nvidia", "deepseek"):
                match = next((m for m in or_tool_free if pref in m.lower()), None)
                if match and match not in or_candidates:
                    or_candidates.append(match)
                    break
        for om in or_candidates[:2]:
            llm = ChatOpenAI(
                model=om,
                api_key=settings.OPENROUTER_API_KEY,
                base_url=settings.OPENROUTER_BASE_URL,
                temperature=0.0,
                timeout=25,
                max_retries=0,
            )
            test_tool_call(f"openrouter:{om}", llm)


if __name__ == "__main__":
    main()
