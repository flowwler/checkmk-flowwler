"""Tests for the flowwler special agent."""

import sys
import types

import pytest


class _FakeResponse:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _fake_opener(payload: bytes):
    def _open(request, **kwargs):
        return _FakeResponse(payload)

    return _open


# --- pure helpers ------------------------------------------------------------


def _run_main_capturing_calls(agent, monkeypatch, argv):
    calls = []

    def fake_fetch(url, headers, opener=None, ssl_context=None):
        calls.append((url, headers))
        return {"status": "ok"}

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", *argv])
    assert agent.main() == 0
    return calls


def test_main_builds_base_url_and_omits_header_without_api_key(agent, monkeypatch, capsys):
    calls = _run_main_capturing_calls(agent, monkeypatch, ["--hostname", "10.0.0.5"])
    assert calls[0] == ("http://10.0.0.5:9731/health", {})


def test_main_uses_scheme_port_and_api_key(agent, monkeypatch, capsys):
    calls = _run_main_capturing_calls(
        agent,
        monkeypatch,
        ["--hostname", "flowwler.example", "--scheme", "https", "--port", "443",
         "--api-key", "secret"],
    )
    assert all(headers == {"X-API-Key": "secret"} for _url, headers in calls)
    assert calls[0][0] == "https://flowwler.example:443/health"


def test_fetch_json_parses_response(agent):
    opener = _fake_opener(b'{"status": "ok"}')
    result = agent.fetch_json("http://example/health", {}, opener=opener)
    assert result == {"status": "ok"}


def test_fetch_json_sends_headers(agent):
    captured = {}

    def opener(request, **kwargs):
        captured["value"] = request.get_header("X-API-Key")
        return _FakeResponse(b"{}")

    agent.fetch_json("http://example/x", {"X-API-Key": "secret"}, opener=opener)
    assert captured["value"] == "secret"


def test_fetch_json_raises_on_bad_json(agent):
    import json

    opener = _fake_opener(b"not json")
    try:
        agent.fetch_json("http://example/x", {}, opener=opener)
    except json.JSONDecodeError:
        pass
    else:
        raise AssertionError("expected JSONDecodeError")


# --- main() -------------------------------------------------------------------


def test_main_exits_1_when_health_unreachable(agent, monkeypatch, capsys):
    def fake_fetch(url, headers, opener=None, ssl_context=None):
        raise ConnectionError("refused")

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])

    exit_code = agent.main()

    assert exit_code == 1
    assert "ERROR" in capsys.readouterr().err


def test_main_emits_all_sections_on_success(agent, monkeypatch, capsys):
    responses = {
        "/health": {"status": "ok"},
        "/api/v1/status": {"version": "v1"},
        "/api/v1/routers": [],
        "/api/v1/bgp/peers": [],
        "/api/v1/notifications/targets": [],
        "/api/v1/prefix-sources": [],
        "/api/v1/groups": [],
        "/api/v1/mitigations": [],
    }

    def fake_fetch(url, headers, opener=None, ssl_context=None):
        for path, payload in responses.items():
            if url.endswith(path):
                return payload
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])

    exit_code = agent.main()
    out = capsys.readouterr().out

    assert exit_code == 0
    for section_name, _path in agent.ENDPOINTS:
        assert f"<<<{section_name}:sep(0)>>>" in out


def test_main_fetches_endpoints_concurrently(agent, monkeypatch, capsys):
    import time

    def fake_fetch(url, headers, opener=None, ssl_context=None):
        if url.endswith("/health"):
            return {"status": "ok"}
        time.sleep(0.05)
        if url.endswith("/api/v1/status"):
            return {"version": "v1"}
        return []

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])

    start = time.monotonic()
    exit_code = agent.main()
    elapsed = time.monotonic() - start

    assert exit_code == 0
    # Sequential fetching of 7 endpoints would take at least 0.35s.
    assert elapsed < 0.2


def test_main_degrades_single_endpoint_failure(agent, monkeypatch, capsys):
    def fake_fetch(url, headers, opener=None, ssl_context=None):
        if url.endswith("/health"):
            return {"status": "ok"}
        if url.endswith("/api/v1/routers"):
            raise TimeoutError("slow")
        if url.endswith("/api/v1/status"):
            return {"version": "v1"}
        return []

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])

    exit_code = agent.main()
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "WARNING" in captured.err
    assert '<<<flowwler_routers:sep(0)>>>\n{"_fetch_failed": "slow"}' in captured.out


# --- /health 503 and failed-section marker ---------------------------------------


def _http_error(code, body: bytes):
    import io
    import urllib.error

    return urllib.error.HTTPError("http://x/health", code, "err", {}, io.BytesIO(body))


def _ok_fetch(health):
    def fake_fetch(url, headers, opener=None, ssl_context=None):
        if url.endswith("/health"):
            if isinstance(health, Exception):
                raise health
            return health
        if url.endswith("/api/v1/status"):
            return {"version": "v1"}
        return []

    return fake_fetch


