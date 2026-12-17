import json
from evaluation.heldout import BASE, OUT, manifest, split
from evaluation.model_report import paired, score, stats


def test_frozen_dataset():
    frozen = json.loads((OUT / "split.json").read_text(encoding="utf8"))
    assert frozen["sha256"] == manifest()
    assert frozen["rows"] == split()
    original = json.loads((BASE / "split.json").read_text(encoding="utf8"))
    def labels(snapshot):
        return [{k:v for k,v in row.items() if k != "retrieved"} for row in snapshot["rows"]]
    assert original["sha256"] == frozen["sha256"]
    assert labels(original) == labels(frozen)
    assert sum(bool(r["reference"]) for r in frozen["rows"]) == 40


def test_exact_evidence_counts_overselection():
    expected = ["Chờ một ngày."]
    one = score(expected, "Chờ một ngày.")
    many = score(expected, "Chờ một ngày. Thêm câu thừa.")
    assert one["f1"] == 1
    assert many["full"] and not many["exact"] and many["f1"] < 1
    assert score(expected, "")["f1"] == 0
    assert score(expected, "Chờ hai ngày.")["f1"] == 0


def test_oracle_not_counted_as_pipeline_hit_or_latency():
    test = [{"id":1,"question":"Q","doc":"target","reference":["X."],"retrieved":["wrong"]},
            {"id":2,"question":"O","doc":"-","reference":[],"retrieved":[]}]
    common = dict(id=1,cpu_seconds=2,generated=10,decode_s=0.5)
    run = dict(model="fake",load_s=1,peak_rss=2**30,
               provider={"details":{"quantization_level":"fake"},"size_vram":0},
               records=[dict(common,kind="live",seconds=1,raw="Y.",final="Y."),
                        dict(common,kind="oracle",seconds=20,raw="X.",final="X.")])
    result, rows = stats(run,test)
    assert result["raw_full"] == 1
    assert result["live_full"] == 0 and result["live_ok"] == 1
    assert result["p50_s"] == 1 and result["mean_cores"] == 2
    assert paired(rows,rows) == [0,0,0]
