"""Tests for the flowwler special-agent server-side-calls glue.

cmk.server_side_calls.v1 is not importable off a checkmk server, so these
use the stub installed by the load_server_side_calls fixture. The CLI flags
emitted by _generate_flowwler_commands are checked against the agent's own
parse_args().
"""

import sys

import pytest

from conftest import FakeHostConfig


@pytest.fixture(scope="module")
def ssc(load_server_side_calls):
    return load_server_side_calls("special_agent_flowwler")


def _commands(ssc, params, address="10.0.0.5"):
    return list(ssc._generate_flowwler_commands(params, FakeHostConfig(address)))


def test_params_reach_commands_function_unmodified(ssc):
    from cmk.server_side_calls.v1 import Secret

    secret = Secret(id=1)
    params = {"auth": ("api_key", {"api_key": secret})}
    parsed = ssc.special_agent_flowwler.parameter_parser(params)
    assert parsed["auth"][1]["api_key"] is secret
    assert secret.pass_safely is True


def test_api_key_is_passed_as_password_store_secret(ssc):
    from cmk.server_side_calls.v1 import Secret

    secret = Secret(id=1)
    params = {"scheme": "http", "auth": ("api_key", {"api_key": secret})}
    args = _commands(ssc, params)[0].command_arguments
    assert args[-2:] == ["--api-key-ref", secret]
    assert "--api-key" not in args


def test_generate_commands_none_auth_minimal(ssc):
    params = {"scheme": "http", "auth": ("none", {})}
    commands = _commands(ssc, params)
    assert len(commands) == 1
    assert commands[0].command_arguments == ["--hostname", "10.0.0.5", "--scheme", "http"]


def test_generate_commands_full_options(ssc):
    params = {
        "scheme": "https",
        "port": 9999,
        "no_tls_verify": True,
        "auth": ("api_key", {"api_key": "uuid1:/store"}),
    }
    args = _commands(ssc, params)[0].command_arguments
    assert args == [
        "--hostname",
        "10.0.0.5",
        "--scheme",
        "https",
        "--port",
        "9999",
        "--no-tls-verify",
        "--api-key-ref",
        "uuid1:/store",
    ]


def test_generate_commands_args_parse_through_agent_argparse(ssc, agent, monkeypatch):
    params = {
        "scheme": "https",
        "port": 9999,
        "no_tls_verify": True,
        "auth": ("api_key", {"api_key": "uuid1:/store"}),
    }
    args = _commands(ssc, params)[0].command_arguments

    monkeypatch.setattr(sys, "argv", ["agent_flowwler"] + args)
    parsed = agent.parse_args()

    assert parsed.hostname == "10.0.0.5"
    assert parsed.scheme == "https"
    assert parsed.port == 9999
    assert parsed.no_tls_verify is True
    assert parsed.api_key_ref == "uuid1:/store"


def test_generate_commands_minimal_args_parse_through_agent_argparse(ssc, agent, monkeypatch):
    params = {"scheme": "http", "auth": ("none", {})}
    args = _commands(ssc, params)[0].command_arguments

    monkeypatch.setattr(sys, "argv", ["agent_flowwler"] + args)
    parsed = agent.parse_args()

    assert parsed.hostname == "10.0.0.5"
    assert parsed.scheme == "http"
    assert parsed.port == 9731  # argparse default, not passed explicitly
    assert parsed.no_tls_verify is False
    assert parsed.api_key is None
    assert parsed.api_key_ref is None
