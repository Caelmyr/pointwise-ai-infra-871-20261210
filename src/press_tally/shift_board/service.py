from base64 import b64encode
from ..encoding import integer
from ..press_reports.service import read_reports, wire_record
from .board import Application, replay


def benchmark_batch(source,count):
    records = read_reports(source)['records']
    if not records:
        raise ValueError('there are no valid source packets to benchmark')
    prototypes = [{field:value for field,value in report.items() if field!='range'} for report in records]
    wire = b''.join(wire_record(dict(prototypes[i % len(prototypes)],seq=i)) for i in range(count))
    body = {'wire':b64encode(wire).decode(),'read_size':121}
    return lambda:read_reports(body),count


def benchmark_summary(observed):
    return {'records':len(observed['records']),'faults':len(observed['faults'])}


def benchmark(sample, size):
    from time import perf_counter_ns
    import tracemalloc

    integer(size, "size", 1, 250_000)
    run, item_count = benchmark_batch(sample, size)
    tracemalloc.start()
    try:
        durations = []
        for _ in range(9):
            started = perf_counter_ns()
            result = run()
            durations.append(perf_counter_ns() - started)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    total = sum(durations)
    return {
        "items_per_run": item_count,
        "runs": len(durations),
        "throughput_items_s": item_count * len(durations) * 1e9 / max(total, 1),
        "p95_ms": sorted(durations)[(95 * len(durations) + 99) // 100 - 1] / 1e6,
        "peak_bytes": peak,
        "summary": benchmark_summary(result),
    }
