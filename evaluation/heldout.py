"""Freeze the intermediate retrieval pass. The current policy only removes requests."""
import hashlib
import json
from collections import Counter
from difflib import SequenceMatcher

from config.settings import DATA, EXPORT, ROOT
from ingestion.loaders.export import load
from retrieval.hybrid_retriever import Search
from retrieval.sparse_retriever import normalize
from retrieval.context_builder import build_context
from llm.evidence import candidates
from evaluation.comparison import EXTRA
from evaluation.generation_eval import CASES
from evaluation.judge_cases import CASES as JUDGE

BASE = ROOT / "experiments" / "heldout"
OUT = ROOT / "experiments" / "scope_v2"
DEV = ("eval.tsv", "eval-long.tsv", "dev-extra.tsv")


def split():
    train = [line.split("\t") for f in DEV for line in (DATA/f).read_text(encoding="utf8").splitlines()]
    test = [line.split("\t") for line in (DATA/"test.tsv").read_text(encoding="utf8").splitlines()]
    assert len(train) == 150 and len(test) == 50
    assert len(set(normalize(r[-1]) for r in train + test)) == 200
    seen = {k for k,q in train} | {k for q,keys,_ in CASES+EXTRA for k in keys} | {c[0] for c in JUDGE}
    seen_q = {normalize(q) for k,q in train} | {normalize(r[0]) for r in CASES+EXTRA} | {normalize(c[1]) for c in JUDGE}
    groups = Counter(k for k,_,q in test if k != "-")
    assert not set(groups) & seen and len(groups) == 20 and set(groups.values()) == {2}
    assert not {normalize(r[-1]) for r in test} & seen_q
    search = Search(load(), scope="v2")
    docs = {d["id"]: d["text"] for d in search.docs}
    assert {k for k,q in train} - {"-"} <= set(docs)
    rows = []
    for i,(key,ids,q) in enumerate(test):
        text = docs.get(key,"")
        units = candidates(text)
        ref = [units[int(v)-1] for v in ids.split(",")] if key != "-" else []
        retrieved = build_context(search,q)
        rows.append(dict(id=i+1,question=q,doc=key,reference=ref,context=text,
                         retrieved=[d["id"] for d in retrieved],
                         max_dev_overlap=round(max(SequenceMatcher(None,normalize(q),s).ratio() for s in seen_q),3)))
    return rows


def manifest():
    return {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in
            [EXPORT, *(DATA/n for n in (*DEV,"test.tsv"))]}


if __name__ == "__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    rows = split()
    frozen = dict(sha256=manifest(),rows=rows)
    file = OUT/"split.json"
    if file.exists() and json.loads(file.read_text(encoding="utf8")) != frozen:
        raise RuntimeError("Frozen split changed")
    file.write_text(json.dumps(frozen,ensure_ascii=False,indent=2),encoding="utf8")
    print(len(rows),max(r["max_dev_overlap"] for r in rows),
          sum(r["doc"] in r["retrieved"] for r in rows),sum(not r["retrieved"] for r in rows if r["doc"]=="-"))
