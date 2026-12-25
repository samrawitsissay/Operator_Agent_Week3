import unittest
from types import SimpleNamespace

from app.relay.worker import process_message


class FakeClient:
    def __init__(self):
        self.calls = []

    async def call_tool(self, name, args):
        self.calls.append((name, args))
        return SimpleNamespace(
            is_error=False,
            structured_content={"ok": True},
            content=[],
        )


class TestRelayWorker(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.relay = FakeClient()
        self.local = FakeClient()
        self.schemas = {
            "describe": {"required": []},
            "status": {"required": []},
            "start_session": {"required": []},
            "deliver": {
                "required": [
                    "run_id", "event_id", "kind",
                    "virtual_now", "payload"
                ]
            },
            "stop": {
                "required": [
                    "run_id", "stop_id", "reason", "virtual_now"
                ]
            },
        }

    async def test_valid_call_uses_envelope_run_id(self):
        item = {
            "message_id": "msg-001",
            "run_id": "run-001",
            "kind": "call",
            "tool": "deliver",
            "args": {
                "event_id": "event-001",
                "kind": "test",
                "virtual_now": "2026-12-25T12:00:00Z",
                "payload": {},
            },
        }

        await process_message(
            item, self.relay, self.local, self.schemas
        )

        local_calls = [
            call for call in self.local.calls
            if call[0] == "deliver"
        ]

        self.assertEqual(len(local_calls), 1)
        self.assertEqual(local_calls[0][1]["run_id"], "run-001")
        self.assertEqual(self.relay.calls[0][0], "endpoint_inbox_ack")
        self.assertEqual(self.relay.calls[-1][0], "endpoint_reply")

    async def test_mismatched_run_id_is_rejected(self):
        item = {
            "message_id": "msg-002",
            "run_id": "run-001",
            "kind": "call",
            "tool": "deliver",
            "args": {
                "run_id": "run-OTHER",
                "event_id": "event-002",
                "kind": "test",
                "virtual_now": "2026-12-25T12:00:00Z",
                "payload": {},
            },
        }

        await process_message(
            item, self.relay, self.local, self.schemas
        )

        self.assertEqual(len(self.local.calls), 0)
        reply_call = self.relay.calls[-1]
        self.assertEqual(reply_call[0], "endpoint_reply")
        self.assertEqual(
            reply_call[1]["error"]["code"], "invalid_message"
        )

    async def test_unsupported_tool_is_rejected(self):
        item = {
            "message_id": "msg-003",
            "run_id": "run-001",
            "kind": "call",
            "tool": "delete_everything",
            "args": {},
        }

        await process_message(
            item, self.relay, self.local, self.schemas
        )

        self.assertEqual(len(self.local.calls), 0)
        self.assertEqual(self.relay.calls[-1][0], "endpoint_reply")
        self.assertEqual(
            self.relay.calls[-1][1]["error"]["code"],
            "invalid_message",
        )

    async def test_probe_is_acknowledged_and_replied_to(self):
        item = {
            "message_id": "msg-004",
            "run_id": "run-001",
            "kind": "probe",
            "request": {},
        }

        await process_message(
            item, self.relay, self.local, self.schemas
        )

        self.assertEqual(self.relay.calls[0][0], "endpoint_inbox_ack")
        self.assertEqual(self.relay.calls[-1][0], "endpoint_reply")
        self.assertEqual(len(self.local.calls), 0)


if __name__ == "__main__":
    unittest.main()
