import csv
import json

from pathlib import Path

if not __package__ or __package__ in {"tests", "benchmarks"}:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ORM.database import get_engine
from ORM import repositories as optimized
from ORM.benchmarks import baseline

from ORM.benchmarks.benchmark_utils import benchmark


RESULTS_DIR = Path(__file__).resolve().parent / "results"


def normalize_output(value):

    if isinstance(value, dict):
        return {
            key: (
                sorted(item)
                if key in ("genres", "cast")
                and isinstance(item, list)
                else normalize_output(item)
            )
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            normalize_output(item)
            for item in value
        ]

    return value


def calculate_reduction(before, after):

    if before == 0:
        return 0

    return round(
        (before - after) / before * 100,
        2
    )


def save_csv(filename, results):

    path = RESULTS_DIR / filename

    with path.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )

        writer.writeheader()
        writer.writerows(results)


def run_comparison():
    get_engine()

    config_path = RESULTS_DIR / "scenario_config.json"

    with config_path.open(
        "r", encoding="utf-8"
    ) as file:

        scenarios = json.load(file)

    baseline_results = []
    optimized_results = []
    comparison_results = []
    consistency_results = []

    for scenario in scenarios:

        name = scenario["scenario"]
        function_name = scenario["function"]
        kwargs = scenario["kwargs"]

        baseline_function = getattr(
            baseline, function_name
        )

        optimized_function = getattr(
            optimized, function_name
        )

        print(f"\nBenchmarking: {name}")

        # =====================================
        # 1. Baseline Performance
        # =====================================

        before = benchmark(
            baseline_function,
            runs=10,
            warmup=2,
            **kwargs
        )

        baseline_results.append({
            "scenario": name,
            **before
        })

        # =====================================
        # 2. Optimized Performance
        # =====================================

        after = benchmark(
            optimized_function,
            runs=10,
            warmup=2,
            **kwargs
        )

        optimized_results.append({
            "scenario": name,
            **after
        })

        # =====================================
        # 3. Result Consistency
        # =====================================

        baseline_output = normalize_output(
            baseline_function(**kwargs)
        )

        optimized_output = normalize_output(
            optimized_function(**kwargs)
        )

        identical = baseline_output == optimized_output

        consistency_results.append({
            "scenario": name,
            "result_identical": identical
        })

        # =====================================
        # 4. Performance Comparison
        # =====================================

        query_reduction = calculate_reduction(
            before["average_queries"],
            after["average_queries"]
        )

        time_reduction = calculate_reduction(
            before["average_time_ms"],
            after["average_time_ms"]
        )

        median_reduction = calculate_reduction(
            before["median_time_ms"],
            after["median_time_ms"]
        )

        comparison_results.append({
            "scenario": name,
            "function": function_name,

            "baseline_queries": before["average_queries"],
            "optimized_queries": after["average_queries"],
            "query_reduction_pct": query_reduction,

            "baseline_avg_ms": before["average_time_ms"],
            "optimized_avg_ms": after["average_time_ms"],
            "average_time_reduction_pct": time_reduction,

            "baseline_median_ms": before["median_time_ms"],
            "optimized_median_ms": after["median_time_ms"],
            "median_time_reduction_pct": median_reduction,

            "result_identical": identical
        })

        print(
            f"Queries: "
            f"{before['average_queries']} -> "
            f"{after['average_queries']}"
        )

        print(
            f"Query reduction: {query_reduction}%"
        )

        print(
            f"Average time: "
            f"{before['average_time_ms']} -> "
            f"{after['average_time_ms']} ms"
        )

        print(
            f"Time reduction: {time_reduction}%"
        )

        print(f"Results identical: {identical}")

    # =====================================
    # 5. Export Results
    # =====================================

    save_csv(
        "baseline_remeasured.csv",
        baseline_results
    )

    save_csv(
        "optimized_results.csv",
        optimized_results
    )

    save_csv(
        "performance_comparison.csv",
        comparison_results
    )

    save_csv(
        "consistency_results.csv",
        consistency_results
    )

    passed = sum(
        result["result_identical"]
        for result in consistency_results
    )

    print("\n=====================================")
    print("ORM Optimization Evaluation")
    print("=====================================")

    print(f"Total scenarios: {len(scenarios)}")

    print(
        f"Consistency checks passed: "
        f"{passed}/{len(scenarios)}"
    )

    print(f"Results saved to: {RESULTS_DIR}")

    if passed != len(scenarios):
        raise AssertionError(
            "Some optimized outputs differ from baseline"
        )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=RESULTS_DIR)
    RESULTS_DIR = parser.parse_args().output_dir
    run_comparison()
