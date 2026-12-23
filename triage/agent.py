"""The triage agent: a tool-calling loop on an OpenAI-compatible chat API."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

from pydantic import ValidationError

from triage.incident import Incident
from triage.prompt import SYSTEM_PROMPT, alert_batch_text
from triage.ticket import Ticket
from triage.tools import TOOL_SPECS, Toolbox

DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
MAX_TOOL_CALLS = 8
# Two slots stay free for submit_ticket: an incident has up to two faults and a
# run that spends all 8 calls investigating files nothing.
INVESTIGATION_LIMIT = MAX_TOOL_CALLS - 2
MAX_ROUNDS = 12


@dataclass
class Settings:
    model: str
    base_url: str = DEFAULT_BASE_URL
    api_key: str = field(default="", repr=False)
    price_in: float = 0.0  # US dollars per million prompt tokens
    price_out: float = 0.0  # US dollars per million completion tokens
    temperature: float = 0.2

    @classmethod
    def from_env(cls, model: str | None = None) -> "Settings":
        env = os.environ
        return cls(
            model=model or env.get("TRIAGE_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b"),
            base_url=env.get("TRIAGE_BASE_URL", DEFAULT_BASE_URL),
            api_key=env.get("TRIAGE_API_KEY") or env.get("NVIDIA_API_KEY", ""),
            price_in=float(env.get("TRIAGE_PRICE_IN", 0)),
            price_out=float(env.get("TRIAGE_PRICE_OUT", 0)),
        )


def make_client(settings: Settings):
    from openai import OpenAI

    return OpenAI(base_url=settings.base_url, api_key=settings.api_key, max_retries=8, timeout=120)


def run_agent(incident: Incident, settings: Settings, client=None) -> dict:
    """One run over one alert batch. Returns the tickets, the tool-call trace and the cost."""
    client = client or make_client(settings)
    toolbox = Toolbox(incident)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": alert_batch_text(incident.alerts)},
    ]
    tickets: list[dict] = []
    trace: list[dict] = []
    used = 0
    usage_in = usage_out = 0
    error = None
    nudged = False
    started = time.monotonic()
    try:
        for _ in range(MAX_ROUNDS):
            # Once the investigation budget is spent the model can only file tickets.
            specs = TOOL_SPECS if used < INVESTIGATION_LIMIT else [t for t in TOOL_SPECS if t["function"]["name"] == "submit_ticket"]
            resp = client.chat.completions.create(
                model=settings.model, messages=messages, tools=specs,
                temperature=settings.temperature, max_tokens=3000)
            if resp.usage:
                usage_in += resp.usage.prompt_tokens or 0
                usage_out += resp.usage.completion_tokens or 0
            msg = resp.choices[0].message
            calls = msg.tool_calls or []
            entry = {"role": "assistant", "content": msg.content or ""}
            if calls:
                entry["tool_calls"] = [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.function.name, "arguments": c.function.arguments}} for c in calls]
            messages.append(entry)
            if not calls:
                if tickets or nudged:
                    break
                nudged = True
                messages.append({"role": "user", "content": "Submit your tickets now with submit_ticket."})
                continue
            for c in calls:
                name = c.function.name
                try:
                    args = json.loads(c.function.arguments or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("arguments must be an object")
                except ValueError as e:
                    args, result = {}, {"error": f"arguments are not valid JSON: {e}"}
                else:
                    if used >= MAX_TOOL_CALLS:
                        result = {"error": "tool call budget used up (8 calls)"}
                    elif name != "submit_ticket" and used >= INVESTIGATION_LIMIT:
                        result = {"error": "investigation budget used up; call submit_ticket now"}
                    else:
                        used += 1
                        result = (_submit(incident, args, tickets) if name == "submit_ticket"
                                  else toolbox.call(name, args))
                trace.append({"tool": name, "args": args, "result": result})
                note = {"tool_calls_used": used, "tool_calls_limit": MAX_TOOL_CALLS}
                messages.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps({**result, **note})})
            if used >= MAX_TOOL_CALLS:
                break
    except Exception as e:  # a failed run is scored as a run with no tickets
        error = f"{type(e).__name__}: {e}"
    latency = time.monotonic() - started
    return {
        "incident": incident.id, "model": settings.model, "tickets": tickets, "trace": trace,
        "tool_calls": used, "final_message": messages[-1].get("content", "") if messages[-1]["role"] == "assistant" else "", "latency_s": round(latency, 2),
        "tokens_in": usage_in, "tokens_out": usage_out,
        "cost_usd": (usage_in * settings.price_in + usage_out * settings.price_out) / 1e6,
        "error": error,
    }


def _submit(incident: Incident, args: dict, tickets: list[dict]) -> dict:
    try:
        ticket = Ticket.model_validate(args)
    except ValidationError as e:
        return {"accepted": False, "errors": [f'{".".join(map(str, x["loc"]))}: {x["msg"]}' for x in e.errors()]}
    unknown = [fp for fp in ticket.alerts if fp not in incident.fingerprints]
    if unknown:
        return {"accepted": False, "errors": [f"unknown alert fingerprints: {unknown}"]}
    tickets.append(ticket.model_dump(mode="json"))
    return {"accepted": True, "ticket_number": len(tickets)}
