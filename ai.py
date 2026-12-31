"""Plain-language explanation of a plan via the Pollinations text API."""
from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

URL = "https://gen.pollinations.ai/v1/chat/completions"
MODEL = os.getenv("POLLINATIONS_MODEL", "community/YoannDev90/vercel-nemotron-3.5-lightning:free")

SYSTEM = (
    "You explain the schedule of a home battery on a Dutch dynamic electricity contract. "
    "Write for a smart teenager: friendly, short, no jargon. Use only numbers present in the data, never invent any. "
    "Prices are in ct/kWh. You only explain, you never change the plan. "
    "Reply in exactly this format and nothing else:\n"
    "Verdict: <one sentence, max 20 words>\n"
    "- <reason 1>\n- <reason 2>\n- <reason 3>\n"
    "Watch: <one short sentence about the biggest risk or uncertainty>"
)


def context(plan: dict[str, Any]) -> dict[str, Any]:
    keys = ("verdict", "headline", "soc", "target_soc", "need_kwh", "stats", "avg_low", "avg_high",
            "spread", "saving_eur", "solar", "charge", "discharge", "why")
    return {k: plan.get(k) for k in keys}


async def explain(plan: dict[str, Any]) -> str:
    key = os.getenv("POLLINATIONS_API_KEY")
    if not key:
        raise RuntimeError("POLLINATIONS_API_KEY is not set on the server.")
    body = {
        "model": MODEL, "temperature": 0.3, "max_tokens": 1400,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": json.dumps(context(plan), ensure_ascii=False)}],
    }
    async with httpx.AsyncClient(timeout=50) as client:
        r = await client.post(URL, json=body, headers={"Authorization": f"Bearer {key}"})
    if r.status_code != 200:
        raise RuntimeError(f"AI service answered {r.status_code}: {r.text[:140]}")
    text = (r.json()["choices"][0]["message"].get("content") or "").strip()
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    if not text:
        raise RuntimeError("AI returned an empty answer.")
    return text
