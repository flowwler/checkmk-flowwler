"""Shared test fixtures for the flowwler checkmk plugin.

Import handling:

1. The special agent ships as ``agents/special/agent_flowwler`` with no
   ``.py`` extension, so it is loaded by file path via importlib.

2. Check plugins import ``cmk.agent_based.v2``, which is only present on a
   checkmk server. Tests inject a minimal stub of that module into
   ``sys.modules`` so plugins can be imported and their glue exercised
   off-box.

3. Rulesets and server-side-calls glue import ``cmk.rulesets.v1`` and
   ``cmk.server_side_calls.v1``, likewise only present on a checkmk server.
   Tests inject minimal stubs of those too, mirroring the same technique.
"""

import importlib.machinery
import importlib.util
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENT_PATH = REPO_ROOT / "agents" / "special" / "agent_flowwler"
CHECK_DIR = REPO_ROOT / "cmk_addons_plugins" / "flowwler" / "agent_based"
RULESETS_DIR = REPO_ROOT / "cmk_addons_plugins" / "flowwler" / "rulesets"
SERVER_SIDE_CALLS_DIR = REPO_ROOT / "cmk_addons_plugins" / "flowwler" / "server_side_calls"


def _load_module_from_path(name: str, path: Path):
    # SourceFileLoader is required because the agent script has no .py
    # extension, which would otherwise yield a spec with no loader.
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def agent():
    """The special agent module (helpers + main(); main() is driven via monkeypatch)."""
    return _load_module_from_path("agent_flowwler", AGENT_PATH)


def _install_cmk_stub():
    """Install a minimal stand-in for cmk.agent_based.v2 used by the check plugins.

    The stub mirrors the real API *shapes* (State is an IntEnum 0..3; Result,
    Metric, Service record their kwargs) so tests can assert on what a plugin
    yields. It is not a behavioral mock of checkmk.
    """
    if "cmk.agent_based.v2" in sys.modules:
        return

    import dataclasses
    import enum

    mod = types.ModuleType("cmk.agent_based.v2")

    class State(enum.IntEnum):
        OK = 0
        WARN = 1
        CRIT = 2
        UNKNOWN = 3

    @dataclasses.dataclass
    class Result:
        state: State
        summary: str = ""
        details: str = ""
        notice: str = ""

    @dataclasses.dataclass
    class Metric:
        name: str
        value: float
        levels: object = None
        boundaries: object = None

    @dataclasses.dataclass
    class Service:
        item: object = None

    class _Registrable:
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)

    mod.State = State
    mod.Result = Result
    mod.Metric = Metric
    mod.Service = Service
    mod.AgentSection = _Registrable
    mod.CheckPlugin = _Registrable
    mod.CheckResult = object
    mod.DiscoveryResult = object
    mod.StringTable = list

    cmk_pkg = sys.modules.setdefault("cmk", types.ModuleType("cmk"))
    agent_based_pkg = sys.modules.setdefault(
        "cmk.agent_based", types.ModuleType("cmk.agent_based")
    )
    cmk_pkg.agent_based = agent_based_pkg
    agent_based_pkg.v2 = mod
    sys.modules["cmk.agent_based.v2"] = mod


CHECK_PACKAGE = "cmk.plugins.flowwler.agent_based"


