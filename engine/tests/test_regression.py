"""The engine (v12, 2026-11-23) must reproduce its published output exactly."""
import json, subprocess, sys, pathlib, tempfile
HERE = pathlib.Path(__file__).parent
FX = HERE / "fixtures"

def test_engine_reproduces_published_rows():
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([sys.executable, str(HERE.parent / "compute_signals.py"),
                        str(FX / "raw_2026-11-22_v11.json"), out, str(FX / "prev_signals_2026-11-22.json")],
                       check=True, capture_output=True)
        got = json.load(open(pathlib.Path(out) / "signals.json"))["rows"]
    want = json.load(open(FX / "expected_signals_2026-11-22_v12.json"))["rows"]
    assert got == want

def test_engine_sha_is_frozen():
    import hashlib
    sha = hashlib.sha256((HERE.parent / "compute_signals.py").read_bytes()).hexdigest()
    assert sha == "279d0c343f406c8756b6b071ca3ddf5e8e58568111005c5a8206d8a7bde689bd", \
        "compute_signals.py changed: the signal set is frozen. Refactor in a new module and keep this test passing."
