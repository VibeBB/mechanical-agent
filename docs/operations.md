# Operations runbook

## AgentCanvas MCP workspace binding

Every MCP tool call requires the absolute path of a workspace registered in
`$HOME/.openhands/workspaces.json` by default. Custom deployments can set
`OH_PERSISTENCE_DIR` in the broker process through operator-controlled
configuration; the bundled MCP configuration does not expand it from
conversation secrets. The registry includes registered projects within the
state's `agent-canvas/workspaces` directory.
The launcher rejects missing, unregistered,
parent and symlink paths. The Docker worker binds only that workspace.
This binding is not authenticated per conversation: the model can name any
registered workspace. Do not register workspaces that this agent must not access.

## 2026-12-26 bundled Node dependency re-evaluation

The server build now replaces SDK v1.73.1's default code-server 4.149.0 with
sha256-verified code-server 4.151.0. Its VS Code payload carries ws 8.23.1,
tar 7.5.24, undici 7.30.5, and Node 24.22.3; the outer code-server payload
carries ws 8.23.0. This clears the vulnerable ws copy and the tar advisory
fixed in the 7.x line. Source: OpenHands SDK 1.73.1 server image plus the
workflow replacement in `publish-mech-images.yml`.

The npm copies in the SDK-built server image are additionally patched in
place to tar 7.5.24 and http-cache-semantics 4.3.0 from sha256-verified
registry tarballs in the repackage layer. tar 7.5.24 is the latest compatible
7.x release. tar 8 is not an in-place replacement for npm because it removes
the callback and Node-stream APIs that npm and pacote still use, so the
v8-only tar advisories remain upstream-owned and expire **2027-01-23**.
Re-scan on an upstream npm/Node migration or by the expiration date,
whichever comes first. The docutils SDK lock floor is re-resolved to 0.23.1
or newer before the server build, and the http-cache-semantics patch is a
direct cache-correctness fix needing no waiver.

## SBOM attestations

`publish-mech-images.yml` generates and attests a package-level SPDX-2.3 SBOM
for the published tools digest and uploads the full Syft SBOM as a 90-day
workflow-run artifact. The lock records the returned `sbom_attestation` URL;
`locked-image-check.yml` verifies it when
present and warns while continuing when absent.
The attested SBOM omits file entries and relationships involving files to
stay below the 16 MiB limit.

## Verification stages

The source of truth is `scripts/verify_all.py` (`--list` dumps the command
table machine-readably).

| Stage | Contents | When |
| --- | --- | --- |
| `docs` | `verify_docs.py` (markdown links + ADR index), `git diff --check` | Markdown-only changes |
| `fast` | `uv sync --locked` (barrier), ruff check, ruff format, pyright, pytest with coverage, shared-hook check, verify_docs, diff check | Before every PR |

```bash
uv run python scripts/verify_all.py --stage fast
uv run python scripts/verify_all.py --stage docs --jobs 1   # sequential, streamed
```

The fast stage runs pytest through `scripts/structural_coverage.py run`;
coverage measures `src/mech` with branches and gates the C0, C1, decision,
C2, MC/DC and boundary floors in `pyproject.toml`
([test-coverage.md](test-coverage.md)). pytest runs `-n auto --dist loadgroup` by default; `-n 0` for
single-test debugging. Keep collection counts, verdicts, and normalized hashes
identical between parallel and sequential runs.

### Partial runs

`--list` dumps each stage's commands as JSON; `--group` (`lint`, `unit`),
`--match <substr>`, and `--shard K/N` select a subset of a stage:

```bash
uv run python scripts/verify_all.py --stage fast --group lint
uv run python scripts/verify_all.py --stage fast --match test_gates
```

CI uses the same flags for its matrix legs, so a local partial run reproduces
a failing check exactly. Run the full `fast` stage before submitting.

## Local end-to-end check

```bash
uv sync
uv run python -m mech doctor                          # environment probe
uv run python scripts/e2e_authoring.py \
  --brief examples/enclosure.brief.json --out out/enclosure
uv run python -m mech gates \
  --brief examples/enclosure.brief.json --out out/enclosure   # verify-only rerun
```

