"""Retry failed cases once with spacing, preserving the original live report."""
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from time import monotonic, sleep

from app import gemini_evaluation as evaluation

original = evaluation.open_answer_generator


@contextmanager
def paced_open(*args, **kwargs):
    with original(*args, **kwargs) as pipeline:
        answer = pipeline.answer
        previous = None

        def paced_answer(question):
            nonlocal previous
            if previous is not None:
                sleep(max(0, 5.0 - (monotonic() - previous)))
            previous = monotonic()
            return answer(question)

        pipeline.answer = paced_answer
        yield pipeline


if __name__ == "__main__":
    source, destination = map(Path, sys.argv[1:])
    first = json.loads(source.read_text(encoding="utf-8"))
    ids = {r["id"] for r in first["rows"] if r["gemini_called"] and r["status"] != "answered"}
    if not ids:
        sys.exit("No unsuccessful API calls to retry.")
    evaluation.open_answer_generator = paced_open
    result = evaluation.live_eval(ids)
    result["retry_policy"] = "One explicit retry per previously unsuccessful Gemini call, starts at least 5 seconds apart."
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print({k: v for k, v in result.items() if k != "rows"})
