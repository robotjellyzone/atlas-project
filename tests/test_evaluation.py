from atlas.evaluation.benchmark import run_benchmark


def test_benchmark_is_not_claiming_synthetic_ground_truth():
    import inspect
    source = inspect.getsource(run_benchmark)
    assert "root_cause_top1_accuracy" not in source
    assert "labelled incident" in source or "ground truth" in source
