from pathlib import Path

from eval.evaluate import run


def test_sample_dataset_runs_and_scores_perfectly():
    res = run(Path("eval/dataset.json"), None)
    assert res["flags"]["f1"] == 1.0, res["per_case"]
    assert res["normalisation"]["accuracy"] == 1.0
    assert res["citations_valid"] == 1.0