`out/` is generated output — never commit it. `python -m mech author` is
idempotent: the same brief produces the same artifacts (sha256 in
`manifest.json`).

## Container images

`docker/mech-tools.Dockerfile` builds the deterministic core image; the
publish workflow also builds `mech-server` (OpenHands agent-server target
`source` on top of the tools image). The publisher produces digest-addressable candidates in GHCR. For a
supported tools/server pair, use the signed release manifest described in
[Releasing](#releasing).

The tools image installs `librsvg2-bin` (unpinned Debian 13 apt) for
`mech_render` / `python -m mech render`, which turns an exported `.dxf`
into an `.svg` (ezdxf `SVGBackend`, in-process) plus a `.png`
(`rsvg-convert`, override via `$MECH_RSVG_CONVERT`) so the vision lane can
look at the drawing. `mech_render` also takes `baseline_path`: a missing
baseline JSON records `{image, image_sha256}`, a readable one reports
`match`/`diff`. Renders are advisory projections — the
`protect-generated` hook covers `.svg`/`.png` writes, and review records
follow the shared `review-visual-<slug>.advisory.json` contract
(`src/mech/advisory.py`, ADR-0005).

Development uses the checked-in `docker/image-digests.json` lock and its
mirrored plugin tools lock. The locked-image check verifies tools provenance
against the publisher workflow. The signed release manifest is independent
of these development pins.

The tools container runs as the host uid, whose home does not exist inside
the image: the launcher pins `HOME`/`TMPDIR`/`XDG_*` to `/tmp` instead of
forwarding the host values so fontconfig, ezdxf and other cache-writing
tools work. Source/image resolution still consults both `$HOME` and the
account's real home for `~/.openhands/cache/extensions/mechanical-agent-*`,
so a `HOME` override applied to the container does not blind the launcher.
In `--warn` doctor mode (the SessionStart hook) the launcher reports a
missing local image instead of pulling it.

`locked-image-check.yml` (weekly, manual, or on lock changes) pulls the locked tools
image through `mech_launcher.py`, runs `doctor` and the shipped
`e2e_authoring` example, and verifies available provenance and SBOM
attestations. Smoke output is mounted into runner temp and uploaded as an
artifact even if the smoke step fails.

Local build and run instructions live in `docker/README.md`.

## CI

- `ci.yml` — `verify` (matrix 3.12/3.13: sync, ruff, format, pyright,
  pytest, docs) + `dockerfile-lint` (hadolint + BuildKit `--check` on
  `docker/mech-tools.Dockerfile`) + `plugin-load` (loads `plugins/mech` via
  `openhands-sdk` `Plugin.load` through `scripts/check_plugin_load.py`).
- `workflow-lint.yml` — actionlint and zizmor on PRs, `.github/**` pushes,
  manual dispatch, and weekly; uploads SARIF.
- `check-dependency-updates.yml` — weekly + manual; writes its report under
  runner temp, appends the run URL to the report and step summary, and posts
  candidates to the "Dependency update check report" issue. Fetch failures
  are reported as unknown and keep the issue open.
- `publish-mech-images.yml` — builds and gates the GHCR image candidates,
  attests their SBOMs, and binds the server to the tools digest. The four
  Trivy scans share the weekly `cache-trivy-`
  vulnerability-DB entry restored read-only (`lookup-only` — saved by the
  weekly audit); a failed SARIF gate renders the fixable HIGH/CRITICAL
  findings into the run summary via `scripts/trivy_gate_summary.py`.
- `locked-image-check.yml` — weekly or manual smoke of the locked
  image (see "Container images"); main pushes trigger it on lock changes.
- `container-audit.yml` — weekly Trivy re-scan of the locked tools image
  plus Docker CIS and informational Lynis reports; maintains the
  "Container hardening report" issue (see "Container hardening"). Also
  runs on main pushes that touch its inputs (the workflow, `.trivyignore`,
  the digest lock, the Lynis profile, or the report script). Aggregation
  lives in `scripts/container_hardening_report.py` under pytest; the CIS
  scan retries once on an empty payload before failing.
- `main-ci-failure-issue.yml` — watches completed main runs from CI,
  the container hardening audit, dependency updates,
  locked-image checks, PR cleanup, publishing, releases, scorecard, and
  workflow lint; maintains a tracking issue. Concurrency keys on the
  triggering run id so queued reports are not evicted.
- `pr-branch-cleanup.yml` — removes merged PR branches.
- `release.yml` — runs on a human-created version tag (see below).

Every `uses:` is pinned to a 40-char SHA with a `# vX.Y.Z` comment;
release checkout uses `persist-credentials: false`.

## Releasing

A human maintainer creates an unsigned `vX.Y.Z` tag on main after the
version PR merges. The tag must match the version files. Release reruns
refuse to change an existing GitHub Release, including a draft.

Set up the `production` environment with at least one required reviewer,
administrator bypass disabled, and exactly one deployment policy: tag
`v*` (no branch policies). Wait for the main publisher to pass the image
gates and attest the pair before creating the tag.

The publisher builds the tools image and the server from that exact tools
digest. After their gates pass, the publisher attests the pairing against
the final server digest. A run with `skip_tools` never attests a release
candidate. The protected `production` job revalidates both digests and
publishes `mech-image-pair.json` with its signed bundle in the GitHub Release.
Registry tag updates are separate operations, so only the verified Release
manifest—not an individual registry tag—establishes a matched pair.

For a versioned install, resolve the Release metadata and use the two
returned digest references. From a trusted checkout of the version tag
(with GitHub CLI installed), run:

```bash
PYTHONPATH=plugins/mech/scripts python3 - <<'PY'
import subprocess
from pathlib import Path

from mech_release_image import resolve

pair = resolve(Path("plugins/mech/.plugin/plugin.json"))
head = subprocess.check_output(["git", "rev-parse", "HEAD"], encoding="utf-8").strip()
if pair.commit != head:
    raise SystemExit("release metadata does not match this checkout")
print(pair.tools)
print(pair.server)
PY
```

Use this same read-only command if post-publication verification fails;
never modify an existing Release to retry. Installed launchers verify the
signed manifest before obtaining the tools image. Without release assets,
default-branch and legacy installs can use the checked-in lock when the
version tag has no verifier or GitHub reports no public Release yet.
Exact tag checkouts can use the checked-in lock while publication is pending;
once published, their signed source commit must match local HEAD.

Run the plugin launcher's `prewarm` command with Docker, network access, and
a GitHub CLI that provides `gh attestation trusted-root`. It verifies the Release
assets and pulls the immutable digest. Later commands can verify the cached
signed assets with the cached GitHub trust roots and use the local image offline.
Keep `gh` installed. To fetch and verify fresh metadata, remove the version's
archive under `~/.cache/vibebb/verified-releases/VibeBB/mechanical-agent/` and run `prewarm` online. A bad cache fails closed.

Once a public Release exists for a tag carrying the verifier, both assets
are required. Partial assets, signature failures, and other lookup or
verification errors still stop resolution. Verified releases run the
package built into the image and do not mount a local or cached source
overlay. Development locks and explicit Docker image overrides retain
their existing source resolution.

The image publish workflow supports a `dry_run` dispatch: it builds and
checks local images without registry writes, attestations or SARIF uploads.

## Dependency updates

Follow [dependency-updates.md](dependency-updates.md). Weekly candidates
land in the "Dependency update check report" issue as per-surface markdown
tables (pypi, pypi-lock, uv-pin, python-version, github-actions, pypi-uvx,
workflow-download, docker-arg, docker-base, apt, git-clone). To defer a candidate, record
`{surface, name, latest, review_by, reason}` in
`scripts/dependency_update_deferrals.json` and revisit on the deadline or
when a newer version appears. When adding/removing a dependency or a new
external source, update `scripts/check_dependency_updates.py`, its tests,
and `docs/dependency-updates.md` + this file in the same change.

## Plugin root resolution

Launcher commands (`.mcp.json`, hooks) resolve the plugin root in order:
`$MECH_PLUGIN_ROOT`, `$OPENHANDS_PROJECT_DIR/plugins/mech`,
`$HOME/.agents/plugins/mech`, `$HOME/.openhands/plugins/installed/mech`.
`mech_launcher.py` then execs `python -m mech.*` inside the pinned
`mech-tools` image (resolved via `$MECH_TOOLS_IMAGE` ->
`docker/image-digests.json`; an unresolvable or unpullable ref is an
error — the launcher never falls back to a local build),
mounting the matching `src/` read-only at `/plugin-src` and the workspace
at its own path — host Python only launches docker. Any argument other
than `mcp_server`/`prewarm` is forwarded to `mech.cli`, so CLI docs write
`python3 <launcher> <args>`.

## Intake attachments and evidence binding

User-attached images are materialized to `<workspace>/intake/attachments/`
by the `intake-attachments` hook (session_start, user_prompt_submit, stop;
ADR-0004). The hook scans the agent-canvas event store
`~/.openhands/agent-canvas/dev_conversations/<session_id>/events/` —
override with `$MECH_AGENT_EVENTS_DIR` — decodes each `data:` image to
`<sha256[:12]>.<ext>`, and appends provenance to `manifest.jsonl`; the
output dir is overridable via `$MECH_INTAKE_ATTACHMENTS_DIR`. When the
events directory is unreachable (remote runtimes) the hook exits quietly
and the fallback is dropping files into `intake/` manually. `Assumption`
and `OpenQuestion` records may bind such a file with an `evidence` field
(`kind`, `path`, `sha256`, `note`); `check_intake` verifies existence and
hash — fail-closed, same as the `brief_sha256` binding.

## OpenHands runtime surfaces

Runtime policy surfaces that the plugin declares but the host executes:

- `permission_mode: never_confirm` on every mech sub-agent. The SDK's
  task path (`openhands-tools` `task/manager.py`, verified 1.49.5 and
  upstream `main`) never attaches a `security_analyzer` to the child
  `LocalConversation`, so `confirm_risky` saw every action as `UNKNOWN`
  and auto-resumed — zero gating plus status churn. `never_confirm`
  declares the real behavior; revisit if the SDK propagates the parent's
  analyzer.
- `model:` resolves through `LLMProfileStore` (`~/.openhands/profiles/`).
  Authoring sub-agents (mech-brief, mech-design) use `vibebb-author`;
  mech-review uses `vibebb-review`. A missing profile raises `ValueError`
  at task spawn, so the `session_start` hook
  `hooks/scripts/ensure_llm_profiles.py` clones the conversation's
  `active_profile` into `vibebb-author.json`/`vibebb-review.json` when
  they are absent — edit those files afterwards to route the authoring
  or review lane at a different model. To fall back to the conversation
  model, set `model: inherit` locally.
- Secrets: `${VAR}` / `${VAR:-default}` in `mcp_config` expands through
  the conversation `SecretRegistry` before env, and the launcher passes
  the process env through to the stdio MCP server — a canvas-registered
  `MECH_*` secret reaches `mech_*` tool code end-to-end. Bash commands
  also receive registry values when the key name appears in the command
  text.
- The `safety-rail` `pre_tool_use` hook (`hooks/scripts/safety_rail.py`)
  denies a deterministic denylist on terminal commands: root/home `rm
  -rf`, block-device writes, power commands, and the git operations the
  working agreement bans. It is advisory depth — not a security
  analyzer — and passes everything it does not positively recognize.
- `.openhands/memory/MEMORY.md` seeds the project-tier persistent
  memory loaded when the host enables `AgentContext(load_memory)`
  (canvas "Settings > Agent Context"). The agent maintains the index;
  keep the seed to durable facts only.
- `StuckDetector` is on by default for every conversation including
  task sub-agents; `max_iteration_per_run` remains the repo-side bound.

## Failure handling

- `mech doctor` reports `fail` on a missing `build123d`/OCP or exporter —
  check `uv sync` and platform wheels before anything else.
- A gate `unknown` (missing artifact, unreadable STEP, corrupt 3mf) fails
  the design verdict; regenerate with `python -m mech author`, do not
  hand-edit artifacts (the `protect-generated` hook blocks that anyway).
- MCP `isError` results carry `fail_closed: true` + a reason; fix the input
  and retry rather than bypassing the tool.

## Launcher-side verification

`MECH_VERIFY_ATTESTATION` accepts `auto` (the default), `require`, or `off`.
Before pulling a lock-provided image, and on every `prewarm`, the launcher
uses `gh attestation verify` with the lock entry and publisher workflow.
`auto` prints one note and skips for an image override, missing attestation,
missing `gh`, or failed `gh auth status`; once verification starts, failure
or timeout prevents the pull. `require` makes skip conditions errors, while
`off` never verifies. Ordinary invocations do not re-verify a locally
present image, and `--warn` doctor paths never verify.

## Container hardening

Three layers were adopted after a comparative evaluation of Lynis,
`docker build --check`, Trivy, Grype, Dockle, and hadolint:

- **Dockerfile lint** (`dockerfile-lint` job in `ci.yml`): hadolint
  v2.15.1 via `hadolint-action` v3.5.0 plus `docker build --check`
  (BuildKit built-in). `.hadolint.yaml` allows only docker.io and
  ghcr.io registries and waives DL3008 (exact deb pins rot when Debian
  archives drop them; downloaded tools are already version+sha256
  pinned).
- **Image scan on publish** (`publish-mech-images.yml`): Trivy v0.75.0
  via `trivy-action` v0.36.0 scans each pushed digest —
  `mech-tools` (skipped under `skip_tools`) and `mech-server` — for
  CRITICAL/HIGH fixable vulnerabilities, secrets, and misconfiguration,
  gated (`exit-code 1`), with SARIF uploaded to code scanning
  (`category: trivy-mech-tools`, `trivy-mech-server`) and a full JSON
  report as an artifact. The action is SHA-pinned and `version:` is
  explicit — the March 2026 Trivy supply-chain compromise made both
  non-negotiable.
- **Weekly audit** (`container-audit.yml`, Mondays 03:47 UTC): pulls the
  pinned `mech_tools` digest from `docker/image-digests.json` (the
  primary image; `mech_server` is the downstream SDK layer built from it
  and is already scanned at publish time), re-scans with a fresh
  vulnerability DB (new CVEs against the frozen image), runs the Docker
  CIS compliance report (one retry when the scan returns an empty payload —
  the compliance reporter exits 0 on dead telemetry), runs an
  informational in-image Lynis 3.1.7
  audit, aggregates `container-hardening.json` via
  `scripts/container_hardening_report.py` (artifact, together with
  `trivy-image.json` and `trivy-cis.json`), and
  edits/creates a "Container hardening report" issue. The issue closes
  automatically when fixable HIGH/CRITICAL findings reach zero. The
  Lynis Hardening Index is recorded as a trend metric only — its
  denominator shifts with container-skipped tests, so it never gates.

Not adopted, with reasons: `lynis audit dockerfile` (~6 greps, frozen
since 2018, subset of hadolint, hardening index always 1);
Dockle (v0.4.15 stale; its CIS-derived checks are covered by Trivy's
`--compliance docker-cis` report); Grype (equivalent for the SBOM path,
kept as fallback); checkov (redundant third linter); `cisofy/lynis`
Docker image (does not exist — Lynis runs from a pinned git clone);
non-root USER enforcement and HEALTHCHECK enforcement (AVD-DS-0002 and
AVD-DS-0026 — expected findings on a batch CLI tools image run via
`docker run --rm` under `mech_launcher.py`'s `--user uid:gid` and
`--cap-drop ALL` runtime flags; documented here rather than waived so the
CIS column stays honest).

Changelog evaluation for the adopted pins is in the introducing PR.
Suppressions: `.hadolint.yaml` waivers above; `.trivyignore` holds
time-boxed finding IDs — entries must carry an `exp:` date and a
rationale line here when added.

2026-11-14 (exp 2027-02-14): pyasn1 0.6.4 and soupsieve 2.8.4 inside the
upstream agent-server `.venv` (CVE-2026-119194/119195/119196/119197,
CVE-2026-126190/126191) and golang.org/x/net CVE-2026-78661 in
upstream's bundled Go tools (gh, buildx, compose, rootlesskit). Same
upstream-owned deferral as the existing `.venv`/vendored classes — the
versions come from the upstream SDK image build, not this repo's
uv.lock, and clear on upstream rebuilds with the fixed releases.

The uv-managed CPython's bundled `pip` payload (vendored urllib3,
msgpack, setuptools — never invoked; dependencies install via `uv` and
the shipped venv is pip-less) is stripped in the `uv python install`
layer, so the publish gate stays clean without `.trivyignore` waivers.

