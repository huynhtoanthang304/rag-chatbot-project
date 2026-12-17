"""Run in a separate RAGAS environment to isolate its dependencies."""
import json
import os
from pathlib import Path
from statistics import mean
import sys
os.environ["RAGAS_DO_NOT_TRACK"] = "true"
from ragas import SingleTurnSample
from ragas.metrics import NonLLMContextRecall

if __name__ == "__main__":
    source = Path(sys.argv[1])
    rows = json.loads(source.read_text(encoding="utf8"))["records"]
    metric = NonLLMContextRecall(threshold=0.99)
    scores = []
    for r in rows:
        if not r["reference_contexts"]:
            continue
        sample = SingleTurnSample(reference_contexts=r["reference_contexts"],
                                  retrieved_contexts=r["retrieved_contexts"])
        scores.append(float(metric.single_turn_score(sample)) if r["retrieved_contexts"] else 0.)
    result = dict(context_recall=mean(scores), threshold=metric.threshold, scores=scores)
    source.with_suffix(".ragas.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(result)
