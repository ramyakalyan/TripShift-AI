"""Split one Phase 2 page at a time. Never cross citation boundaries."""
import csv
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from langchain_core.documents import Document
from langchain_text_splitters import TextSplitter

DATA = Path(__file__).resolve().parents[1] / "data"
PROCESSED = DATA / "processed"
KEYS = ("document_id", "activity_id", "name", "destination", "country", "category",
        "setting", "source_url", "retrieval_date", "currency", "title")
TARGET, OVERLAP = 200, 30


def load_pages():
    with (PROCESSED / "source_manifest.csv").open(encoding="utf-8-sig", newline="") as f:
        sources = {r["document_id"]: r for r in csv.DictReader(f) if r["status"] == "reviewed"}
    rows = json.loads((PROCESSED / "travel_documents.json").read_text("utf-8"))
    pages, seen = [], set()
    for row in rows:
        did = row["document_id"]
        meta = {k: row[k].strip() for k in KEYS}
        url = urlsplit(meta["source_url"])
        desc = row["description"].strip()
        if (did in seen or any(not v or v.lower() == "unknown" for v in meta.values())
                or len(desc.split()) < 5 or desc not in row["text"]
                or url.scheme != "https" or not url.hostname
                or any(sources.get(did, {}).get(k) != meta[k]
                       for k in ("source_url", "name", "activity_id", "retrieval_date"))
                or not row["text"].startswith(f"# {meta['name']} ({meta['destination']}, {meta['country']})\n")):
            raise ValueError(f"Invalid metadata, duplicate ID or missing source evidence: {did}")
        date.fromisoformat(meta["retrieval_date"])
        seen.add(did)
        pages.append(Document(id=did, page_content=row["text"], metadata=meta))
    if not pages:
        raise ValueError("Refusing to clear the index for an empty corpus")
    return pages


class TravelSplitter(TextSplitter):
    def __init__(self, model):
        super().__init__(chunk_size=min(TARGET, model.limit), chunk_overlap=OVERLAP,
                         length_function=model.count)
        self.model = model

    def split_text(self, text):
        return [part for part, _ in self.parts(text)]

    def parts(self, text):
        count = self.model.count
        if count(text) <= self._chunk_size:
            yield text, 0
            return
        title, *lines = text.splitlines()
        heading, body = title, []
        for line in lines:
            if line.startswith("#"):
                if body:
                    yield from self.pack(heading, body)
                heading, body = title + "\n" + line, []
            elif line.strip():
                body.append(line)
        if body:
            yield from self.pack(heading, body)

    def pack(self, heading, lines):
        count = self.model.count
        special = count("")
        def render(parts):
            return "\n".join([heading, *parts])

        # Phase 2 puts adjacent admission and entry terms on labelled lines.
        units = []
        for line in lines:
            if re.match(r"^(Adult price|Child price|Age restrictions|Family friendliness)", line):
                if units and re.match(r"^(Adult price|Child price|Age restrictions|Family friendliness)", units[-1]):
                    units[-1] += "\n" + line
                else:
                    units.append(line)
            elif count(render([line])) > self._chunk_size and ":" not in line:
                units.extend(re.split(r"(?<=[.!?])\s+", line))
            else:
                units.append(line)
        current, overlap = [], 0
        for unit in units:
            if count(render([unit])) > self.model.limit:
                raise ValueError(f"Review oversized indivisible fact in {heading}")
            if current and count(render(current + [unit])) > self._chunk_size:
                yield render(current), overlap
                tail = []
                for previous in reversed(current):
                    candidate = [previous, *tail]
                    if (count("\n".join(candidate)) - special > OVERLAP
                            or count(render(candidate + [unit])) > self._chunk_size):
                        break
                    tail = candidate
                current, overlap = tail, count("\n".join(tail)) - special
            current.append(unit)
        if current:
            yield render(current), overlap


def chunk_pages(pages, model):
    splitter = TravelSplitter(model)
    chunks = []
    for page in pages:
        parts = list(splitter.parts(page.page_content))
        if not parts:
            raise ValueError(f"No chunks for {page.id}")
        for index, (text, overlap) in enumerate(parts):
            cid = f"{page.id}-{index:03d}"
            tokens = model.count(text)
            if tokens > model.limit:
                raise ValueError(f"Overlong chunk {cid}")
            meta = dict(page.metadata, chunk_id=cid, token_count=tokens,
                        overlap_tokens=overlap, content_hash=hashlib.sha256(text.encode()).hexdigest())
            chunks.append(Document(id=cid, page_content=text, metadata=meta))
    return chunks
