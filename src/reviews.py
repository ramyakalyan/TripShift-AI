"""Append-only local reviews. Never edits the benchmark or runs generation."""
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from src.evaluation import ROOT, load, read
from src.evaluation_report import quality

PRIVATE = ROOT/".tripshift"
OPTIONS = {"Claims":["Supported","Unsupported","Contradicted","Requires further review"],
           "Expected documents":["Approved","Needs correction","Requires further review"],
           "Answer relevance":["0","1","2"]}
FILES = {"Claims":"claim_review.csv","Expected documents":"label_review.csv","Answer relevance":"answer_review.csv"}


def tasks(group):
    rows = read(FILES[group])
    for r in rows:
        text = json.dumps([group,r["id"],r["question"],r.get("answer"),r.get("claim"),r.get("excerpt"),
                           r.get("documents"),r.get("facts"),r.get("source_url")],ensure_ascii=False)
        r["key"] = hashlib.sha256(text.encode()).hexdigest()
    return rows


class Reviews:
    def __init__(self,path=None):
        self.path = Path(path or PRIVATE/"reviews.db")

    def connect(self):
        self.path.parent.mkdir(exist_ok=True)
        db = sqlite3.connect(self.path,timeout=4)
        db.row_factory=sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS decisions (
            seq INTEGER PRIMARY KEY, task TEXT NOT NULL, choice TEXT, support TEXT,
            notes TEXT, recorded TEXT DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("CREATE TABLE IF NOT EXISTS publications (seq INTEGER, recorded TEXT DEFAULT CURRENT_TIMESTAMP)")
        db.execute("""CREATE TABLE IF NOT EXISTS drafts (
            task TEXT PRIMARY KEY, revision INTEGER, choice TEXT, support TEXT, notes TEXT)""")
        return db

    def drafts(self):
        with closing(self.connect()) as db:
            return {r["task"]:dict(r) for r in db.execute("SELECT * FROM drafts")}

    @staticmethod
    def check_version(db, key, revision, previous):
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("SELECT MAX(seq) FROM decisions WHERE task=?", (key,)).fetchone()[0]
        draft = db.execute("SELECT * FROM drafts WHERE task=?", (key,)).fetchone()
        if version != revision or (dict(draft) if draft else None) != previous:
            raise ValueError("This review changed in another session. Refresh before saving.")

    def draft(self, key, revision, previous, choice, support, notes):
        with closing(self.connect()) as db, db:
            self.check_version(db, key, revision, previous)
            if not any((choice, support, notes)):
                db.execute("DELETE FROM drafts WHERE task=?", (key,))
            else:
                db.execute("INSERT OR REPLACE INTO drafts VALUES (?,?,?,?,?)",
                           (key, revision, choice or "", support or "", notes[:1500]))

    def all(self,published=False):
        if not self.path.exists():
            return {}
        with closing(self.connect()) as db:
            where = "WHERE seq <= (SELECT MAX(seq) FROM publications)" if published else ""
            return {r["task"]:dict(r) for r in db.execute("SELECT * FROM decisions "+where+" ORDER BY seq")}

    def save(self,group,key,revision,choice,support="",notes="",*,draft=None):
        if choice not in OPTIONS[group]+[""] or support not in ("","Yes","No"):
            raise ValueError("Choose a listed review option.")
        if group!="Claims" or not choice:
            support=""
        with closing(self.connect()) as db, db:
            self.check_version(db, key, revision, draft)
            db.execute("DELETE FROM drafts WHERE task=?", (key,))
            db.execute("INSERT INTO decisions(task,choice,support,notes) VALUES (?,?,?,?)",
                       (key,choice,support,notes[:1500] if choice else ""))

    def publish(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM drafts LIMIT 1").fetchone():
                raise ValueError("Save or discard your drafts before updating results.")
            db.execute("INSERT INTO publications(seq) SELECT COALESCE(MAX(seq),0) FROM decisions")
        return self.metrics()

    def metrics(self):
        saved = self.all(published=True)
        m = load("performance_metrics.json")
        if not saved:
            return m
        claims,labels,answers = [tasks(g) for g in OPTIONS]
        for r in claims:
            decision = saved.get(r["key"])
            if decision:
                r.update(final_status=decision["choice"],citation_support=decision["support"])
        for r in answers:
            if r["key"] in saved:
                r["relevance_0_to_2"]=saved[r["key"]]["choice"]
        m.update(quality(claims,answers))
        m["labels"]=sum(saved.get(r["key"],{}).get("choice",r["status"])=="Approved" for r in labels)
        return m
