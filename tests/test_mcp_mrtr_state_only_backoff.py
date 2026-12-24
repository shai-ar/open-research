"""Pin MCP SEP-2322 state-only retry pacing without wall-clock sleeps."""
import importlib.util
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("mcp"),
                     "requires the pinned MCP runtime environment")
class StateOnlyBackoffTests(unittest.TestCase):
    def test_state_only_legs_use_exponential_backoff_with_a_cap(self):
        import anyio
        from mcp.client._input_required import run_input_required_driver
        from mcp.types import InputRequiredResult

        sleeps, retries = [], []

        async def fake_sleep(delay):
            sleeps.append(delay)

        async def fail_if_dispatched(key, request):
            raise AssertionError("state-only result must not dispatch input")

        async def retry(responses, state):
            retries.append((responses, state))
            if len(retries) == 6:
                return "complete"
            return InputRequiredResult(input_requests={}, request_state=f"state-{len(retries)}")

        async def exercise():
            with patch("mcp.client._input_required.anyio.sleep", new=fake_sleep):
                return await run_input_required_driver(
                    InputRequiredResult(input_requests={}, request_state="initial"),
                    dispatch=fail_if_dispatched,
                    retry=retry,
                    max_rounds=6,
                )

        self.assertEqual(anyio.run(exercise), "complete")
        self.assertEqual(sleeps, [0.05, 0.1, 0.2, 0.25, 0.25, 0.25])
        self.assertEqual(retries, [
            (None, "initial"),
            (None, "state-1"),
            (None, "state-2"),
            (None, "state-3"),
            (None, "state-4"),
            (None, "state-5"),
        ])

    def test_input_request_resets_state_only_backoff(self):
        import anyio
        from mcp.client._input_required import run_input_required_driver
        from mcp.types import ElicitRequest, ElicitRequestFormParams, ElicitResult, InputRequiredResult

        sleeps, dispatches, retries = [], [], []

        async def fake_sleep(delay):
            sleeps.append(delay)

        async def dispatch(key, request):
            dispatches.append((key, request))
            return ElicitResult(action="accept", content={"approved": True})

        states = [
            InputRequiredResult(input_requests={}, request_state="state-only-1"),
            InputRequiredResult(
                input_requests={"approval": ElicitRequest(params=ElicitRequestFormParams(
                    message="Approve test", requested_schema={"type": "object"}))},
                request_state="with-input",
            ),
            InputRequiredResult(input_requests={}, request_state="state-only-2"),
            InputRequiredResult(input_requests={}, request_state="state-only-3"),
            "complete",
        ]

        async def retry(responses, state):
            retries.append((responses, state))
            return states[len(retries) - 1]

        async def exercise():
            with patch("mcp.client._input_required.anyio.sleep", new=fake_sleep):
                return await run_input_required_driver(
                    InputRequiredResult(input_requests={}, request_state="initial"),
                    dispatch=dispatch,
                    retry=retry,
                    max_rounds=5,
                )

        self.assertEqual(anyio.run(exercise), "complete")
        self.assertEqual(sleeps, [0.05, 0.1, 0.05, 0.1])
        self.assertEqual([state for _, state in retries],
                         ["initial", "state-only-1", "with-input", "state-only-2", "state-only-3"])
        self.assertEqual([key for key, _ in dispatches], ["approval"])
        self.assertEqual(retries[2][0], {"approval": ElicitResult(
            action="accept", content={"approved": True})})


if __name__ == "__main__":
    unittest.main()