def _load_check_module(name: str):
    """Load a check plugin as a submodule of its real package.

    Plugins import shared helpers relatively (``from ._common import ...``),
    so they must be loaded inside a package whose ``__path__`` is CHECK_DIR.
    """
    package = types.ModuleType(CHECK_PACKAGE)
    package.__path__ = [str(CHECK_DIR)]
    package = sys.modules.setdefault(CHECK_PACKAGE, package)
    full_name = f"{CHECK_PACKAGE}.{name}"
    spec = importlib.util.spec_from_file_location(full_name, CHECK_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def load_check():
    """Factory fixture: load_check("flowwler_status") -> the check plugin module."""
    _install_cmk_stub()
    cache: dict = {}

    def _load(name: str):
        if name not in cache:
            cache[name] = _load_check_module(name)
        return cache[name]

    return _load


class _Recordable:
    """Generic stand-in for a form-spec/rule-spec class: records its kwargs."""

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


class _TextWrapper:
    """Stand-in for Title/Help: both take one positional string."""

    def __init__(self, text):
        self.text = text

    def __repr__(self):
        return self.text


class _ValueWrapper:
    """Stand-in for DefaultValue: takes one positional value."""

    def __init__(self, value):
        self.value = value


def _install_rulesets_stub():
    """Install minimal stand-ins for cmk.rulesets.v1 (+ form_specs/rule_specs).

    Mirrors the real API *shapes* (Title/Help/DefaultValue wrap one value;
    Dictionary/DictElement/etc. record their kwargs as attributes) so tests
    can inspect the structure a ruleset module builds. Not a behavioral
    mock of checkmk's rule engine.
    """
    if "cmk.rulesets.v1" in sys.modules:
        return

    v1 = types.ModuleType("cmk.rulesets.v1")
    v1.Title = _TextWrapper
    v1.Help = _TextWrapper

    form_specs = types.ModuleType("cmk.rulesets.v1.form_specs")
    form_specs.Dictionary = _Recordable
    form_specs.DictElement = _Recordable
    form_specs.DefaultValue = _ValueWrapper
    form_specs.Integer = _Recordable
    form_specs.Password = _Recordable
    form_specs.BooleanChoice = _Recordable
    form_specs.SingleChoice = _Recordable
    form_specs.SingleChoiceElement = _Recordable
    form_specs.CascadingSingleChoice = _Recordable
    form_specs.CascadingSingleChoiceElement = _Recordable
    form_specs.ServiceState = _Recordable

    rule_specs = types.ModuleType("cmk.rulesets.v1.rule_specs")

    class Topic:
        NETWORKING = "networking"

    rule_specs.Topic = Topic
    rule_specs.HostAndItemCondition = _Recordable
    rule_specs.SpecialAgent = _Recordable
    rule_specs.CheckParameters = _Recordable

    v1.form_specs = form_specs
    v1.rule_specs = rule_specs

    cmk_pkg = sys.modules.setdefault("cmk", types.ModuleType("cmk"))
    rulesets_pkg = sys.modules.setdefault("cmk.rulesets", types.ModuleType("cmk.rulesets"))
    cmk_pkg.rulesets = rulesets_pkg
    rulesets_pkg.v1 = v1
    sys.modules["cmk.rulesets.v1"] = v1
    sys.modules["cmk.rulesets.v1.form_specs"] = form_specs
    sys.modules["cmk.rulesets.v1.rule_specs"] = rule_specs


def _install_server_side_calls_stub():
    """Install minimal stand-ins for cmk.server_side_calls.v1."""
    if "cmk.server_side_calls.v1" in sys.modules:
        return

    mod = types.ModuleType("cmk.server_side_calls.v1")

    class Secret:
        def __init__(self, id, format=None, pass_safely=True):
            self.id = id
            self.format = format
            self.pass_safely = pass_safely

    class SpecialAgentCommand:
        def __init__(self, command_arguments):
            self.command_arguments = command_arguments

    class SpecialAgentConfig:
        def __init__(self, name, parameter_parser, commands_function):
            self.name = name
            self.parameter_parser = parameter_parser
            self.commands_function = commands_function

    class HostConfig:
        """Real checkmk type is only used as a type hint here; unused by tests."""

    def noop_parser(params):
        return params

    mod.noop_parser = noop_parser
    mod.Secret = Secret
    mod.SpecialAgentCommand = SpecialAgentCommand
    mod.SpecialAgentConfig = SpecialAgentConfig
    mod.HostConfig = HostConfig

    cmk_pkg = sys.modules.setdefault("cmk", types.ModuleType("cmk"))
    ssc_pkg = sys.modules.setdefault(
        "cmk.server_side_calls", types.ModuleType("cmk.server_side_calls")
    )
    cmk_pkg.server_side_calls = ssc_pkg
    ssc_pkg.v1 = mod
    sys.modules["cmk.server_side_calls.v1"] = mod


@pytest.fixture(scope="session")
def load_ruleset():
    """Factory fixture: load_ruleset("check_params_flowwler_routers") -> the module."""
    _install_rulesets_stub()
    cache: dict = {}

    def _load(name: str):
        if name not in cache:
            cache[name] = _load_module_from_path(name, RULESETS_DIR / f"{name}.py")
        return cache[name]

    return _load


@pytest.fixture(scope="session")
def load_server_side_calls():
    """Factory fixture: load_server_side_calls("special_agent_flowwler") -> the module."""
    _install_server_side_calls_stub()
    cache: dict = {}

    def _load(name: str):
        if name not in cache:
            cache[name] = _load_module_from_path(name, SERVER_SIDE_CALLS_DIR / f"{name}.py")
        return cache[name]

    return _load


class FakeHostConfig:
    """Minimal duck-typed stand-in for cmk.server_side_calls.v1.HostConfig.

    _generate_flowwler_commands only reads host_config.primary_ip_config.address.
    """

    class _IPConfig:
        def __init__(self, address):
            self.address = address

    def __init__(self, address):
        self.primary_ip_config = self._IPConfig(address)
