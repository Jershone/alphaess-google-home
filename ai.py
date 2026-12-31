"""Plain-language explanation of a plan via the Pollinations text API, with fallbacks."""
from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

URL = "https://gen.pollinations.ai/v1/chat/completions"
MODEL = os.getenv("POLLINATIONS_MODEL", "community/YoannDev90/vercel-nemotron-3.5-lightning:free")
FALLBACKS = ("openai-fast", "openai")

SYSTEM = (
    "You explain the schedule of a home battery on a Dutch dynamic electricity contract. "
    "The owner wants the house powered by the battery, never the grid, and wants to charge to full in cheap hours "
    "(prices below the day's average). Write for a smart teenager: friendly, short, no jargon. "
    "Use only numbers present in the data, never invent any. Prices are in ct/kWh. "
    "You only explain, you never change the plan. "
    "Reply in exactly this format and nothing else:\n"
    "Verdict: <one sentence, max 20 words>\n"
    "- <reason 1>\n- <reason 2>\n- <reason 3>\n"
    "Watch: <one short sentence about the biggest risk or uncertainty>"
)


def context(plan: dict[str, Any]) -> dict[str, Any]:
    keys = ("verdict", "headline", "soc", "target_soc", "need_kwh", "stats", "day_avgs", "avg_low", "avg_high",
            "spread", "saving_eur", "solar", "charge", "discharge", "why")
    return {k: plan.get(k) for k in keys}


def _clean(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    return re.sub(r"</?think>", "", text).strip()


def built_in(plan: dict[str, Any], problem: str) -> str:
    why = [w for w in plan.get("why", []) if w][:3]
    lines = [f"Verdict: {plan.get('headline') or 'No plan yet.'}"]
    lines += [f"- {w}" for w in why]
    lines.append(f"Watch: the AI model could not answer ({problem[:110]}), this is the built-in summary.")
    return "\n".join(lines)


async def _ask(client: httpx.AsyncClient, key: str, model: str, plan: dict[str, Any], timeout: float) -> str:
    body = {
        "model": model, "temperature": 0.3, "max_tokens": 3000,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": json.dumps(context(plan), ensure_ascii=False)}],
    }
    r = await client.post(URL, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"{model}: HTTP {r.status_code} {r.text[:100]}")
    msg = (r.json().get("choices") or [{}])[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    text = _clean(content or "")
    if not text:
        raise RuntimeError(f"{model}: empty answer")
    return text


async def explain(plan: dict[str, Any]) -> str:
    key = os.getenv("POLLINATIONS_API_KEY")
    if not key:
        return built_in(plan, "POLLINATIONS_API_KEY is not set")
    errors: list[str] = []
    async with httpx.AsyncClient() as client:
        for i, model in enumerate((MODEL, *[m for m in FALLBACKS if m != MODEL])):
            try:
                return await _ask(client, key, model, plan, 40 if i == 0 else 30)
            except Exception as exc:
                errors.append(str(exc) or exc.__class__.__name__)
    return built_in(plan, "; ".join(errors))
