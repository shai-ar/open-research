# Native MCP page-two output-schema refresh candidate

## Problem and prior evidence

Upstream python-sdk issue #4132 reports that a tool on a later tools/list page can return invalid structured content without native output-schema validation. The issue's reproduction and current maintainer policy were read on 2026-12-24: it remains open, unassigned, and has no help wanted label.

The released Python SDK v2.4.1 is pinned to commit 8472c8a24364fe3015cae5948de5f58904edd708; src/mcp/client/session.py has blob dc3abf1ea28cf7adb5282edb5d9ab4f76d3c218e. Current upstream main was also read and has the same session.py blob. In that source, ClientSession.validate_tool_result() refreshes a missing schema with cursorless self.list_tools(). Client._relist_tool() in client.py is a separate high-level recovery path and is not called by this session-level validation method.

Internal PR #83 already reproduces the release behavior with a real in-memory client/server and tests a caller-side guard. This proposal is distinct: it applies a small candidate change to an isolated checkout of the exact SDK release and verifies native session validation across pages. It does not modify or submit to the upstream repository.

## Candidate behavior

The local patch changes only the missing-schema refresh path in ClientSession.validate_tool_result():

- follow pagination cursors until the requested tool schema is absorbed or the listing ends;
- stop as soon as the requested tool is found, avoiding an unnecessary full catalog scan;
- cap traversal at 32 pages and reject a repeated cursor;
- preserve the existing PerRequestError translation and validate_tool_results=False opt-out.

The patch is a proposal for review, not an upstream fix. It is applied only inside the ephemeral CI checkout after the original release behavior is reproduced.

## Reproduction

The dedicated workflow checks out the immutable v2.4.1 commit, verifies the session.py blob, and installs the locked runtime with Python 3.12 and uv 0.9.5.

```sh
upstream-mcp/.venv/bin/python experiments/mcp_paginated_schema_runtime.py -v
git -C upstream-mcp apply --check experiments/patches/mcp-session-page-two-refresh.patch
git -C upstream-mcp apply experiments/patches/mcp-session-page-two-refresh.patch
upstream-mcp/.venv/bin/python experiments/mcp_paginated_schema_native_patch.py -v
```

The baseline is the unmodified released SDK. The candidate is the same runtime after the local patch. Eight acceptance tests cover invalid and valid page-two structured results, the single-page path, ordinary and empty repeated cursors, the 32-page bound, and validation opt-out. The empty cursor is explicitly treated as a valid opaque token. The existing baseline suite separately asserts the unchecked page-two negative control.

## Acceptance criteria

- The unmodified release reproduces the issue: repeated first-page listing and unchecked invalid structured content for a page-two tool.
- The candidate requests page two, caches the requested schema, and rejects invalid structured content through the native Client.call_tool() path.
- Valid structured content is accepted.
- A single-page listing remains one request.
- Empty-string cursors are forwarded unchanged, as required by the 2026-07-28 MCP pagination contract; repeated cursors and pagination beyond 32 pages fail closed.
- A pagination failure after the tool call explicitly reports that the tool already ran, reducing the risk that a caller treats schema-refresh failure as a safe-to-retry mutation.
- The explicit validation opt-out remains unchanged.
- The workflow verifies the exact source commit/blob and checks the local patch footprint.

## Contribution policy and coordination

The upstream CONTRIBUTING.md blob `12168748c112c6b2ae431aa29f79fb1eb2c686b4` requires an outside PR to link an open issue with a closing keyword and requires either maintainer assignment or a help wanted label. Issue #4132 was read on 2026-12-24 at 15:55:38Z; it remains open, unassigned, and unlabeled. Accordingly, this repository contains only a tested internal reproduction and candidate patch. No upstream issue comment, branch, pull request, or maintainer contact is made.

## Enterprise applicability and limitations

Structured output validation matters when agents feed tool results into financial approval, inventory, logistics, or other workflow decisions. This candidate would prevent an invalid typed result from silently bypassing the declared output schema when the tool is discovered on a later page.

The test uses an in-memory server/client and a synthetic schema. It does not test remote transports, authentication, concurrent catalog mutation, multi-process cache behavior, latency, throughput, or production server pagination. The 32-page cap is a defensive candidate default, not an upstream design decision. No security vulnerability, production deployment, or maintainer acceptance is claimed.
