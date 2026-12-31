import json
from pathlib import Path

from atlas.evaluation.benchmark import run_benchmark

if __name__ == "__main__":
    result = run_benchmark()
    out = Path("artifacts")
    out.mkdir(exist_ok=True)
    (out / "olist_benchmark_results.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
