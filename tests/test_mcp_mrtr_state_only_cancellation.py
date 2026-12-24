"""Verify cancellation during MCP state-only pacing prevents another request."""
import importlib.util
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("mcp"),
                     "requires the pinned MCP runtime environment")
class StateOnlyCancellationTests(unittest.TestCase):
    def test_cancellation_during_backoff_prevents_retry_dispatch(self):
        import anyio
        from mcp.client._input_required import run_input_required_driver
        from mcp.types import InputRequiredResult

        sleeps = []
        retries = []
        original_sleep = anyio.sleep
        scope_ref = {}

        async def fake_sleep(delay):
            sleeps.append(delay)
            scope_ref["scope"].cancel()
            await original_sleep(0)

        async def dispatch(key, request):
            raise AssertionError("state-only leg must not dispatch input")

        async def retry(responses, state):
            retries.append((responses, state))
            return "unexpected retry"

        async def exercise():
            with anyio.CancelScope() as scope:
                scope_ref["scope"] = scope
                with patch("mcp.client._input_required.anyio.sleep", new=fake_sleep):
                    await run_input_required_driver(
                        InputRequiredResult(input_requests={}, request_state="opaque-state"),
                        dispatch=dispatch,
                        retry=retry,
                        max_rounds=3,
                    )
            return scope.cancel_called

        self.assertTrue(anyio.run(exercise))
        self.assertEqual(sleeps, [0.05])
        self.assertEqual(retries, [])


if __name__ == "__main__":
    unittest.main()