The pinned `debian:13-slim` base digest keeps shipping `libpcre2-8-0`
`10.46-1~deb13u2`; the tools Dockerfile upgrades it in-build to the
fixed `deb13u3` (CVE-2026-103111) via `apt-get install --only-upgrade`,
keeping the publish gate green between base-digest bumps without a
waiver. The same fix propagates to `mech-server`, which the SDK build
layers on top of the tools image.

`mech-server` findings (enumerated from a 2026-10-03 scan of
`ghcr.io/vibebb/mech-server@sha256:8129ed13...` — the image had never
been scanned because earlier publishes aborted at the tools gate) are
upstream-borne and waived per-ID in `.trivyignore` with
`exp:2027-01-03`: SDK `.venv` packages (pypdf, urllib3, virtualenv,
wheel, setuptools, msgpack, jaraco.context), nodejs_wheel vendored
node_modules, bundled Go binaries (rootlesskit, gh, docker-buildx, docker-compose), and
upstream Dockerfile copies (DS-0029). They clear on the next
openhands-sdk bump — tracked in `scripts/dependency_update_deferrals.json`.

2026-10-29: the refreshed Trivy DB flagged newly fixable SDK `.venv`
packages on `mech-server` — litellm 1.93.0 (CVE-2026-114612), pillow
12.3.0, pypdf 6.14.2, aiohttp 3.14.3, Authlib 1.6.12, oauthlib 3.3.1,
dnspython 2.8.0, virtualenv 20.36.1 and filelock 3.20.3. The publish
workflow now re-resolves each in the cloned SDK `uv.lock` before the
`uv sync --frozen` server build (extending the fsspec patch pattern);
litellm needed the SDK's `==1.93.0` workspace pin and its
`exclude-newer-package` cutoff relaxed to `>=1.104,<1.106` — still below
the documented mcp-2 boundary. On the tools image, pillow moved to
13.0.0 (`threejs-materials` 1.2.5 allows `<14`) and filelock to 4.2.4
via `override-dependencies` (litellm>=1.104 caps `filelock<4.0`).
Unfixable vendored copies — undici inside nodejs_wheel/acp-node/
openvscode-server npm trees (CVE-2026-109383/109829/109869/87018; npm
12.2.1 still vendors 6.29.0) and msgpack 1.1.2 inside the managed
CPython's ensurepip wheel (CVE-2026-114613) — join `.trivyignore` with
`exp:2027-01-28` and re-verify on the next SDK bump.

