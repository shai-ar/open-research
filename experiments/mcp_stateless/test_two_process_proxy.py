"""Two-process localhost proxy contract for stateless MCP worker routing.

Synthetic worker identities only. This does not test authentication or durable
application state; it proves that real independent processes can serve
successive requests through a simple round-robin HTTP proxy.
"""
from __future__ import annotations

import itertools
import json
import multiprocessing
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import uvicorn
from mcp.server import MCPServer


PROTOCOL_VERSION = "2026-07-28"
ALLOWED_HOST = "127.0.0.1:8000"


def _worker_process(name: str, port: int) -> None:
    server = MCPServer(name)

    @server.tool()
    def identify_worker() -> str:
        """Return the identity of this process-local worker."""
        return name

    uvicorn.run(
        server.streamable_http_app(json_response=True),
        host="127.0.0.1",
        port=port,
        log_level="error",
        access_log=False,
    )


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_listening(port: int, process: multiprocessing.Process) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if not process.is_alive():
            raise AssertionError(f"worker process exited early: {process.exitcode}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.05)
    raise AssertionError(f"worker did not listen on 127.0.0.1:{port}")


def _proxy_handler(backends: list[tuple[str, int]]):
    routes = itertools.cycle(backends)
    route_lock = threading.Lock()

    class RoundRobinProxy(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            with route_lock:
                host, port = next(routes)
            request = urllib.request.Request(
                f"http://{host}:{port}{self.path}",
                data=body,
                method="POST",
                headers={
                    "Accept": self.headers.get("Accept", "application/json, text/event-stream"),
                    "Content-Type": self.headers.get("Content-Type", "application/json"),
                    "MCP-Protocol-Version": self.headers.get("MCP-Protocol-Version", PROTOCOL_VERSION),
                    "Mcp-Method": self.headers.get("Mcp-Method", "tools/call"),
                    "Mcp-Name": self.headers.get("Mcp-Name", "identify_worker"),
                    # The pinned SDK's host allowlist is intentionally held constant;
                    # the TCP destination still varies between worker processes.
                    "Host": ALLOWED_HOST,
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=5) as response:
                    payload = response.read()
                    status = response.status
                    content_type = response.headers.get("Content-Type", "application/json")
            except urllib.error.HTTPError as error:
                payload = error.read()
                status = error.code
                content_type = error.headers.get("Content-Type", "application/json")

            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, _format: str, *_args: object) -> None:
            pass

    return RoundRobinProxy


def _request_body(request_id: int) -> bytes:
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": "identify_worker",
                "arguments": {},
                "_meta": {
                    "io.modelcontextprotocol/protocolVersion": PROTOCOL_VERSION,
                    "io.modelcontextprotocol/clientInfo": {
                        "name": "open-research-two-process-probe",
                        "version": "1",
                    },
                    "io.modelcontextprotocol/clientCapabilities": {},
                },
            },
        }
    ).encode()


class TwoProcessProxyTests(unittest.TestCase):
    def test_round_robin_proxy_reaches_two_independent_worker_processes(self):
        context = multiprocessing.get_context("spawn")
        worker_ports = [_free_port(), _free_port()]
        workers = [
            context.Process(target=_worker_process, args=(name, port), daemon=True)
            for name, port in zip(("worker-a", "worker-b"), worker_ports)
        ]
        proxy = None
        proxy_thread = None
        try:
            for process in workers:
                process.start()
            for process, port in zip(workers, worker_ports):
                _wait_listening(port, process)

            proxy = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _proxy_handler([("127.0.0.1", port) for port in worker_ports]),
            )
            proxy_thread = threading.Thread(target=proxy.serve_forever, daemon=True)
            proxy_thread.start()

            observed = []
            for request_id in (1, 2):
                request = urllib.request.Request(
                    f"http://127.0.0.1:{proxy.server_port}/mcp",
                    data=_request_body(request_id),
                    method="POST",
                    headers={
                        "Accept": "application/json, text/event-stream",
                        "Content-Type": "application/json",
                        "MCP-Protocol-Version": PROTOCOL_VERSION,
                        "Mcp-Method": "tools/call",
                        "Mcp-Name": "identify_worker",
                    },
                )
                with urllib.request.urlopen(request, timeout=5) as response:
                    payload = json.loads(response.read())
                    self.assertEqual(response.status, 200)
                    self.assertNotIn("Mcp-Session-Id", response.headers)
                self.assertEqual(payload["id"], request_id)
                self.assertEqual(payload["result"]["resultType"], "complete")
                observed.append(payload["result"]["content"][0]["text"])

            self.assertEqual(observed, ["worker-a", "worker-b"])
            self.assertTrue(all(process.is_alive() for process in workers))
        finally:
            if proxy is not None:
                proxy.shutdown()
                proxy.server_close()
            if proxy_thread is not None:
                proxy_thread.join(timeout=2)
            for process in workers:
                if process.is_alive():
                    process.terminate()
                process.join(timeout=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
