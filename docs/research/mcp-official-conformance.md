# Official MCP server conformance: 2026-07-28

## Question

Does a released Python MCP server pass the official, frozen server requirements for the stateless `2026-07-28` protocol revision, rather than only repository-authored transport fixtures?

## Immutable inputs

- Python SDK: [`v2.4.1`](https://github.com/modelcontextprotocol/python-sdk/tree/8472c8a24364fe3015cae5948de5f58904edd708), commit `8472c8a24364fe3015cae5948de5f58904edd708`.
- Official conformance runner: [`0.2.0`](https://github.com/modelcontextprotocol/conformance/tree/42652fa94e5797dab97380c765564ecb2d4ccbbe), commit `42652fa94e5797dab97380c765564ecb2d4ccbbe`.
- Frozen requirements: [`requirements/2026-07-28.yaml`](https://github.com/modelcontextprotocol/conformance/blob/42652fa94e5797dab97380c765564ecb2d4ccbbe/requirements/2026-07-28.yaml).
- Normative protocol: [MCP 2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28), released 2026-07-28.

The workflow checks out both source repositories at immutable commits, installs the SDK's frozen workspace, builds the official runner with its lockfile, and invokes the frozen server requirement set. The test target is the SDK's own `mcp-everything-server` fixture, not a locally reimplemented protocol server.

## Reproduction

The canonical command executed by CI is:

```sh
node upstream-conformance/dist/index.js server \
  --url http://127.0.0.1:3000/mcp \
  --requirements 2026-07-28 \
  --timeout 30000 \
  --verbose
```

The runner's requirement manifest deliberately freezes which scenarios counted for the published specification revision. This avoids silently changing the acceptance target when the current conformance suite gains scenarios later. The run emits raw runner and server logs as a workflow artifact.

## Acceptance and interpretation

- A passing run establishes only the server-side official conformance scenarios in the frozen 2026-07-28 requirement set for this exact SDK and fixture revision.
- It does not establish client conformance, OAuth authorization-server conformance, SDK Tier 1 status, application authorization, tenant isolation, durable side-effect semantics, production readiness, or compatibility with other SDK versions.
- The conformance project distinguishes scored requirements from `not_scored` pending, extension, and post-release scenarios. Preserve those distinctions in any report; do not convert all executed cases into a conformance pass rate.
- Re-run only when either immutable input changes or a deliberately versioned comparison is added. Do not float `main`, package tags, or the latest conformance suite into this baseline.

## Why this is separate from the existing experiments

The repository's stateless transport and pagination experiments use targeted protocol/runtime fixtures. This adds an independent acceptance layer: the official runner drives the SDK server against the protocol publisher's frozen requirements. A passing official run complements, rather than replaces, those application-specific negative controls.