The weekly audit runs Lynis as container root (`--user 0`) with the
committed `docker/lynis-container.prf` profile, which skips tests that
are inapplicable inside a container (kernel/systemd/mounts/storage/
network/PAM/accounting are governed by the runtime flags below, not the
image fs). The profile raises the measured Hardening Index from ~62 —
63 on the 2026-10-03 audit run; the index drifts as upstream Lynis adds
or drops tests, so treat it as a trend, not a target — and reduces the
suggestion list to image-actionable items;
remaining suggestions are fixed in the Dockerfile (`UMASK 027` in
login.defs, Lynis AUTH-9328) or silenced only with a documented reason.
Because the tightened umask makes Lynis write its report and log 0640
root-owned, the audit step `chmod 644`s both files so the runner-side
grep can read the index.

`mech_launcher.py` applies the runtime-hardening flags the container
profile defers to: `--network none`, `--user uid:gid`,
`--cap-drop ALL`, `--security-opt no-new-privileges`. A `--read-only`
root filesystem stays an optional hardening for callers that supply
tmpfs for tools that need scratch space.

### CIS baseline

The Trivy CIS compliance scan reports `DS-0002` (image runs as root) and
`DS-0026` (no `HEALTHCHECK`) on every tools image. Both are waived with
`exp:` entries in `.trivyignore`: these are CI build/tool containers, not
deployed services — workflows that need a non-root UID already run the
image with `docker run --user`, and batch tooling has no health endpoint
to probe. The waivers renew or get re-fixed by Dockerfile changes when
they lapse.

