"""OpenRouter adapter. No credentials enter graph state or callback payloads."""
from dataclasses import dataclass
from pathlib import Path
import re
import json
from time import sleep, perf_counter, time
from email.utils import parsedate_to_datetime
from contextvars import ContextVar

# Optional evaluation hook reserves one slot immediately before each network call.
reserve = ContextVar("reserve", default=None)
LIMITS = {"nvidia/nemotron-3.5-super-vl:free":3000, "liquid/lfm-3-1.7b:free":2000}

from dotenv import dotenv_values
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

DEFAULT = "google/gemma-4-31b-it:free"
ENV = Path(__file__).resolve().parents[1] / ".env"


@dataclass
class Completion:
    content: str
    model: str
    usage: dict | None = None
    cost_usd: float | None = None


class ConfigurationError(Exception):
    pass


def configuration():
    values = dotenv_values(ENV, interpolate=False)
    name = (values.get("OPENROUTER_MODEL") or DEFAULT).strip()
    if not re.fullmatch(r"[\w~-]+/[\w.-]+:free", name):
        raise ConfigurationError("Select a free OpenRouter model with JSON support.")
    key = (values.get("OPENROUTER_API_KEY") or "").strip()
    if not key:
        raise ConfigurationError("Add a replacement OpenRouter key to the private .env file.")
    return name, SecretStr(key)


def routes():
    primary = configuration()[0]
    other = (dotenv_values(ENV, interpolate=False).get("OPENROUTER_FALLBACK_MODEL") or "").strip()
    if other and not re.fullmatch(r"[\w~-]+/[\w.-]+:free",other):
        raise ConfigurationError("The fallback must be a free model.")
    return [primary] + ([other] if other and other!=primary else [])


class Truncated(Exception):
    pass


def complete(messages, *, free_model=None, output_limit=None):
    name, key = configuration()
    if free_model is not None:
        if not re.fullmatch(r"[\w~-]+/[\w.-]+:free", free_model):
            raise ConfigurationError("Only free models are supported.")
        name = free_model
    output_limit = output_limit or LIMITS.get(name,600)
    chat = ChatOpenAI(
        base_url="https://openrouter.ai/api/v1", api_key=key, model=name,
        temperature=0.1, max_tokens=output_limit, timeout=12, max_retries=0, use_responses_api=False,
        extra_body={"provider": {"allow_fallbacks": False, "require_parameters": True,
                                 "max_price": {"prompt": 0, "completion": 0}}},
    )
    if reserve.get():
        reserve.get()(name)
    msg = chat.invoke(messages, response_format={"type": "json_object"})
    if msg.response_metadata.get("finish_reason") in ("length","max_tokens"):
        raise Truncated
    usage = msg.usage_metadata or {}
    counts = {k: usage[k] for k in ("input_tokens", "output_tokens", "total_tokens")
              if isinstance(usage.get(k), int)}
    raw = msg.response_metadata.get("token_usage") or {}
    cost = raw.get("cost")
    return Completion(msg.content, name, counts or None,
                      cost if isinstance(cost, (float, int)) else None)


def retry_after(error):
    value = getattr(getattr(error,"response",None),"headers",{}).get("retry-after")
    if not value:
        return .6
    try:
        return max(.6,float(value))
    except ValueError:
        try:
            return max(.6,parsedate_to_datetime(value).timestamp()-time())
        except (ValueError,TypeError,OverflowError):
            return .6


def reliable(messages, valid, attempts):
    """One primary, then at most one explicit alternate. Never log provider payloads."""
    models = routes()
    for i,model in enumerate(models):
        start = perf_counter()
        record = dict(model=model,limit=LIMITS.get(model,600))
        delay = .6
        try:
            reply = complete(messages,free_model=model)
            record.update(usage=reply.usage,cost=reply.cost_usd)
            if not isinstance(reply.content,str) or not valid(reply.content):
                record["status"]="invalid"
            else:
                record["status"]="ok"
                return reply
        except ConfigurationError:
            raise
        except Exception as error:
            code = getattr(error,"status_code",None)
            kind = type(error).__name__
            if isinstance(error,Truncated) or kind=="LengthFinishReasonError":
                record["status"]="truncated"
            elif code==429:
                record["status"]="rate_limited"
            elif isinstance(error,TimeoutError) or kind=="APITimeoutError":
                record["status"]="timeout"
            else:
                record["status"]="api_error"
            if code:
                record["http_status"]=code
            if code in (401,402,403):
                break
            delay = retry_after(error)
        finally:
            if "status" in record:
                record["ms"]=round((perf_counter()-start)*1000,3)
                attempts.append(record)
        if delay>3:
            break
        if i+1<len(models):
            sleep(delay)
    return None