def test_main_503_with_json_body_continues_and_reports_unhealthy(agent, monkeypatch, capsys):
    import json

    body = json.dumps({"status": "unhealthy", "failing": ["bgp"]}).encode()
    monkeypatch.setattr(agent, "fetch_json", _ok_fetch(_http_error(503, body)))
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])

    exit_code = agent.main()
    out = capsys.readouterr().out

    assert exit_code == 0
    for section_name, _path in agent.ENDPOINTS:
        assert f"<<<{section_name}:sep(0)>>>" in out
    status_line = out.split("<<<flowwler_status:sep(0)>>>\n")[1].splitlines()[0]
    status = json.loads(status_line)
    assert status["version"] == "v1"
    assert status["_health"] == {"status": "unhealthy", "failing": ["bgp"]}


def test_main_healthy_status_carries_health_block(agent, monkeypatch, capsys):
    import json

    monkeypatch.setattr(agent, "fetch_json", _ok_fetch({"status": "ok"}))
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])
    agent.main()
    out = capsys.readouterr().out
    status = json.loads(out.split("<<<flowwler_status:sep(0)>>>\n")[1].splitlines()[0])
    assert status["_health"] == {"status": "ok"}


@pytest.mark.parametrize("error", [
    _http_error(503, b"upstream gone"),
    _http_error(503, b"[1, 2]"),
    _http_error(401, b'{"error": "unauthorized"}'),
    _http_error(500, b'{"status": "unhealthy"}'),
    ConnectionError("refused"),
])
def test_main_aborts_on_other_health_failures(agent, monkeypatch, capsys, error):
    monkeypatch.setattr(agent, "fetch_json", _ok_fetch(error))
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])

    assert agent.main() == 1
    captured = capsys.readouterr()
    assert "Cannot reach flowwler" in captured.err
    assert captured.out == ""


def test_main_status_fetch_failure_still_carries_health(agent, monkeypatch, capsys):
    import json

    def fake_fetch(url, headers, opener=None, ssl_context=None):
        if url.endswith("/health"):
            return {"status": "ok"}
        if url.endswith("/api/v1/status"):
            raise TimeoutError("slow")
        return []

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])
    agent.main()
    out = capsys.readouterr().out
    status = json.loads(out.split("<<<flowwler_status:sep(0)>>>\n")[1].splitlines()[0])
    assert status == {"_fetch_failed": "slow", "_health": {"status": "ok"}}


def test_fetch_failure_keeps_stderr_warning(agent, monkeypatch, capsys):
    def fake_fetch(url, headers, opener=None, ssl_context=None):
        if url.endswith("/health"):
            return {"status": "ok"}
        if url.endswith("/api/v1/groups"):
            raise ValueError("bad json")
        return []

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])
    agent.main()
    captured = capsys.readouterr()
    assert "WARNING: Failed to retrieve /api/v1/groups: bad json" in captured.err
    assert '{"_fetch_failed": "bad json"}' in captured.out


# --- API key from the checkmk password store ----------------------------------


@pytest.fixture
def password_store(monkeypatch):
    """Stand-in for cmk.utils.password_store, only present on a checkmk server."""
    lookups = []

    def lookup(pw_file, pw_id):
        lookups.append((str(pw_file), pw_id))
        if pw_id != "uuid1":
            raise ValueError(f"Password '{pw_id}' not found in {pw_file}")
        return "s3cret"

    store = types.ModuleType("cmk.utils.password_store")
    store.lookup = lookup
    utils = types.ModuleType("cmk.utils")
    utils.password_store = store
    cmk = types.ModuleType("cmk")
    cmk.utils = utils
    monkeypatch.setitem(sys.modules, "cmk", cmk)
    monkeypatch.setitem(sys.modules, "cmk.utils", utils)
    monkeypatch.setitem(sys.modules, "cmk.utils.password_store", store)
    return lookups


def test_api_key_ref_is_resolved_from_password_store(
    agent, monkeypatch, capsys, password_store
):
    calls = _run_main_capturing_calls(
        agent,
        monkeypatch,
        ["--hostname", "10.0.0.5", "--api-key-ref", "uuid1:/var/stored_passwords"],
    )
    assert password_store == [("/var/stored_passwords", "uuid1")]
    assert all(headers == {"X-API-Key": "s3cret"} for _url, headers in calls)


@pytest.mark.parametrize("ref", ["no-colon", "unknown:/var/stored_passwords"])
def test_unresolvable_api_key_ref_aborts_before_any_request(
    agent, monkeypatch, capsys, password_store, ref
):
    def fail_fetch(*args, **kwargs):
        raise AssertionError("no request expected")

    monkeypatch.setattr(agent, "fetch_json", fail_fetch)
    monkeypatch.setattr(
        sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5", "--api-key-ref", ref]
    )

    assert agent.main() == 1
    captured = capsys.readouterr()
    assert "ERROR: Cannot read the API key" in captured.err
    assert captured.out == ""


@pytest.mark.parametrize("code", [401, 403])
def test_rejected_credentials_abort_although_health_is_open(agent, monkeypatch, capsys, code):
    """The daemon serves /health without authentication, so only the API rejects a wrong key."""

    def fake_fetch(url, headers, opener=None, ssl_context=None):
        if url.endswith("/health"):
            return {"status": "ok"}
        raise _http_error(code, b"Unauthorized")

    monkeypatch.setattr(agent, "fetch_json", fake_fetch)
    monkeypatch.setattr(sys, "argv", ["agent_flowwler", "--hostname", "10.0.0.5"])

    assert agent.main() == 1
    captured = capsys.readouterr()
    assert "rejected the credentials" in captured.err
    assert captured.out == ""
