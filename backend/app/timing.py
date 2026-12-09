"""Request-local timings without collecting questions or credentials."""

from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

timings = ContextVar("request_timings", default=None)


@contextmanager
def measure(stage):
    values = timings.get()
    if values is None:
        yield
        return
    started = perf_counter()
    try:
        yield
    finally:
        values[stage] = values.get(stage, 0.0) + (perf_counter() - started) * 1000
