#!/usr/bin/env python3
"""End-to-end test: the packaged plugin in a real checkmk 2.3 against a real flowwler.

Manual, local test. Needs Docker, the Python standard library and a linux/amd64
flowwler binary in FLOWWLER_BIN. Creates one container, runs checkmk and the
daemon in it and removes it afterwards; set E2E_KEEP=1 to keep it for debugging.
"""

import json
import os
import secrets
import signal
import subprocess
import sys
from pathlib import Path

import daemon
from cmk_site import Site, docker, wait_for
from daemon import WORKDIR, Daemon

REPO = Path(__file__).resolve().parents[2]
OPEN_PORT, KEY_PORT = 9731, 9732
OPEN_HOST, KEY_HOST, STORE_HOST = "flowwler-open", "flowwler-key", "flowwler-store"
BAD_HOST = "flowwler-badkey"
OK, WARN, CRIT, UNKNOWN = 0, 1, 2, 3
AGENT = "local/share/check_mk/agents/special/agent_flowwler"

# Services of a daemon that has received no flows.
IDLE = {
    "flowwler Status": (OK, "(dry-run mode)"),
    "flowwler BGP Peer 127.0.0.2": (CRIT, "Session state:"),
    "flowwler BGP Peer 2001:db8::1": (CRIT, "Session state:"),
    "flowwler Notification Target broken-hook": (OK, "No delivery attempts yet"),
    "flowwler Prefix Source beta/url": (OK, "(1 IPv4 / 1 IPv6 routes)"),
    "flowwler Group alpha": (OK, "No active victims"),
    "flowwler Group beta": (OK, "No active victims"),
    "flowwler Mitigations": (OK, "No active mitigations"),
}
# The same daemon while it sees an attack from one IPv4 and one IPv6 router.
ATTACKED = {
    **IDLE,
    "flowwler Router 127.0.0.1": (OK, "Up (netflow"),
    "flowwler Router ::1": (OK, "Up (netflow"),
    "flowwler Notification Target broken-hook": (CRIT, "Last delivery failed:"),
    "flowwler Group alpha": (WARN, "1 active victim(s), worst phase: active"),
    "flowwler Mitigations": (OK, "1 active mitigation(s): 1 flowspec"),
}
ROUTERS = [name for name in ATTACKED if name.startswith("flowwler Router ")]


def step(text):
    print(f"==> {text}", flush=True)


def assert_services(results, expected):
    ours = {name: value for name, value in results.items() if name != "Check_MK"}
    problems = [f"missing: {name}" for name in expected.keys() - ours.keys()]
    problems += [f"unexpected: {name}" for name in ours.keys() - expected.keys()]
    for name in expected.keys() & ours.keys():
        (state, text), (got_state, got_text) = expected[name], ours[name]
        if got_state != state or text not in got_text:
            problems.append(f"{name}: expected {state} {text!r}, got {got_state} {got_text!r}")
    assert not problems, "\n".join(sorted(problems))


def install_plugin(site):
    step("build the MKP and install it with 'make install'")
    subprocess.run(["make", "-C", str(REPO), "build"], check=True)
    docker("exec", site.name, "mkdir", "-p", WORKDIR)
    for entry in ("Makefile", "build_mkp.py", "agents", "cmk_addons_plugins", "web", "tests"):
        docker("cp", str(REPO / entry), f"{site.name}:{WORKDIR}/")
    for package in REPO.glob("flowwler-*.mkp"):
        docker("cp", str(package), f"{site.name}:{WORKDIR}/")
    docker("exec", site.name, "chown", "-R", "cmk:cmk", WORKDIR)
    site.sh(f"make -C {WORKDIR} install")
    assert "Enabled" in site.sh("mkp list | grep '^flowwler '").stdout
    site.sh("test -f ~/local/share/check_mk/web/htdocs/images/icons/flowwler.png")
    step("validate all plugins with cmk-validate-plugins")
    site.sh("cmk-validate-plugins")


def configure(site, api_key):
    step("create hosts and agent rules through the REST API")
    site.create_password("flowwler_e2e", api_key)
    site.create_password("flowwler_e2e_wrong", secrets.token_urlsafe(16))

    def stored(ident):
        return ("api_key", {"api_key": ("cmk_postprocessed", "stored_password", (ident, ""))})

    explicit = (
        "api_key",
        {"api_key": ("cmk_postprocessed", "explicit_password", ("uuid-e2e", api_key))},
    )
    hosts = {
        OPEN_HOST: (OPEN_PORT, ("none", {})),
        KEY_HOST: (KEY_PORT, explicit),
        STORE_HOST: (KEY_PORT, stored("flowwler_e2e")),
        BAD_HOST: (KEY_PORT, stored("flowwler_e2e_wrong")),
    }
    for host, (port, auth) in hosts.items():
        site.create_host(host)
        site.create_agent_rule(
            host, {"scheme": "http", "port": port, "no_tls_verify": False, "auth": auth}
        )
    site.activate()


def wait_for_attack(site):
    step("send flows and wait for the daemon to detect the attack")

    def attacked():
        result = site.sh(f"cmk -d {OPEN_HOST}").stdout
        return all(
            marker in result
            for marker in ('"phase": "active"', '"type": "flowspec"', '"last_error"', '"::1"')
        )

    wait_for("the attack to show in the API", attacked)


def check_discovery_and_states(site):
    for host, expected in ((OPEN_HOST, ATTACKED), (KEY_HOST, IDLE), (STORE_HOST, IDLE)):
        step(f"discover and check {host}")
        site.sh(f"cmk -d {host} >/dev/null")  # fetch once so discovery has data
        site.discover(host, "fix_all")
        assert_services(site.check_now(host), expected)


