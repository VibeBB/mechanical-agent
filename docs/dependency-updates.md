# Dependency updates

## 2026-12-26 update (mcp 2.4.1, harden-runner v2.24.1)

mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
Repo-specific updates: build123d `0.14.0` -> `0.15.0`.

## 2026-12-18 update (sdk 1.73.1, uv 0.14.0, codeql-action v4.39.7)

sdk/tools `==1.67.0` -> `==1.73.1`, uv `==0.13.13` -> `==0.14.0`,
pytest-xdist `3.8.0` -> `3.9.0`, ruff `0.17.6` -> `0.17.8`, and
codeql-action v4.39.6 -> v4.39.7. Python lockfiles were regenerated with
uv 0.14.0, including checker-visible transitive maintenance updates. The
dependency checker now parses uv dry-run update lines from stderr as well as
stdout because uv 0.14.0 emits those lines on stderr; this keeps the
transitive-drift surface exhaustive.
Full shared changelog review:
[SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).

No repo-specific external tool pin changed in this round beyond the shared uv/Dockerfile pin movement.

## 2026-12-10 update (sdk 1.67.0, codeql-action v4.39.6)

sdk/tools `==1.66.0` -> `==1.67.0`, codeql-action v4.39.5 -> v4.39.6.
Python lockfiles were regenerated without a broad transitive upgrade; the only
common package moves are the exact sdk-check pins. The fixed OpenHands server-image cross-spawn Trivy deferral was retired.
Full changelog review:
[SDK v1.67.0 feature evaluation](research/sdk-v1.67.0-feature-evaluation.md).

## 2026-12-06 tooling update

- Server-image publish remains blocked upstream. SDK 1.67.0 locks nodejs-wheel-binaries 24.19.0 (tar 7.5.16) and
  advances code-server to 4.149.0. The verified Linux x64 archive fixes
  cross-spawn (7.1.2), but its VS Code payload still contains tar 7.5.22
  and ws 8.21.0. The
  current scan reports fixes at tar 7.5.24 for some advisories and 8.0.2
  for others, ws 8.23.0 on the 8.x line, and cross-spawn 7.1.1 on the 7.x
  line. The editor update does not clear the findings. Keep scan policy
  and npm internals unchanged; recheck the upstream bundles on release.

