"""Server-side call: translate ruleset parameters into agent_flowwler CLI arguments."""

from collections.abc import Iterator

from cmk.server_side_calls.v1 import (
    HostConfig,
    SpecialAgentCommand,
    SpecialAgentConfig,
    noop_parser,
)


def _generate_flowwler_commands(
    params: dict, host_config: HostConfig
) -> Iterator[SpecialAgentCommand]:
    args: list = ["--hostname", host_config.primary_ip_config.address]
    args += ["--scheme", params.get("scheme", "http")]
    if "port" in params:
        args += ["--port", str(params["port"])]
    if params.get("no_tls_verify"):
        args.append("--no-tls-verify")

    auth_type, auth_params = params["auth"]
    if auth_type == "api_key":
        # A Secret is rendered by checkmk as "<id>:<password store file>", so
        # the key itself never appears in the process list.
        args += ["--api-key-ref", auth_params["api_key"]]

    yield SpecialAgentCommand(command_arguments=args)


special_agent_flowwler = SpecialAgentConfig(
    name="flowwler",
    parameter_parser=noop_parser,
    commands_function=_generate_flowwler_commands,
)
