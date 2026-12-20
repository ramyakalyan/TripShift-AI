"""Build the minimal model context. URLs stay local."""
import json

from src.prompts import SYSTEM


def messages(question, preferences, refs):
    context = {cid: dict(name=ref["meta"]["name"], city=ref["meta"]["destination"],
                         setting=ref["meta"]["setting"], currency=ref["meta"]["currency"],
                         lines={i: line for i, line in enumerate(ref["lines"], 1)},
                         allowed_fit=list(ref["fits"])) for cid, ref in refs.items()}
    request = dict(question=question, preferences=preferences, references=context)
    return [("system", SYSTEM), ("human", json.dumps(request, ensure_ascii=False))]