- [build123d 0.14.0](https://github.com/gumyr/build123d/releases/tag/v0.14.0):
  use `drawing_view` for deduplicated visible and hidden drawing edges and
  adopt the STEP export fixes. Keep the existing enclosure and mechanism
  generators; they do not need the new sheet-metal or projection operations.

- [uv 0.13.11](https://github.com/astral-sh/uv/releases/tag/0.13.11),
  [0.13.12](https://github.com/astral-sh/uv/releases/tag/0.13.12), and
  [0.13.13](https://github.com/astral-sh/uv/releases/tag/0.13.13): adopt
  credential selection/redaction, archive extraction, and resolver fixes
  through the existing required version. Keep preview indexes and lockfile
  features disabled; no package-index migration or Pyodide build is needed.
  The managed Python refresh does not change the selected Python minor.
- [Harden-Runner v2.24.0](https://github.com/step-security/harden-runner/releases/tag/v2.24.0):
  adopt the network attribution, DNS, and cache-mode fixes without changing
  network policy or enabling the enterprise Secure Registry.
- [setup-uv v10.4.1](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.1)
  and [v10.4.2](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.2):
  adopt the checksum refresh and version-manifest mirror fix. Keep the current
  mirror policy and resolve the version from the project pin where configured.

- [Trivy 0.77.0](https://github.com/aquasecurity/trivy/compare/v0.76.2...v0.77.0):
  adopt containerd image export, Node lockfile parsing, and secret detection
  fixes through the binary update. Keep existing scanners, severities, and
  exception handling; the new crypto scanner is not enabled.
- [OpenHands SDK and tools 1.67.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.67.0):
  adopt the pause and condensation fixes for SDK conversations, URL-safe
  Fernet derivation, and fail-closed settings reads in server builds. Existing
  encrypted tokens retain the same key bytes. Keep the configured models and
  gateway metadata behavior; this update does not deploy the remote server.

This document records the pinned versions in use, where they come from, and
the adoption decision for each. Update it in the same change that touches
`pyproject.toml`, a workflow pin, or a new external source.

## 2026-11-30 update (sdk 1.65.0)

sdk/tools `==1.64.1` -> `==1.65.0`. Python lockfiles were regenerated
with current compatible transitive versions. No GitHub Actions, uv, zizmor,
or workflow pins moved in this round. Repo-specific updates: pydantic lock 2.14.3 -> 2.14.4; browser-use chain realigned to the family resolution. Full changelog review:
[SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

## 2026-11-29 update (sdk 1.64.1, uv 0.13.10, zizmor 1.33.1, codeql v4.39.5)

sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9` -> `==0.13.10`,
zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.4 -> v4.39.5,
anchore/sbom-action v0.24.3 -> v0.24.4 where used. Python lockfiles were
regenerated with current transitive versions. Repo-specific updates: packaging 26.3 -> 26.4.
Full changelog review:
[SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).

## 2026-11-21 update (sdk 1.63.1, uv 0.13.9, actions v5.0.1/v2.6.0/v4.39.4/v2.23.0/v10.4.0)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.62.0 -> 1.63.1 | All PRs in `v1.62.0..v1.63.1` reviewed ([evaluation](research/sdk-v1.63.1-feature-evaluation.md)). Plugin-hook dedupe on double load, disabled-plugin cleanup on resume, parent secret sources into task sub-agents, image-loss rejection, MCP auto-negotiation, and the litellm 1.108.3 import fix adopted implicitly. Experimental-features/reactions/factories flags not adopted (no agent-server wiring). |
| uv | 0.13.8 -> 0.13.9 | Adopted across `required-version`, Dockerfile ARG+digest, setup-uv `version:` input, THIRD_PARTY_NOTICES. |
| GitHub Actions | harden-runner v2.23.0, setup-uv v10.4.0, codeql-action v4.39.4, dependency-review-action v5.0.1, scorecard-action v2.6.0 | Adopted as pin bumps; `EXPECTED` in `check_shared_workflows.py` refreshed from the canonical files. setup-uv `require-checksums` and scorecard `fail_on_publish_error` evaluated, not adopted. |
| filelock override | `filelock>=4.2.1` -> dropped | litellm 1.108.3 (SDK constraint-dependencies pin) allows filelock<5; lock resolves 4.2.12. |
| ruff / transitive drift | -> 0.17.5-0.17.6 | Lock drift via `uv lock --upgrade`; pydantic remained 2.14.3 in this repository resolution. |
| publish comment | -> `litellm==1.108.3` | Docs refresh only; floors list unchanged. |

## 2026-11-14 update (sdk 1.62.0, mcp 2.3.0, uv 0.13.8)

sdk `==1.59.0` -> `==1.62.0` (sdk + tools), uv `==0.13.6` -> `==0.13.8`,
ruff -> `0.17.5` (lock), mcp `>=1.29,<2` -> `>=2` (the mcp-2.x deferral
was consumed: SDK 1.62.0 requires fastmcp>=4 whose fastmcp-slim[client]
pins mcp>=2, making the `<2` cap unsatisfiable; `mcp_server.py` and its
tests migrated to the v2 API), trivy `v0.76.1` -> `v0.76.2`, codeql-action
v4.39.1 -> v4.39.3, harden-runner v2.22.3 -> v2.22.4, docker/login-action
v4.7.0 -> v4.8.0, zizmor `1.31.1` -> `1.32.0`; `pydantic` floated to
2.14.3 in the lock. Full changelog review:
[SDK v1.62.0 feature evaluation](research/sdk-v1.62.0-feature-evaluation.md).
Deferrals: mcp entry removed (adopted); Python 3.15 default remains.

Publish workflow: SDK 1.62.0 pins litellm==1.105.1 upstream (already above
the 1.100.4 fix floor), so the Re-resolve step's litellm sed needles were
dropped and the `sdk-litellm-pin` checker now flags only an upstream pin
below the fix floor.

## 2026-10-29 update (sdk 1.59.0, uv 0.13.6)

sdk `==1.55.1` -> `==1.59.0` (sdk + tools), uv `==0.13.1` -> `==0.13.6`,
pytest `9.1.1` -> `9.2.0`, ruff `0.17.x` -> `0.17.3` (lock), trivy
`v0.76.0` -> `v0.76.1`, codeql-action v4.39.0 -> v4.39.1, harden-runner
v2.22.1 -> v2.22.3, setup-uv v10.3.0 -> v10.3.3, docker/login-action
v4.6.0 -> v4.7.0. Full changelog review:
[SDK v1.59.0 feature evaluation](research/sdk-v1.59.0-feature-evaluation.md).
Deferrals unchanged (mcp 2.x, Python 3.15 default, Tauri 3.0.0-alpha where
applicable); the mcp deferral reason now cites SDK 1.59.0.

Base image `debian:13-slim` digest re-pinned to the current tag digest.

## 2026-10-18 update (sdk 1.55.1, uv 0.13.1, ezdxf 1.4.5)

sdk `==1.54.0` -> `==1.55.1` (sdk + tools), uv `==0.13.0` -> `==0.13.1`,
zizmor `1.30.1` -> `1.31.1`, trivy `v0.75.0` -> `v0.76.0`, codeql-action
v4.38.3 -> v4.39.0. Full changelog review:
[SDK v1.55.1 feature evaluation](research/sdk-v1.55.1-feature-evaluation.md).
Deferrals unchanged (mcp 2.x, Python 3.15 default, Tauri 3.0.0-alpha where
applicable); reasons refreshed to cite SDK 1.55.1.

ezdxf `==1.4.4` -> `==1.4.5`.

## 2026-10-12 update (sdk 1.54.0, uv 0.13.0)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.53.0 -> 1.54.0 | See `docs/research/sdk-v1.54.0-feature-evaluation.md`. |
| uv | 0.12.23 -> 0.13.0 | Breaking-change review in the same document; `[tool.uv] required-version` and Dockerfile ARG updated. |
| python-version (all surfaces) | deferred | 3.15 blocked solely by `openhands-sdk->litellm->fastuuid 0.14.0` (sdist-only, bundled PyO3 fails to build on 3.15; pydantic-core 2.50.1 already ships cp315 wheels). Wildcard deferral `python-version/*`, review_by 2027-01-08. |

## Runtime dependencies (pyproject.toml + uv.lock)

| Package | Pin | Source | Decision |
| --- | --- | --- | --- |
| build123d | `==0.15.0` | PyPI | Exact pin — CAD kernel behavior is release-sensitive (mesh/boolean edge cases verified against this version). Uses nanocct/OCCT through build123d and ezdxf. Requires the `pillow>=12.3.0,<13` `override-dependencies` entry (see "Overrides"). |
| ezdxf | `==1.4.5` | PyPI | Exact pin — DXF annotation output is serializer-sensitive (byte-reproducible exports verified against this version); also arrives transitively via build123d. |
| pydantic | `>=2` | PyPI | Floor pin — v2 API only (`model_validate`, `model_dump`). |
| mcp | `>=2` | PyPI | stdio server boundary; v2 runtime adopted in the 2026-11-14 sweep. |
| openhands-sdk | `==1.73.1` | PyPI | Exact pin — plugin API contract. |
| openhands-tools | `==1.73.1` | PyPI | Exact pin — matches SDK. |

## Dev dependencies (dev group)

| Package | Pin | Notes |
| --- | --- | --- |
| packaging | `>=26` | Used by `scripts/check_dependency_updates.py` |
| pyright | `>=1.1.414` | strict mode |
| pytest | `>=9` | suite runner |
| pytest-cov | `==7.1.0` | Line-coverage gate in the fast verification stage |
| pytest-xdist | `>=3` | `-n auto --dist loadgroup` |
| ruff | `>=0.16` | lint + format |

## Overrides

`[tool.uv] override-dependencies`:

| Package | Override | Why |
| --- | --- | --- |
| pillow | `>=12.3.0,<13` | `threejs-materials>=1.2.1,<1.3` (a required dep of `build123d>=0.13`) caps `pillow<12.3`, while `openhands-sdk>=1.49.5` requires `pillow>=12.3`. threejs-materials only feeds build123d's three.js viewer/material export, which the mech generation/gate path never touches; drop the override once threejs-materials relaxes the cap or the SDK's bound aligns. |

## Tooling pins

| Tool | Pin | Where |
| --- | --- | --- |
| uv | `==0.14.0` | `[tool.uv] required-version` |
| Python | `>=3.12`, CI matrix 3.12/3.13/3.14 + 3.15 canary | pyproject `requires-python` |
| zizmor | `1.31.1` (sha256-verified wheel pin, no longer a uvx pin) | `workflow-lint.yml` |
| actionlint | `1.7.12` (sha256-verified release tarball) | `workflow-lint.yml` |
| trivy | `v0.76.2` (`version:` input on `aquasecurity/trivy-action` + `aquasecurity/setup-trivy`) | `publish-mech-images.yml`, `container-audit.yml` |

## GitHub Actions pins

All `uses:` entries are pinned to a 40-char SHA with a `# vX.Y.Z` comment:

| Action | Pinned version |
| --- | --- |
| actions/checkout | v7.0.1 |
| astral-sh/setup-uv | v10.2.0 |
| github/codeql-action/upload-sarif | v4.38.2 |
| docker/setup-buildx-action | v4.4.1 |
| docker/login-action | v4.6.0 |
| docker/build-push-action | v7.4.0 |
| actions/upload-artifact | v7.0.1 |
| actions/attest-build-provenance | v4.2.2 |
| actions/cache | v4.3.0 |
| step-security/harden-runner | v2.21.1 |

## Docker image pins

| Item | Pin | Where |
| --- | --- | --- |
| debian base image | `13-slim` | `docker/mech-tools.Dockerfile` `FROM` |
| uv | `0.14.0` | `docker/mech-tools.Dockerfile` `ARG UV_VERSION` (must equal `[tool.uv] required-version`) |
| Python in image | `3.14` | `uv python install`/`uv venv`/`python3.x` inside the Dockerfile |
| librsvg2-bin | unpinned | `docker/mech-tools.Dockerfile` apt install (rasterizer for `mech_render`) |

## Workflow git clone pins

| Item | Pin | Where |
| --- | --- | --- |
| CISOfy/lynis | `3.1.7` | `git clone --depth 1 --branch` + `checkout --detach 2e99f922` in `container-audit.yml` |

The checker treats `git clone --branch <ref>` pins inside workflows as a
`git-clone` surface and compares the ref against the upstream repo's
highest semver tag, so a new Lynis release surfaces in the weekly report.
Refs resolved at run time are skipped: `publish-mech-images.yml` clones
`OpenHands/software-agent-sdk` at `v${SDK_VERSION}` (derived from the
pyproject pin), which the `pypi` surface already tracks.

## Checked by `scripts/check_dependency_updates.py`

The checker renders a per-surface markdown report (plus optional JSON) with
state columns `update available` / `deferred` / `up to date`. Surfaces:

- `pypi` — runtime + dev dependencies; `current` is the version resolved in
  `uv.lock`, compared against the latest PyPI release (spec floors do not
  count as current).
- `pypi-lock` — transitive `uv.lock` drift from `uv lock --upgrade
  --dry-run` (Update/Add/Remove lines); only drifted entries are listed.
- `uv-pin` — `[tool.uv] required-version` against PyPI `uv`.
- `python-version` — Python minors referenced by `requires-python`, every
  workflow's `python-version:` inputs and quoted `"3.x"` pins, the
  `.python-version` dotfile, and the Dockerfiles' `uv python install`/`uv
  venv --python`/`python3.x` pins, against the latest stable CPython minor
  tag.
- `github-actions` — `uses:` SHA pins against the latest repo tag (the
  `# vX.Y.Z` comment is the recorded current version). Subpath actions
  such as `github/codeql-action/upload-sarif` are tracked under their full
  path and compared against the parent repository's tags.
- `pypi-uvx` — `uvx tool@version` pins in workflows against PyPI.
- `workflow-download` — direct-download pins inside workflows: GitHub
  `releases/download` tarballs (actionlint) against the upstream repo tag,
  sha256-verified PyPI wheels (zizmor) against the latest PyPI release,
  `sha256sum -c` echo pairs shape-checked as 64 lowercase hex, and
  `version:` inputs on aquasecurity actions against the latest
  `aquasecurity/trivy` tag.
- `docker-arg` — Dockerfile `ARG UV_VERSION` against the latest
  `astral-sh/uv` tag; the ARG is asserted equal to `[tool.uv]
  required-version` by a unit test.
- `docker-base` — `FROM debian:N-slim` against the newest Debian `N-slim`
  tag on Docker Hub (a `ubuntu:YY.MM` base is also understood and compared
  against the newest Ubuntu `YY.04` LTS tag).
- `apt` — unpinned apt packages the Dockerfile installs for external tools
  (`APT_PACKAGES` in the checker; currently `librsvg2-bin` for the
  `mech_render` rasterizer). Apt versions track the Debian archive, so the
  surface reports presence, not upgrades: a package absent from the
  Dockerfile is flagged instead.
- `git-clone` — workflow `git clone --branch` pins (e.g. CISOfy/lynis in
  `container-audit.yml`) against the upstream repo's latest semver tag.

The weekly workflow posts the markdown report to the "Dependency update
check report" issue. Deferred candidates are recorded in
`scripts/dependency_update_deferrals.json` as
`{surface, name, latest, review_by, reason}`; `name` may be `"*"` to cover
a whole surface entry (e.g. every Python-version row). A deferral applies
only while `review_by` has not passed and still matches the reported
`latest`, so expired or superseded deferrals re-list automatically.

## Procedure

1. Run `uv run python scripts/check_dependency_updates.py` locally.
2. For each candidate, read the upstream release notes: record used APIs,
   defaults, breaking changes, and the adoption decision in this file.
3. Bump the pin in the same change (pyproject/uv.lock via `uv lock`,
   workflow SHA + comment, or `uvx` pin).
4. Run `verify_all.py --stage fast`.
5. If deferring: add `{surface, name, latest, review_by, reason}` to
   `scripts/dependency_update_deferrals.json`.

## Current deferrals

| Surface | Name | Latest | Re-check | Reason |
| --- | --- | --- | --- | --- |
| pypi | mcp | 2.3.0 | 2027-04-01 | `openhands-sdk` 1.54.0 -> `fastmcp<4` -> `fastmcp-slim` requires `mcp>=1.24.0,<2.0`; mcp 2.x cannot coexist with the SDK pin. |

## Not covered

- OCP/OCCT internals (ride along with the build123d pin).
- Transitive dependencies stay pinned in `uv.lock`; the `pypi-lock`
  surface reports drift but bumps still ride direct spec changes
  (`uv lock --upgrade` when applied).

## Decisions - 2026-10-07 round (SDK 1.54.0)

| Component | From -> To | Decision |
| --- | --- | --- |
| `openhands-sdk` / `openhands-tools` (main deps) | 1.52.0 -> 1.54.0 | Adopted. All 6 upstream PRs reviewed; see [SDK v1.54.0 feature evaluation](research/sdk-v1.54.0-feature-evaluation.md). mech-server rides `sdk:openhands-agent-server/v${SDK_VERSION}` from the lock pin at publish time — no committed lock is edited. |
| mcp | stays <2 | Deferred: `openhands-sdk` 1.54.0 still requires `fastmcp<4` -> `mcp<2`; reason refreshed to cite 1.54.0, `review_by` unchanged. |

## Decisions - 2026-10-05 round (SDK 1.52.0)

| Component | From -> To | Decision |
| --- | --- | --- |
| `openhands-sdk` / `openhands-tools` (main deps) | 1.51.0 -> 1.52.0 | Adopted. All 19 upstream commits reviewed; see [SDK v1.52.0 feature evaluation](research/sdk-v1.52.0-feature-evaluation.md). mech-server rides `sdk:openhands-agent-server/v${SDK_VERSION}` from the lock pin at publish time — no committed lock is edited. |
| mcp | stays <2 | Deferred: `openhands-sdk` 1.52.0 still requires `fastmcp<4` -> `mcp<2`; reason refreshed to cite 1.52.0, `review_by` unchanged. |

## Decisions - 2026-10-04 round

Adopted now:

| Component | From | To | Evaluation |
|-----------|------|----|------------|
| uv | 0.12.22 | 0.13.0 | Point release; dependency resolution and managed-Python fixes. No workflow changes required. |
| Python pins | 3.12 | 3.14 | Image `uv python install`/`uv venv`/`python3.x` and `.python-version` now resolve 3.14; ci.yml matrix gains a 3.14 leg. |
| Python 3.15 | - | canary leg | Experimental matrix leg runs each step with `continue-on-error`; a `::warning::` annotation records forward-compat failures without failing the check. |

Deferred:

| Candidate | Reason | Re-check |
|-----------|--------|----------|
| Python 3.15 as default | `openhands-sdk` -> `fastuuid==0.14.0` -> PyO3 0.26 caps supported interpreters at 3.14; `uv sync` fails on 3.15 today. The canary leg detects when upstream wheels land. | After 3.15 GA (2026-10-09) and a PyO3 0.27-wheel fastuuid release. |
