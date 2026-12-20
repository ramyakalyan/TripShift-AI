"""Rank fusion and evidence selection. Scores are ordering signals only."""
from src.metadata_filters import fallback, normalize, preferences, tokens


def fuse(semantic, keyword, constant=60):
    if constant < 0:
        raise ValueError("RRF constant must be nonnegative")
    merged = {}
    for method, ranking in (("semantic", semantic), ("bm25", keyword)):
        seen = set()
        for hit in ranking:
            cid = hit["chunk_id"]
            if cid in seen:
                continue
            seen.add(cid)
            row = merged.setdefault(cid, {"rrf": 0.0})
            row.update(hit)
            row["rrf"] += 1 / (constant + hit[method + "_rank"])
    ranked = sorted(merged.values(), key=lambda x: (-x["rrf"], x["chunk_id"]))
    for i, hit in enumerate(ranked, 1):
        hit["rrf_rank"] = i
    return ranked


def supported(hit, intent):
    meta = hit["metadata"]
    if intent["name"]:
        return meta["name"] == intent["name"]
    terms = set(tokens(hit["text"]))
    if intent["topic"]:
        if "marine" in intent["topic"]:
            return "marine" in terms or ("aquarium" in terms and "animal" in terms)
        return bool(intent["topic"] & (terms | {meta["category"]}))
    generic = {"family","child","indoor","outdoor","winter","storm","rain","heavy","summer",
               "cold","hot","heat","two","six","year","years","old","olds","during","free","price",
               "admission","cost","ticket","cad","usd","budget","under","below","up","most",
               "less","than","adult","per","attractions","attraction","fun","good","best",
               "dry","sunny","snow","weather","day","learn","educational","do","available",
               "much","fee","fees","pricing","good","today","tomorrow","please","like","local"}
    generic.update("appropriate suited friendly recommended alternative alternatives replace instead avoid swap suggest options".split())
    if intent["family"]:
        generic.update("aged age ages toddler preschool elementary young one three four five seven eight nine ten eleven twelve".split())
    if intent["price"]:
        generic.update("verified documented all visitors everyone general people public entry".split())
    specific = {t for t in intent["terms"] - generic if t.isalpha()}
    if specific:
        return bool(specific & terms)
    return True


def select(ranked, intent, activities, k):
    """Retain raw ranks. Use small preference bonuses and remove repeated evidence."""
    if k < 1:
        raise ValueError("top_k must be positive")
    pool = []
    for hit in ranked:
        if not supported(hit, intent):
            continue
        meta = hit["metadata"]
        activity = activities[meta["activity_id"]]
        tier, evidence = preferences(meta, activity, intent)
        if intent["family"] and "Family friendliness:" in hit["text"]:
            tier += 1
        if intent["family"] and "interactive" in hit["text"].casefold():
            tier += 1
        if not intent["name"] and not intent["price"] and intent["budget"] is None:
            # When recommending activities, prefer descriptions over ticket pages.
            if any(w in hit["text"].casefold() for w in ("ticket prices", "research center", "state id", "rebranded")):
                tier -= 1
        if intent["price"] or intent["budget"] is not None:
            if "Adult price (" not in hit["text"] and "Child price (" not in hit["text"]:
                continue
            if evidence["budget_status"] == "unverified":
                continue
            if intent["adult_price"] and "Adult price (" not in hit["text"]:
                continue
            if intent["child_price"] and ("Child price (" not in hit["text"] or "unknown" in evidence["child_price"].lower()):
                continue
        pool.append(dict(hit, evidence=evidence, preference=tier,
                         ordering_score=hit["rrf"] * (1 + 0.12*tier)))
    if not pool:
        if intent["price"] or intent["budget"] is not None:
            return [], fallback("pricing_unverified", "No matching verified admission in the requested currency and price scope.")
        return [], fallback("no_evidence", "No supporting passage for these constraints.")
    result, seen = [], []
    for hit in sorted(pool, key=lambda h: -h["ordering_score"]):
        terms = set(normalize(hit["text"]).split())
        if any(len(terms & old) / max(1, len(terms | old)) >= 0.8 for old in seen):
            continue
        seen.append(terms)
        result.append(dict(hit, final_rank=len(result)+1))
        if len(result) == k:
            break
    return result, None
