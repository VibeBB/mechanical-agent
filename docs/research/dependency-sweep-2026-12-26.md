# Dependency sweep evaluation — 2026-12-26

Scope: all dependency surfaces reported by this repository's
`scripts/check_dependency_updates.py`. The lockfile was regenerated with the
pinned uv 0.14.0, heavyweight external artifacts were downloaded and hash
verified where applicable, and the checker was rerun after the edits with
zero non-deferred outdated rows and zero fetch failures.

## Common MCP and Python evaluation

### mcp / mcp-types 2.3.0 -> 2.4.1

The complete 2.4.0 and 2.4.1 release notes were reviewed.

2.4.0 adds a batteries-included client OAuth API, provisional Agent Skills
support, public protocol-extension points, typed middleware, richer client
and server controls, faster bounded validation, stricter Host/Origin
validation, OAuth interoperability fixes, and dedicated transport-error
subclasses. Compatibility changes include requiring Python 3.11+ (3.10 is
dropped), compact JSON serialization for non-string structured content,
changed protocol/error behavior in several HTTP paths, cancellation of
Streamable HTTP sessions when the client context closes, and new
deprecation warnings.

The plugins already require Python 3.12+ and expose deterministic local
stdio MCP tools. The OAuth client, Skills extension, custom protocol
extension API, and middleware are not adopted: authentication and skill
installation belong to the OpenHands/AgentCanvas host boundary, and adding
parallel extension machinery would conflict with the repository rule to
delegate agent infrastructure to the OpenHands SDK. Dedicated transport
error subclasses are useful but no current stdio server path retries remote
HTTP sessions, so there is no call-site to migrate. The validation,
serialization, Host/Origin, and error-handling hardening is adopted
implicitly through the runtime update. The existing explicit JSON-schema
input validation remains necessary because it is a repository invariant.

2.4.1 additionally bounds nested JSON decoding before Pydantic validation,
bounds multi-select elicitation lists, truncates formatted Rich log
messages, and disables expensive keyword highlighting. These are
denial-of-service hardening fixes and are adopted without invocation
changes.

### step-security/harden-runner v2.24.0 -> v2.24.1

The release notes were reviewed. v2.24.1 suppresses enterprise-tier
diagnostic logs in post-job output for public repositories, enables file
monitoring on supported third-party Linux runners, and updates seven
dependencies for security vulnerabilities. The repositories run audit mode
on GitHub-hosted Linux runners; no workflow egress policy or enterprise
feature changes. The security dependency refresh is adopted as a SHA and
comment pin update across the family, and the canonical shared-workflow
hashes were refreshed from each repository's actual files.

### Transitive Python maintenance updates

The remaining `uv.lock` moves were reviewed as maintenance updates from
upstream changelogs/release metadata. They are transitive support libraries
of the OpenHands SDK/MCP/tooling chain rather than direct product APIs. No
repository feature is adopted from them; adoption is limited to the tested
lock refresh.

| Package(s) | Move | Evaluation |
| --- | --- | --- |
| authlib | 1.9.12 -> 1.10.0 | Authentication-library maintenance pulled by the SDK chain; no direct use. |
| boto3 / botocore / s3transfer | 1.45.3 -> 1.45.8 / 0.19.4 -> 0.19.5 | AWS service-model and transfer fixes; no direct use. |
| cyclopts | 5.8.0 -> 5.10.0 | CLI support-library maintenance; no direct use. |
| fakeredis | 2.41.0 -> 2.42.0 | Test-support compatibility fixes; no product API. |
| fastmcp / fastmcp-slim | 4.2.10 -> 4.2.11 | MCP-stack alignment fixes consumed through OpenHands. |
| filelock | 4.6.2 -> 4.7.0 | Locking maintenance; no direct use. |
| griffelib | 2.4.1 -> 2.5.0 | Static-analysis support-library maintenance. |
| httpx2 / httpcore2 / hyperframe | 2.18.1 -> 2.18.2 / 6.1.0 -> 6.2.1 | HTTP transport/framing correctness fixes. |
| litellm | 1.108.33 -> 1.108.35 | Constraint-limited provider metadata/runtime fixes; newer PyPI lines remain outside the OpenHands SDK constraint. |
| posthog | 8.17.12 -> 8.20.1 | Telemetry dependency maintenance inside the SDK chain; no configuration change. |
| protobuf | 7.37.0 -> 7.37.1 | Binary/runtime patch. |
| pygments | 2.21.0 -> 2.21.1 | Lexer/display patch. |
| pypdf / pypdfium2 | 7.4.1 -> 7.4.2 / 5.15.2 -> 5.16.0 where present | PDF parsing/rendering maintenance. |
| python-multipart | 0.0.36 -> 0.0.37 | Multipart parser patch. |
| regex | 2026.12.10 -> 2026.12.25 | Regex engine maintenance. |
| reportlab | 5.1.3 -> 5.2.0 | PDF-generation maintenance. |
| rpds-py | 2026.9.1 -> 2026.12.2 | Persistent data-structure backend maintenance. |
| soupsieve | 4.1.5 -> 4.1.6 | CSS selector patch. |
| sse-starlette | 4.0.1 -> 4.0.2 | SSE compatibility patch. |
| starlette | 1.10.0 -> 1.11.2 | Web-framework maintenance consumed transitively. |

## Repository-specific evaluation: build123d 0.14.0 -> 0.15.0

The complete 0.15.0 release notes were reviewed. This is an intentionally
API-stabilizing release before 1.0 with breaking changes. The largest change
is the migration from `cadquery-ocp`/`OCP` to `nanocct`; this repository does
not reach through `.wrapped` or call kernel objects directly, but export
provenance did probe `OCP` for its version. That probe was migrated to
`nanocct`, and provenance now records the actual `nanocct` runtime instead of
reporting a misleading `ocp: unknown` value.

The breaking constructor/sweep/mass-property changes were checked against
`src/mech`: the generators use the high-level build123d API and do not call
the affected sweep keyword transitions, bare-number point forms, positional
`Circle`/`JernArc` forms removed by the new leading parameters,
`matrix_of_inertia`/`principal_properties`/`static_moments`,
`find_intersection_points`, VTK exports, or deprecated `is_frenet` mode.
The full pytest suite and the doctor boolean probe passed on 0.15.0. The
new topology/`Shape` behavior is adopted implicitly; no additional product
feature is exposed because the brief/generator contract is unchanged.


## Follow-up server-image dependency evaluation: code-server, npm bundles, and docutils

code-server 4.150.x and 4.151.0 release notes were reviewed after the
December 20 waiver expired. The behavior changes are editor authentication,
proxy, and UI maintenance rather than server launch contract changes, so no
product feature is adopted. code-server 4.151.0 is adopted because its
archives carry Node 24.22.3, undici 7.30.5, tar 7.5.24, and fixed ws copies;
both Linux archive hashes were verified before adding the workflow
replacement pins.

The npm/pacote tree still uses tar's callback and Node-stream APIs, which
tar 8 removes, so tar 8 cannot be forced into npm without breaking the
package manager. tar 7.5.24 is the latest compatible 7.x release and clears
the one advisory fixed on that line; the remaining v8-only advisories stay
time-boxed upstream waivers. http-cache-semantics 4.3.0 is adopted as the
current compatible cache-correctness fix. Both registry tarballs are
sha256-verified before the vendored trees are replaced in place. The SDK
uv.lock re-resolution now also covers docutils; a test resolution of SDK
v1.73.1 reached docutils 0.23.2. The dependency checker tracks the npm
repatch pins, the workflow code-server replacement pin, and the docutils
floor.
