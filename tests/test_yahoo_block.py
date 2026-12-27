"""Once Yahoo rate-limits a run, later symbols must fail at once so their fallbacks run without waiting."""
import io
import os
import sys
import urllib.error

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
import sources as S  # noqa: E402


@pytest.fixture
def net(monkeypatch):
    calls, sleeps = [], []
    code = {"value": 429}

    def urlopen(req, timeout=None):
        calls.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, code["value"], "refused", {}, io.BytesIO(b""))
    monkeypatch.setattr(S.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(S.time, "sleep", sleeps.append)
    monkeypatch.setattr(S, "_yahoo_blocked", [False])
    return calls, sleeps, code


def test_rate_limited_once_means_not_asked_again(net):
    calls, sleeps, _ = net
    with pytest.raises(RuntimeError, match="429"):
        S.yahoo_daily("^GSPC", 0)
    assert len(calls) == 4 and sum(sleeps) == 20  # two tries on each host, no wait after the last try
    with pytest.raises(RuntimeError, match="429"):
        S.yahoo_daily("SPY", 0)
    assert len(calls) == 4 and sum(sleeps) == 20


def test_other_errors_do_not_block_the_next_symbol(net):
    calls, _, code = net
    code["value"] = 404
    for sym in ("OLD", "SPY"):
        with pytest.raises(RuntimeError):
            S.yahoo_daily(sym, 0)
    assert len(calls) == 4
