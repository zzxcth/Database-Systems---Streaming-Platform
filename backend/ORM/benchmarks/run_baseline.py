import csv
import json

from pathlib import Path

if not __package__ or __package__ in {"tests", "benchmarks"}:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ORM.database import get_engine
from ORM.benchmarks.benchmark_utils import benchmark
from ORM.benchmarks.scenarios import build_scenarios


RESULTS_DIR = Path(__file__).resolve().parent / "results"


def run_baseline():
    get_engine()

    RESULTS_DIR.mkdir(exist_ok=True)

    scenarios = build_scenarios()

    results = []
    scenario_config = []
    baseline_outputs = {}

    for scenario in scenarios:

        name = scenario["scenario"]
        function = scenario["function"]
        kwargs = scenario["kwargs"]

        print(f"\nBenchmarking: {name}")

        result = benchmark(
            function,
            runs=10,
            warmup=2,
            **kwargs
        )

        result = {
            "scenario": name,
            **result
        }

        results.append(result)

        scenario_config.append({
            "scenario": name,
            "function": function.__name__,
            "kwargs": kwargs
        })

        baseline_outputs[name] = function(**kwargs)

        print(
            f"Queries: {result['average_queries']} | "
            f"Average: {result['average_time_ms']} ms | "
            f"Median: {result['median_time_ms']} ms"
        )

    # Save performance results
    csv_path = RESULTS_DIR / "baseline_results.csv"

    with csv_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )

        writer.writeheader()
        writer.writerows(results)

    # Save scenario parameters
    config_path = RESULTS_DIR / "scenario_config.json"

    with config_path.open("w", encoding="utf-8") as file:
        json.dump(
            scenario_config,
            file,
            indent=4,
            ensure_ascii=False
        )

    # Save original function outputs
    outputs_path = RESULTS_DIR / "baseline_outputs.json"

    with outputs_path.open("w", encoding="utf-8") as file:
        json.dump(
            baseline_outputs,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nBaseline benchmark completed.")
    print(f"Results saved to: {RESULTS_DIR}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=RESULTS_DIR)
    RESULTS_DIR = parser.parse_args().output_dir
    run_baseline()
