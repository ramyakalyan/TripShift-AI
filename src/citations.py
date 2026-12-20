"""Allow only known citation IDs, complete source lines, and supported fit labels."""
import json
import re
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cite: str
    lines: list[StrictInt] = Field(min_length=1, max_length=8)
    fit: str


def references(hits, prefs):
    refs = {}
    for n, hit in enumerate(hits, 1):
        meta = hit["metadata"]
        url = urlsplit(meta["source_url"])
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            continue
        if re.search(r"https?://|www\.|ignore .*instructions|system prompt|<[^>]+>|\]\(",
                     hit["text"], re.I):
            continue
        lines = [s for s in hit["text"].splitlines() if s.strip() and not s.startswith("#")]
        if not lines:
            continue
        fits = {"visit": "Consider this option for the experience described below."}
        if prefs.get("indoor") and meta["setting"] == "indoor":
            fits["indoor"] = "I’d consider this indoor option to reduce time outdoors."
        if prefs.get("family") and any(re.search(r"children|child price|family|families|playground", s, re.I) for s in lines):
            fits["family"] = "I’d consider this because the listing includes information for families."
        if any(re.search(r"interactive|exhibit|demonstration|gallery|scavenger hunt|educational|learn about",s,re.I) for s in lines):
            fits["learning"] = "I’d use this as a learning stop."
        if any(" price (" in s for s in lines):
            fits["price"] = "Check the documented admission terms before choosing."
        refs[f"[{n}]"] = dict(lines=lines, fits=fits, meta=meta)
    return refs


def validate(content, refs, prefs):
    try:
        plan = json.loads(content)
    except (TypeError, ValueError):
        return None
    if (not isinstance(plan, dict) or set(plan) - {"items", "clarify"}
            or type(plan.get("clarify",False)) is not bool
            or not isinstance(plan.get("items"), list) or len(plan["items"]) > 3):
        return None
    if plan.get("clarify") is True:
        return {"clarify": True}
    results, sources, blocks, used = [], [], [], set()
    for item in plan["items"]:
        try:
            choice = Choice.model_validate(item)
        except ValidationError:
            continue
        ref = refs.get(choice.cite)
        if not ref or choice.fit not in ref["fits"] or choice.cite in used:
            continue
        lines, meta = ref["lines"], ref["meta"]
        if any(i < 1 or i > len(lines) for i in choice.lines):
            continue
        facts = [lines[i-1] for i in dict.fromkeys(choice.lines)]
        if choice.fit == "family" and not any(re.search("children|child price|family|families|playground", s, re.I) for s in facts):
            continue
        if choice.fit == "learning" and not any(re.search("interactive|exhibit|demonstration|gallery|scavenger hunt|educational|learn about", s, re.I) for s in facts):
            continue
        price = prefs.get("price") or prefs.get("budget") is not None or choice.fit == "price"
        if price or any(" price (" in s for s in facts):
            if not any(" price (" in s for s in lines):
                continue
            # Avoid dropping conditions on a separate line from the price.
            facts = lines
        if prefs.get("hours") and not any(s.startswith("Opening hours:") for s in facts):
            continue
        used.add(choice.cite)
        rationale = ref["fits"][choice.fit]
        source = {k: meta[k] for k in ("title","source_url","document_id","chunk_id","retrieval_date")}
        sources.append(dict(id=choice.cite, **source))
        results.append(dict(name=meta["name"], citation=choice.cite, rationale=rationale,
                            facts=facts, setting=meta["setting"], currency=meta["currency"]))
        link = f"{choice.cite}({source['source_url']})"
        blocks.append(f"**{meta['name']}** {link}\n\nSuggestion — {rationale} {link}\n\n"
                      + "\n".join(f"- {fact} {link}" for fact in facts))
    if not results:
        return None
    return dict(answer="\n\n".join(blocks), recommended_activities=results,
                citations=sources, recommendation_rationale=[r["rationale"] for r in results])
