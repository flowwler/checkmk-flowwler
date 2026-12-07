# flowwler checkmk plugin

checkmk plugin for [flowwler](https://flowwler.net), commercial software that detects DDoS
attacks from NetFlow, IPFIX and sFlow data and mitigates them via BGP FlowSpec or blackholing.
The plugin polls flowwler's REST API and reports daemon health and active mitigations as
checkmk services. It does not provide traffic-rate time series or attack history; use
flowwler's Prometheus `/metrics` endpoint for those.

Download the package from the [checkmk Exchange](https://exchange.checkmk.com/p/flowwler) or from
the [releases page](https://github.com/flowwler/checkmk-flowwler/releases).

## Requirements

| Component | Minimum version |
|-----------|----------------|
| checkmk | 2.3.0p52 (the tested version) |
| Python | 3.11+ |
| flowwler | v26.11.01 |

The special agent uses only the Python standard library (plus checkmk's own password store
module when an API key is configured).

## What it monitors

| Service | Item | Reports |
|---|---|---|
| **flowwler Status** | none | Version, uptime, dry-run mode; CRIT if the last config reload failed |
| **flowwler Router \<router\>** | flow exporter address | Up/down (CRIT by default when down), protocol, sampling rate |
| **flowwler BGP Peer \<neighbor\>** | BGP neighbor address | Session established/not (CRIT by default when not established), ASN, update counts |
| **flowwler Notification Target \<name\>** | target name | Delivery health (CRIT by default when the last attempt failed) |
| **flowwler Prefix Source \<group\>/\<source\>** | group + source | Freshness of the last successful IRR/NetBox/URL refresh (WARN 24h / CRIT 72h by default) |
| **flowwler Group \<name\>** | group name | Active-mitigation posture: victim count and worst phase (WARN by default when any victim is `active`, OK when only `hold-down`) |
| **flowwler Mitigations** | none | Global count of active mitigations, broken down by type and source (always OK, informational) |

All thresholds above (except **flowwler Status** and **flowwler Mitigations**, which use
fixed logic) are configurable via **Setup → Services → Service monitoring rules**.

## Behavior when flowwler is partly unavailable

The special agent polls flowwler's `/health` endpoint first.

- **Connection failure, or any non-2xx other than 503**: the whole agent run aborts
  (exit 1, no sections at all).
- **HTTP 503 with a JSON body** (`{"status":"unhealthy","failing":[...]}`): flowwler is
  reachable but one or more components are down. The agent keeps going and emits all
  sections; the health result is attached to the `flowwler_status` section, and
  **flowwler Status** goes **CRIT** with the failing components in its summary
  (`Unhealthy: failing components: bgp, ingest`). A 503 without a JSON object body still aborts.

A missing or wrong API key (401 or 403) also aborts the whole run. flowwler serves
`/health` without authentication, so this shows on the monitoring endpoints.

Once `/health` has answered, the 7 monitoring endpoints are fetched concurrently and
degrade independently. A failing endpoint (timeout, non-2xx, malformed JSON) logs a
`WARNING: Failed to retrieve <path>: <error>` line to the agent's stderr and emits a failure
marker (`{"_fetch_failed": "<error>"}`) for that section instead of an empty list. The
affected services go **UNKNOWN** with `Fetch failed: <error>` rather than looking like "no
entries"; every other service keeps reporting normally.

A failed section lists no items, so **a service discovery during such a failure considers the
affected Router, BGP Peer, Notification Target, Prefix Source and Group services vanished**.
They stay if you only add new services. "Remove vanished services", "Accept all" and a
periodic discovery rule that removes vanished services delete them; run the discovery again
once flowwler answers to get them back. **flowwler Status** and **flowwler Mitigations** are
not affected.

This is different when the whole agent run aborts (flowwler unreachable, key rejected): the
**Check_MK** service goes CRIT, and a discovery during that time keeps the services, based on
the data fetched last.

## Data notes

- **Routers**: flowwler omits `sampling_rate` when it is 0 (unknown); the service then shows
  `sampling unknown` instead of `sampling 1:0`.
- **Prefix sources**: a missing `last_refresh_at` or the zero timestamp
  `0001-01-01T00:00:00Z` both mean "never refreshed" and report UNKNOWN
  (`No successful refresh recorded`).
- **BGP peers**: the plugin reads the snake_case keys (`neighbor_address`, `peer_asn`,
  `session_state`, `established`, `sent_updates`, `received_updates`). Daemons older than
  v26.11.01 use PascalCase keys; such peers are ignored.

## Authentication

flowwler has no authentication by default. If an API key is configured on the daemon, select
**API Key** in the agent rule and it is sent as the `X-API-Key` header. Enter the key in the
rule or pick one from the checkmk password store; in both cases the agent receives only a
password store reference, so the key does not appear in the process list. Bearer-token and
Basic-auth (also declared in flowwler's OpenAPI spec) are not supported by this plugin.

## Setup

### 1. Install the MKP

Copy the `.mkp` file to the checkmk server and run as the site user (`omd su <site>`):

```
mkp add flowwler-<version>.mkp
mkp enable flowwler <version>
cmk -R
omd reload apache
```

To upgrade, first run `mkp disable flowwler <old version>`. To uninstall:

```
mkp disable flowwler <version>
mkp remove flowwler <version>
cmk -R
omd reload apache
```

From a source checkout on the checkmk server, `make install` and `make uninstall` run the
same commands.

Every flowwler service shows the flowwler icon; no rule is needed. The icon is also available
as `flowwler` in **Custom icons or actions** rules, for example for the host.

### 2. Create a checkmk host for flowwler

Add a host in checkmk whose address is the flowwler daemon's hostname or IP.

### 3. Configure the agent rule

Go to **Setup → Agents → Other integrations → Networking** and add the rule **flowwler** to
the host you created above. Set the scheme (default `http`), port (default `9731`), and
authentication (default: none).

### 4. Discover services

Run a **service discovery** on the flowwler host. You should see **flowwler Status**,
**flowwler Mitigations**, and one **flowwler Router**/**BGP Peer**/**Notification
Target**/**Prefix Source**/**Group** service per entity flowwler currently knows about.

## Versions

Releases use calendar versioning, `vYY.MM.XX` (year, month, number within the month), for
example `v26.12.02`. The package version is the tag without the `v` and without leading zeros
(`26.12.2`), as semantic versioning requires. Each release on GitHub
has the `.mkp` file attached.

## Building from source

```
python3 build_mkp.py        # produces flowwler-<version>.mkp
```

or:

```
make build
```

Run the test suite with `make test` (requires `pip install pytest`).

### End-to-end test

`make test-e2e` is a manual, local test against a real checkmk 2.3 and a real flowwler. It
is not part of CI, because the daemon is commercial software and not in this repository.
You need Docker and a **linux/amd64** flowwler binary (for example `usr/bin/flowwler` from
the amd64 package):

```
FLOWWLER_BIN=/path/to/flowwler make test-e2e
```

The test starts one checkmk container (version pinned in `tests/e2e/cmk_site.py`), installs
the package with `make install` and runs two daemons inside the container with
`tests/e2e/flowwler.yaml`: dry run, telemetry disabled, no reachable BGP peers or
notification targets. It creates hosts and agent rules over the REST API, sends NetFlow
packets to provoke an attack, and checks the discovered services and their states, the API
key handling, a failing endpoint and a stopped daemon.

The container is removed afterwards (`E2E_KEEP=1` keeps it for debugging). checkmk
publishes amd64 images only, so arm64 hosts run the test emulated, which takes several
minutes.

## Author

[level66.network UG (haftungsbeschränkt)](https://level66.network)

## License

MIT, see [LICENSE](LICENSE). The license does not cover the flowwler name and logo.