For `mech-server` the findings are upstream-owned: the image is
assembled by the OpenHands agent-server build in its own repository,
so `USER`/`HEALTHCHECK` changes cannot land here. A `HEALTHCHECK`
against the server's HTTP listener was evaluated and deferred for the
same reason.

## CI runner network auditing

Every job in the repo-owned workflows uses `step-security/harden-runner`
in audit-only mode. It observes network egress without blocking requests;
per-run insights are available in the GitHub Actions job summary. The five
hash-locked family-canonical workflows (`pr-branch-cleanup.yml`,
`dependency-review.yml`, `scorecard.yml`, `workflow-lint.yml`,
`main-ci-failure-issue.yml`) carry it only once the family canon adds it —
shared files must stay byte-identical across the sibling repos.


## Python canary promotion policy

The `3.15` canary leg in `ci.yml` is advisory: step-level
`continue-on-error` converts its failure into a `::warning::` signal so a
forward-incompatible interpreter never blocks the gate chain. Promote it
to a required matrix leg only when all of these hold:

1. The interpreter is a stable release — release candidates and earlier
   pre-releases stay advisory.
2. Every required dependency publishes wheels carrying the new ABI tag.
   The blockers seen so far are `cadquery-ocp-novtk` (no `cp315` wheels)
   and PyO3-based transitive pins such as `fastuuid` via the OpenHands
   SDK. The leg detects the landing itself: it goes green once wheels
   exist.