def check_icon(site):
    step("flowwler services show the flowwler icon")
    page = site.view_html("flowwler-open")
    assert "flowwler Status" in page, "the service view did not render"
    assert "flowwler.png" in page, "no flowwler icon in the service view"


def check_wrong_key(site):
    step("a wrong API key makes the agent run fail")
    result = site.sh(f"cmk -d {BAD_HOST}", check=False)
    output = result.stdout + result.stderr
    assert result.returncode != 0 and "rejected the credentials" in output, output
    assert "<<<flowwler_status" not in output, output


def sample_command_lines(site, host):
    """Return every command line seen in the container while the agent of host runs.

    Uses "docker top", which also works when the amd64 image is emulated.
    """
    run = subprocess.Popen(
        ["docker", "exec", site.name, "su", "-", "cmk", "-c", f"cmk -d {host}"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    seen = set()
    while run.poll() is None:
        seen.update(docker("top", site.name, "-eww", "-o", "pid,args").stdout.splitlines())
    assert run.returncode == 0, f"cmk -d {host} failed"
    return seen


def check_key_not_in_process_list(site, keyed, api_key):
    for host in (KEY_HOST, STORE_HOST):
        step(f"the API key of {host} is not in any command line")
        # A suspended daemon keeps the agent waiting long enough to be seen.
        keyed.signal("STOP")
        docker(
            "exec", "-d", site.name, "sh", "-c",
            f"sleep 8; pkill -CONT -f 'flowwler -dry-run {keyed.config}'",
        )
        seen = sample_command_lines(site, host)
        agent = [line for line in seen if "agent_flowwler" in line and "--api-key-ref" in line]
        assert agent, "the agent process was not observed"
        assert not any(api_key in line for line in seen), "API key visible in a command line"
        configured = site.sh(f"cmk -D {host}").stdout
        assert "--api-key-ref" in configured and api_key not in configured
        print(f"    seen: {max(agent, key=len).split(maxsplit=1)[1]}")


def check_failed_endpoint(site):
    step("a failing endpoint turns its services UNKNOWN")
    # Point the installed agent at a path the daemon answers with 404.
    site.sh(f"sed -i 's|/api/v1/routers|/api/v1/e2e-missing|' {AGENT}")
    broken = {**ATTACKED, **{name: (UNKNOWN, "Fetch failed: HTTP Error 404") for name in ROUTERS}}
    assert_services(site.check_now(OPEN_HOST), broken)

    step("'add new services' during the failure keeps them")
    site.discover(OPEN_HOST, "new")
    assert_services(site.check_now(OPEN_HOST), broken)

    step("discovery reports them as vanished, and 'fix all' removes them")
    report = site.sh(f"cmk --check-discovery {OPEN_HOST}", check=False).stdout
    assert "vanished" in report.lower(), report
    site.discover(OPEN_HOST, "fix_all")
    remaining = {name: value for name, value in ATTACKED.items() if name not in ROUTERS}
    assert_services(site.check_now(OPEN_HOST), remaining)

    step("rediscovery after recovery brings them back")
    site.sh(f"sed -i 's|/api/v1/e2e-missing|/api/v1/routers|' {AGENT}")
    site.check_now(OPEN_HOST)
    site.discover(OPEN_HOST, "fix_all")
    assert_services(site.check_now(OPEN_HOST), ATTACKED)


def check_daemon_stopped(site, open_daemon):
    step("a stopped daemon makes 'Check_MK' CRIT")
    open_daemon.signal("TERM")
    wait_for(
        "the daemon to stop",
        lambda: site.sh(f"cmk -d {OPEN_HOST}", check=False).returncode != 0,
    )
    results = site.check_now(OPEN_HOST, only="Check_MK")
    assert results["Check_MK"][0] == CRIT, results["Check_MK"]

    step("a discovery while the daemon is down keeps the services")
    site.discover(OPEN_HOST, "fix_all")
    kept = site.check_now(OPEN_HOST, only="Check_MK").keys() - {"Check_MK"}
    assert kept == ATTACKED.keys(), sorted(kept)


def check_uninstall(site):
    step("'make uninstall' removes the package")
    site.sh(f"make -C {WORKDIR} uninstall")
    listed = site.sh("mkp list").stdout
    assert not any(line.startswith("flowwler ") for line in listed.splitlines()), listed


def run(site, binary):
    api_key = secrets.token_urlsafe(24)
    step(f"start checkmk in container {site.name}")
    site.start()
    install_plugin(site)
    step("start two flowwler daemons, one of them with an API key")
    daemon.prepare(site, binary)
    open_daemon = Daemon(site, OPEN_PORT, netflow_port=2055, bgp_port=1179)
    keyed = Daemon(site, KEY_PORT, netflow_port=2056, bgp_port=1180, api_key=api_key)
    open_daemon.start()
    keyed.start()
    configure(site, api_key)
    open_daemon.send_flows()
    wait_for_attack(site)
    check_discovery_and_states(site)
    check_icon(site)
    check_wrong_key(site)
    check_key_not_in_process_list(site, keyed, api_key)
    check_failed_endpoint(site)
    check_daemon_stopped(site, open_daemon)
    check_uninstall(site)


def main():
    # Turn SIGTERM (CI cancellation) into an exception so the container is removed.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    binary = daemon.binary_from_env()
    site = Site()
    try:
        run(site, binary)
    finally:
        if os.environ.get("E2E_KEEP"):
            print(f"Keeping container {site.name}")
        else:
            site.remove()
    print("E2E passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
