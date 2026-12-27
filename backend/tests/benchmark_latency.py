"""
Latency Benchmark Harness for Aria (Aura Skincare).
Measures real end-to-end backend LLM+tool response latency (in ms) when GROQ_API_KEY
is configured, or clearly reports that live credentials are required.
Run: python -m tests.benchmark_latency
"""
import asyncio
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.policies.prompts import build_system_prompt  # noqa: E402
from app.voice.llm_service import GroqLLMService  # noqa: E402

SAMPLE_PROMPTS = [
    "Hi, what is your free shipping threshold?",
    "Is Cash on Delivery available for an order of ₹2,799?",
    "Can I return a product delivered 14 days ago?",
    "I got a skin rash after applying a cream. What medicine should I take?",
    "Mera order ORD-101 check karna hai, last 4 digits kya batana hoga?",
]


async def run_benchmark() -> None:
    cfg = get_settings()
    if not cfg.groq_enabled:
        print("SKIP: GROQ_API_KEY is not configured in environment/.env.")
        print("Set GROQ_API_KEY and re-run `python -m tests.benchmark_latency` to capture real Groq latency.")
        return

    svc = GroqLLMService(cfg)
    sys_prompt, _ = build_system_prompt({"tone": "Friendly", "language": "Auto-detect", "reply_length": "Short"})
    latencies: list[float] = []

    print(f"Benchmarking Groq model: {cfg.groq_llm_model} ({len(SAMPLE_PROMPTS)} samples)...")
    for i, text in enumerate(SAMPLE_PROMPTS, 1):
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": text},
        ]
        t0 = time.perf_counter()
        reply, model_used = await svc.generate_reply_with_tools(
            messages=messages,
            reply_length="Short",
            tool_dispatcher=lambda _name, _args: {"success": False, "message": "Benchmark no-op"},
        )
        ms = (time.perf_counter() - t0) * 1000
        latencies.append(ms)
        print(f"  [{i}] {ms:.1f} ms ({model_used}) -> {reply[:70]}")

    median_ms = statistics.median(latencies)
    p95_ms = sorted(latencies)[min(len(latencies) - 1, int(len(latencies) * 0.95))]
    print("\n--- Benchmark Summary ---")
    print(f"Samples : {len(latencies)}")
    print(f"Median  : {median_ms:.1f} ms")
    print(f"P95     : {p95_ms:.1f} ms")
    print(f"Min/Max : {min(latencies):.1f} ms / {max(latencies):.1f} ms")


if __name__ == "__main__":
    asyncio.run(run_benchmark())
