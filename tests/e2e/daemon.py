"""Run real flowwler daemons inside the end-to-end test container."""

import os
import string
from pathlib import Path

from cmk_site import docker, wait_for

HERE = Path(__file__).resolve().parent
WORKDIR = "/tmp/flowwler-e2e"
PREFIX_PORT = 8099
ELF_X86_64 = (b"\x7fELF", 62)


def binary_from_env() -> Path:
    """The daemon to test against: FLOWWLER_BIN, a linux/amd64 flowwler binary."""
    value = os.environ.get("FLOWWLER_BIN")
    if not value:
        raise SystemExit("Set FLOWWLER_BIN to a linux/amd64 flowwler binary (see README).")
    path = Path(value)
    if not path.is_file():
        raise SystemExit(f"FLOWWLER_BIN: no such file: {path}")
    with path.open("rb") as handle:
        header = handle.read(20)
    if header[:4] != ELF_X86_64[0] or int.from_bytes(header[18:20], "little") != ELF_X86_64[1]:
        raise SystemExit(f"FLOWWLER_BIN is not a linux/amd64 binary: {path}")
    return path


def _write(site, path, content):
    docker("exec", "-i", site.name, "sh", "-c", f"cat > {path}", stdin=content)


def prepare(site, binary):
    docker("cp", str(binary), f"{site.name}:{WORKDIR}/flowwler")
    docker("exec", site.name, "chmod", "755", f"{WORKDIR}/flowwler")
    # A prefix list for the daemon's URL import, so a prefix source exists.
    docker("exec", site.name, "mkdir", "-p", f"{WORKDIR}/prefixes")
    _write(site, f"{WORKDIR}/prefixes/prefixes.txt", "192.0.2.0/26\n2001:db8:2::/48\n")
    docker(
        "exec", "-d", site.name, "python3", "-m", "http.server", str(PREFIX_PORT),
        "--bind", "127.0.0.1", "--directory", f"{WORKDIR}/prefixes",
    )
    _wait_http(site, f"http://127.0.0.1:{PREFIX_PORT}/prefixes.txt")


def _wait_http(site, url):
    wait_for(
        url,
        lambda: docker("exec", site.name, "curl", "-sf", url, check=False).returncode == 0,
        timeout=60,
    )


class Daemon:
    def __init__(self, site, http_port, netflow_port, bgp_port, api_key=""):
        self.site = site
        self.http_port = http_port
        self.netflow_port = netflow_port
        self.config = f"{WORKDIR}/flowwler-{http_port}.yaml"
        template = string.Template((HERE / "flowwler.yaml").read_text())
        _write(
            site,
            self.config,
            template.substitute(
                http_port=http_port,
                netflow_port=netflow_port,
                bgp_port=bgp_port,
                grpc_port=50000 + http_port % 1000,
                prefix_port=PREFIX_PORT,
                api_key=api_key,
                workdir=WORKDIR,
            ),
        )

    def start(self):
        docker(
            "exec", "-d", self.site.name, "sh", "-c",
            f"exec {WORKDIR}/flowwler -dry-run {self.config} >{self.config}.log 2>&1",
        )
        try:
            _wait_http(self.site, f"http://127.0.0.1:{self.http_port}/health")
        except TimeoutError:
            log = docker("exec", self.site.name, "tail", "-20", f"{self.config}.log").stdout
            raise RuntimeError(f"flowwler did not start:\n{log}") from None

    def signal(self, name):
        docker("exec", self.site.name, "pkill", f"-{name}", "-f", f"flowwler -dry-run {self.config}")

    def send_flows(self):
        docker(
            "exec", "-d", self.site.name,
            "python3", f"{WORKDIR}/tests/e2e/send_flows.py", str(self.netflow_port),
        )
