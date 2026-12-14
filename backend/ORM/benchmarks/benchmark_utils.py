from time import perf_counter
from statistics import mean, median

from sqlalchemy import event

from ORM.database import get_engine


class QueryCounter:

    def __init__(self):
        self.count = 0

    def before_cursor_execute(
        self,
        conn,
        cursor,
        statement,
        parameters,
        context,
        executemany
    ):
        self.count += 1

    def __enter__(self):
        self.count = 0

        event.listen(
            get_engine(),
            "before_cursor_execute",
            self.before_cursor_execute
        )

        return self

    def __exit__(self, exc_type, exc_value, traceback):
        event.remove(
            get_engine(),
            "before_cursor_execute",
            self.before_cursor_execute
        )


def benchmark(
    function,
    *args,
    runs=10,
    warmup=2,
    **kwargs
):
    if runs <= 0 or warmup < 0:
        raise ValueError("Invalid benchmark configuration")

    # Warm-up executions
    for _ in range(warmup):
        function(*args, **kwargs)

    execution_times = []
    query_counts = []

    # Measure execution time
    for _ in range(runs):

        start = perf_counter()

        function(*args, **kwargs)

        elapsed = perf_counter() - start

        execution_times.append(elapsed * 1000)

    # Measure SQL query count separately
    for _ in range(runs):

        with QueryCounter() as counter:
            function(*args, **kwargs)

        query_counts.append(counter.count)

    return {
        "function": function.__name__,
        "runs": runs,
        "warmup": warmup,
        "average_queries": mean(query_counts),
        "min_queries": min(query_counts),
        "max_queries": max(query_counts),
        "average_time_ms": round(
            mean(execution_times), 4
        ),
        "median_time_ms": round(
            median(execution_times), 4
        ),
        "min_time_ms": round(
            min(execution_times), 4
        ),
        "max_time_ms": round(
            max(execution_times), 4
        )
    }
