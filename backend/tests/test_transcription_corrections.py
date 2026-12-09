import json
import subprocess
import sys

import pytest

from app.chunker import CHUNKED_DIR
from app.config import ACTIVE_CHUNKED_DIR, BACKEND_DIR
from app.transcription_corrections import make_version


def test_correction_builder_matches_published_version(tmp_path):
    if not (CHUNKED_DIR / "chunking_report.json").is_file() or not ACTIVE_CHUNKED_DIR.is_dir():
        pytest.skip("Generate the original chunks and transcription-v2 first.")
    output = tmp_path / "chunked"
    log = make_version(CHUNKED_DIR, output)
    assert len(log["changes"]) == 5 and log["unchanged_segment_ids"] == 174
    assert {change["pdf_page"] for change in log["changes"]} == {6, 16, 19}
    for path in output.iterdir():
        assert path.read_bytes() == (ACTIVE_CHUNKED_DIR / path.name).read_bytes()
    with pytest.raises(FileExistsError):
        make_version(CHUNKED_DIR, output)


def test_independent_v2_content_audit(tmp_path):
    if not ACTIVE_CHUNKED_DIR.is_dir():
        pytest.skip("Generate transcription-v2 first.")
    output = tmp_path / "audit.json"
    script = BACKEND_DIR / "audits" / "phase5" / "audit_corrections_v2.py"
    subprocess.run([sys.executable, "-B", str(script), str(output)], check=True, capture_output=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["record_status"] == {"PASS": 158, "FAIL": 0, "NEEDS MANUAL REVIEW": 4}
    assert report["verified_metadata_and_parent_links"] == 177
    assert report["maximum_model_word_pieces"] <= 256
    assert set(report["manual_review"]) == {"3.4.1", "5.5.1", "8.2.1", "9.3.1"}
