"""A disposable checkmk site in Docker, driven through docker exec and the REST API."""

import json
import secrets
import subprocess
import time
import urllib.error
import urllib.request

# checkmk publishes amd64 images only; on arm64 hosts Docker emulates them.
IMAGE = (
    "checkmk/check-mk-raw:2.3.0p52"
    "@sha256:15357278248db2d79e5defc474540efa26819136c322a93f70348fb1e3d90410"
)
PLATFORM = "linux/amd64"
SITE = "cmk"
START_TIMEOUT = 600
STEP_TIMEOUT = 300


def docker(*args, stdin=None, check=True):
    result = subprocess.run(
        ["docker", *args], input=stdin, capture_output=True, text=True, timeout=START_TIMEOUT
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"docker {' '.join(args)} failed ({result.returncode}):\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result


def wait_for(what, probe, timeout=STEP_TIMEOUT):
    """Call probe() until it returns a truthy value and return that value."""
    deadline = time.monotonic() + timeout
    while True:
        value = probe()
        if value:
            return value
        if time.monotonic() > deadline:
            raise TimeoutError(f"Timed out waiting for {what}")
        time.sleep(2)


class Site:
    def __init__(self):
        self.name = f"flowwler-e2e-{secrets.token_hex(4)}"
        self.password = secrets.token_urlsafe(16)
        self.api = ""

    def start(self):
        docker(
            "run", "-d", "--name", self.name, "--platform", PLATFORM,
            "-e", f"CMK_PASSWORD={self.password}",
            "--tmpfs", f"/opt/omd/sites/{SITE}/tmp:uid=1000,gid=1000",
            "-p", "127.0.0.1::5000",
            IMAGE,
        )
        wait_for("the checkmk site to start", self._started, START_TIMEOUT)
        port = docker("port", self.name, "5000/tcp").stdout.split(":")[-1].strip()
        self.api = f"http://127.0.0.1:{port}/{SITE}/check_mk/api/1.0"

    def _started(self):
        state = docker("inspect", "-f", "{{.State.Running}}", self.name).stdout.strip()
        if state != "true":
            raise RuntimeError(f"container stopped:\n{self.logs()}")
        return "CONTAINER STARTED" in self.logs()

    def logs(self):
        result = docker("logs", self.name, check=False)
        return result.stdout + result.stderr

    def remove(self):
        docker("rm", "-f", "-v", self.name, check=False)

    def sh(self, command, stdin=None, check=True):
        """Run a shell command as the site user."""
        return docker(
            "exec", "-i", self.name, "su", "-", SITE, "-c", command, stdin=stdin, check=check
        )

    def view_html(self, host):
        """The GUI's service list of one host."""
        base = self.api.removesuffix("/api/1.0")
        request = urllib.request.Request(
            f"{base}/view.py?view_name=host&host={host}&site={SITE}",
            headers={"Authorization": f"Bearer cmkadmin {self.password}"},
        )
        with urllib.request.urlopen(request, timeout=STEP_TIMEOUT) as response:
            return response.read().decode()

    def request(self, method, path, body=None, headers=None):
        """One REST API call; returns the decoded body (None if empty)."""
        request = urllib.request.Request(
            f"{self.api}{path}",
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer cmkadmin {self.password}",
                "Accept": "application/json",
                "Content-Type": "application/json",
                **(headers or {}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=STEP_TIMEOUT) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            raise RuntimeError(f"{method} {path}: HTTP {exc.code}: {detail}") from exc
        return json.loads(raw) if raw else None

    def create_host(self, name):
        self.request(
            "POST",
            "/domain-types/host_config/collections/all",
            {
                "folder": "/",
                "host_name": name,
                "attributes": {
                    "ipaddress": "127.0.0.1",
                    "tag_agent": "special-agents",
                    "tag_snmp_ds": "no-snmp",
                },
            },
        )

    def create_agent_rule(self, host, value):
        self.request(
            "POST",
            "/domain-types/rule/collections/all",
            {
                "ruleset": "special_agents:flowwler",
                "folder": "/",
                "properties": {"disabled": False},
                "value_raw": repr(value),
                "conditions": {"host_name": {"match_on": [host], "operator": "one_of"}},
            },
        )

    def create_password(self, ident, value):
        self.request(
            "POST",
            "/domain-types/password/collections/all",
            {"ident": ident, "title": ident, "password": value, "owner": "admin", "shared": []},
        )

    def activate(self):
        try:
            run = self.request(
                "POST",
                "/domain-types/activation_run/actions/activate-changes/invoke",
                {"redirect": False, "sites": [SITE], "force_foreign_changes": True},
                {"If-Match": "*"},
            )
        except RuntimeError as exc:
            if "no changes to activate" in str(exc):
                return  # for example a discovery that found nothing new
            raise
        wait_for(
            "activation",
            lambda: not self.request("GET", f"/objects/activation_run/{run['id']}")[
                "extensions"
            ]["is_running"],
        )

    def discover(self, host, mode):
        """Run a service discovery ("new" or "fix_all") and activate the result.

        checkmk 2.3 handles these two modes within the request (only "refresh"
        starts a background job), based on the most recently fetched agent data.
        """
        self.request(
            "POST",
            "/domain-types/service_discovery_run/actions/start/invoke",
            {"host_name": host, "mode": mode},
        )
        self.activate()

    def _livestatus(self, query):
        return json.loads(self.sh("lq", stdin=f"{query}\nOutputFormat: json\n\n").stdout)

    def check_now(self, host, only=None):
        """Force a check of the host; return {service: (state, output)}.

        Waits until all services have new results, or only the one named by
        "only" (a failed agent run updates no other service).
        """
        since = int(time.time()) + 1
        wait_for("the next second", lambda: time.time() >= since)

        def fresh():
            now = int(time.time())
            self.sh(
                "lq", stdin=f"COMMAND [{now}] SCHEDULE_FORCED_SVC_CHECK;{host};Check_MK;{now}\n\n"
            )
            rows = self._livestatus(
                "GET services\n"
                "Columns: description state plugin_output last_check\n"
                f"Filter: host_name = {host}"
            )
            ours = [r for r in rows if r[0].startswith("flowwler") or r[0] == "Check_MK"]
            if not any(r[0].startswith("flowwler") for r in ours):
                return None
            if any(r[3] < since for r in ours if only in (None, r[0])):
                return None
            return {r[0]: (r[1], r[2]) for r in ours}

        return wait_for(f"fresh check results of {host}", fresh)