3. Three consecutive green runs on main — weekly or push-triggered runs
   with no canary `::warning::` in their logs.

Promotion moves `3.15` into the required version list and drops the
`continue-on-error`/`::warning::` reporting step; record the adoption in
`docs/dependency-updates.md` where that file exists, otherwise in this
section. A regression after promotion is handled like any main CI
failure — the leg does not silently revert to advisory.

## Settings-level posture (recorded decisions)

The following live in repository Settings rather than code; they are
intentional for the solo-maintainer bot-merge workflow and are recorded
here so audits do not re-flag them:

- Branch protection does not require approving reviews, code owners, or
  "apply to administrators": every merge is performed by automation
  (digest-lock, version-bump, and Devin PRs), so required approvers would
  only add friction to a pipeline that already gates on the required-check
  set. OpenSSF Scorecard reports this as Branch-Protection 3 and
  Code-Review 0; that is the recorded trade-off, not an oversight.
- The same posture explains the remaining scorecard zeros: CII-Best-Practices
  (no badge application for a solo-maintained internal tool), Fuzzing (no
  fuzz harness — the deterministic gates are the verifier), and
  Signed-Releases (the human-created Git tag is unsigned; `release.yml`
  attests the published release artifacts). The ~6.6 aggregate score is a
  documented floor under these trade-offs, not a gap to chase.
