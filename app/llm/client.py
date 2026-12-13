import logging
import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
log = logging.getLogger("llm")

STATS = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "seconds": 0.0}
_client = None


def reset_stats():
    for k in STATS:
        STATS[k] = 0.0 if k == "seconds" else 0


def _get_client():
    global _client
    if _client is None:
        key = os.getenv("LLM_API_KEY")
        if not key:
            raise RuntimeError("LLM_API_KEY is missing in .env")
        _client = OpenAI(api_key=key, base_url=os.getenv("LLM_BASE_URL") or None)
    return _client


def chat(system, user, json_mode=True, max_retries=3):
    """Send one prompt, return the reply text. Temperature 0 for repeatable output."""
    model = os.getenv("LLM_MODEL")
    if not model:
        raise RuntimeError("LLM_MODEL is missing in .env")
    kwargs = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    effort = os.getenv("LLM_REASONING")
    if effort:
        kwargs["reasoning_effort"] = effort

    last_err = None
    for attempt in range(max_retries):
        start = time.time()
        try:
            resp = _get_client().chat.completions.create(**kwargs)
        except Exception as e:
            last_err = e
            if "reasoning_effort" in str(e) and "reasoning_effort" in kwargs:
                kwargs.pop("reasoning_effort")
                continue
            if json_mode and "response_format" in str(e):
                kwargs.pop("response_format", None)
                json_mode = False
                continue
            wait = 2 ** attempt
            log.warning("LLM call failed (%s), retrying in %ss", e, wait)
            time.sleep(wait)
            continue
        STATS["calls"] += 1
        STATS["seconds"] += time.time() - start
        if resp.usage:
            STATS["prompt_tokens"] += resp.usage.prompt_tokens or 0
            STATS["completion_tokens"] += resp.usage.completion_tokens or 0
        return resp.choices[0].message.content or ""
    raise RuntimeError(f"LLM call failed after {max_retries} tries: {last_err}")
