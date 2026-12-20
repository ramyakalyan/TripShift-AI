"""One-shot Phase 9 verification via the production graph, with a persistent five-call ceiling."""
from decimal import Decimal
import json
import requests
from src.phase9 import DIR, put, llm, build_graph, Retriever, cases, citation_checks, perf_counter, datetime, timezone

ORDER = ("Q25","Q26","Q02","Q01","Q03")


def run():
    DIR.mkdir(exist_ok=True)
    path = DIR/"runtime.json"
    catalog = requests.get("https://openrouter.ai/api/v1/models",timeout=15).json()["data"]
    approved = {}
    for name in llm.routes():
        info = next((v for v in catalog if v["id"]==name),None)
        if not info or not {"response_format","temperature","max_tokens"}<=set(info["supported_parameters"]):
            raise SystemExit("Missing structured response capabilities")
        prices = info["pricing"]
        if not {"prompt","completion"}<=prices.keys() or any(Decimal(x)!=0 for x in prices.values()):
            raise SystemExit("Unverified zero pricing")
        approved[name]=dict(pricing=prices,parameters=info["supported_parameters"],limit=llm.LIMITS.get(name,600))
    def reserve(name):
        if name not in approved:
            raise llm.ConfigurationError("Configuration changed")
        for i in range(5):
            try:
                with (DIR/f"reservation{i}.json").open("x") as f:
                    json.dump(dict(model=name,time=datetime.now(timezone.utc).isoformat()),f)
                return
            except FileExistsError:
                continue
        raise llm.ConfigurationError("Phase 9 limit reached")
    graph = build_graph(Retriever())
    dataset = {q["id"]:q["question"] for q in cases()}
    cache = json.loads(path.read_text(encoding="utf8")) if path.exists() else dict(routes=approved,requests=[])
    token = llm.reserve.set(reserve)
    try:
        for code in ORDER:
            if (DIR/"reservation4.json").exists():
                break
            if any(row["id"]==code for row in cache["requests"]):
                continue
            start = perf_counter()
            response = graph.invoke({"question":dataset[code]})["response"]
            elapsed = (perf_counter()-start)*1000
            response.update(id=code,ms=elapsed,checks=citation_checks(response))
            cache["requests"].append(response)
            put("runtime.json",cache)
            print(code,elapsed,[a["status"] for a in response["attempts"]],response["retrieval_only"],response["checks"],flush=True)
            if not response["attempts"] or response["attempts"][-1]["status"]=="rate_limited":
                break
    finally:
        llm.reserve.reset(token)


if __name__=="__main__":
    run()