- The Dependency graph must stay enabled for `dependency-review.yml` to
  evaluate pull requests.
- To rehearse the image gates, dispatch `publish-mech-images.yml` with
  `dry_run=true`. That run does not attest a candidate or publish a Release.
  For a real Release, wait for the attested pair on main before tagging.

## Dependency update sweep procedure

When sweeping dependencies to latest releases:

1. Refresh `EXPECTED` hashes from the repo's actual canonical files
   (`sha256sum`); never copy a value from another repo.
2. Regenerate every lockfile (`uv.lock` plus language-specific locks).
3. Grep the whole repo for the previous version literals to catch a
   second hardcoded copy outside the checker's covered files.
4. Verify heavyweight pins end-to-end (download the artifact and run it);
   "latest" is not always adoptable.
5. Newly fixable Debian CVEs can land between PR CI and the publish
   gate; done means post-merge publish and CI runs are green.

- 2026-10-29: Added a `pull_request` dry-run
  rehearsal to `publish-mech-images.yml` and
  `scripts/trivy_gate_triage.py`. Extended the dependency checker with
  SDK lock checks: `sdk-litellm-pin` detects a changed upstream litellm
  constraint shape (the publish Re-resolve needles may be stale) and
  `sdk-lock-resolution` flags when the upstream uv.lock already fixes
  every floored package so the step can be reduced or dropped.
- 2026-10-29: Added `scripts/lint_workflows_local.sh`, which runs
  the same pinned actionlint + zizmor checks as workflow-lint.yml locally
  before pushing workflow edits.
- 2026-10-30: `pull_request` publish rehearsals now switch buildx to the
  `docker` driver for the server image build so the `--load`-built tools
  tag resolves from the local daemon; real publishes keep the
  docker-container driver for `--push`/multi-arch.

- 2026-11-29: Dependency sweep. sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9`
  -> `==0.13.10`, zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.5,
  anchore/sbom-action v0.24.4 where used. Repo-specific updates: pydantic lock 2.14.3 -> 2.14.4; packaging 26.3 -> 26.4.
  Full changelog review:
  [SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).

- 2026-11-30: Dependency sweep. sdk/tools `==1.64.1` -> `==1.65.0`;
  Python lockfiles regenerated with current compatible transitive versions.
  Repo-specific updates: pydantic lock 2.14.3 -> 2.14.4; browser-use chain realigned to the family resolution.
  Full changelog review:
  [SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

- 2026-12-10: Dependency sweep. sdk/tools `==1.66.0` -> `==1.67.0`,
  codeql-action v4.39.5 -> v4.39.6; Python lockfiles regenerated without a
  broad transitive upgrade. The fixed OpenHands server-image cross-spawn Trivy deferral was retired.
  Full changelog review:
  [SDK v1.67.0 feature evaluation](research/sdk-v1.67.0-feature-evaluation.md).

- 2026-12-26: Dependency sweep. mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
  Repo-specific updates: build123d `0.14.0` -> `0.15.0`.

- 2026-12-18: Dependency sweep. sdk/tools `==1.67.0` -> `==1.73.1`,
  uv `==0.13.13` -> `==0.14.0`, pytest-xdist `3.8.0` -> `3.9.0`,
  ruff `0.17.6` -> `0.17.8`, and codeql-action v4.39.6 -> v4.39.7.
  Python lockfiles were regenerated with uv 0.14.0, including checker-visible
  transitive maintenance updates.
  The dependency checkers now parse uv dry-run update lines from stderr as well
  as stdout because uv 0.14.0 emits those lines on stderr; this keeps the
  transitive-drift surface exhaustive.
  Full shared changelog review:
  [SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).
  No repo-specific external tool pin changed in this sweep.

2026-12-18 publish-gate follow-up: the refreshed Trivy DB reports
CVE-2026-97044/97047/97048/97049/97050/97053 in the upstream agent-server
image's bundled rootlesskit, docker-buildx, and docker-compose binaries
(golang.org/x/net before 0.64.0 and Go stdlib before 1.27.5). These binaries
are upstream release payloads that this repository does not build, so the IDs
are waived to 2027-03-18 and re-verified on the next SDK/server-image bump.

2026-12-18 publish-cache hardening: the tools-image publish build now passes a
per-run `SECURITY_UPDATE_CACHE_BUSTER` build argument and the Dockerfile uses it
in the final apt security-refresh layer. This preserves cache reuse for heavy
toolchain/dependency layers while preventing a stale cached apt layer from
hiding security fixes that were published after the pinned base digest. Local
builds keep the deterministic `local` default.
