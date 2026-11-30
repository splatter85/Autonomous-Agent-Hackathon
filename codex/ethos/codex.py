"""Small, inspectable JSON-RPC transport for a locally launched Codex app-server.

This is a transport, not an admission policy or a delivery ledger. In particular,
an RPC response does not prove that a turn was consumed or completed; callers
must reconcile native thread/turn state and any late responses before retrying.
"""

from __future__ import annotations

from collections import deque
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
from typing import Any


class NativeRefusal(RuntimeError):
    """The server returned a JSON-RPC error; its contents are available as error.

    This identifies a native error response, not a general guarantee that an
    operation had no effects. Interpret that response under the method contract.
    """

    def __init__(self, method: str, request_id: int, error: Any):
        self.method, self.request_id, self.error = method, request_id, error
        super().__init__(f"{method} returned a native JSON-RPC error: {error}")


class DeliveryUnknown(RuntimeError):
    """No definitive response was received; do not automatically retry."""

    def __init__(self, method: str, request_id: int | str | None, reason: str):
        self.method, self.request_id, self.reason = method, request_id, reason
        super().__init__(f"{method} delivery/result unknown (id={request_id}): {reason}")


def text_input(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text, "text_elements": []}


def dynamic_result(text: str, *, success: bool = True) -> dict[str, Any]:
    return {"contentItems": [{"type": "inputText", "text": text}], "success": success}


class AppServer:
    """Own one child app-server and expose its raw asynchronous RPC messages."""

    def __init__(self, command: str, cwd: Path):
        self.command = str(command)
        self.cwd = Path(cwd)
        self.events: queue.Queue[dict[str, Any]] = queue.Queue()
        self._process: subprocess.Popen[str] | None = None
        self._pending: dict[int, queue.Queue[Any]] = {}
        self._dynamic: set[int | str] = set()
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._next_id = 1
        self._started = False
        self._closed = False
        self._failure: str | None = None
        self._stderr: deque[str] = deque(maxlen=200)

    @property
    def alive(self) -> bool:
        return (self._process is not None and self._process.poll() is None
                and not self._closed and self._failure is None)

    @property
    def stderr(self) -> list[str]:
        """Recent diagnostic lines; may contain sensitive server output."""
        with self._lock:
            return list(self._stderr)

    def start(self) -> Any:
        with self._lock:
            if self._started or self._closed:
                raise RuntimeError("AppServer instances can be started only once")
            self._started = True
        kwargs: dict[str, Any] = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        self._process = subprocess.Popen(
            [self.command, "app-server"], cwd=str(self.cwd), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", errors="replace", bufsize=1, **kwargs,
        )
        threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()
        try:
            result = self.request("initialize", {
                "clientInfo": {"name": "agentware-ethos", "version": "1"},
                "capabilities": {"experimentalApi": True},
            })
            self._send({"method": "initialized", "params": {}}, "initialized", None)
            return result
        except BaseException:
            self.close()
            raise

    def request(self, method: str, params: Any, *, timeout: float = 30.0) -> Any:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        result_queue: queue.Queue[Any] = queue.Queue(maxsize=1)
        with self._lock:
            if self._closed or self._failure or not self.alive:
                raise DeliveryUnknown(method, None, self._failure or "server is not running")
            request_id = self._next_id
            self._next_id += 1
            self._pending[request_id] = result_queue
        try:
            self._send({"id": request_id, "method": method, "params": params}, method, request_id)
        except BaseException:
            with self._lock:
                self._pending.pop(request_id, None)
            raise
        try:
            response = result_queue.get(timeout=timeout)
        except queue.Empty:
            with self._lock:
                # If the reader already removed it, retrieve its queued result.
                still_pending = self._pending.pop(request_id, None)
            if still_pending is None:
                response = result_queue.get()
            else:
                raise DeliveryUnknown(method, request_id, "response timed out") from None
        if isinstance(response, DeliveryUnknown):
            raise DeliveryUnknown(method, request_id, response.reason)
        if "error" in response:
            raise NativeRefusal(method, request_id, response["error"])
        if "result" not in response:
            raise DeliveryUnknown(method, request_id, "malformed response")
        return response["result"]

    def respond(self, request_id: int | str, result: Any) -> None:
        """Answer an observed dynamic-tool request only, at most once."""
        payload = {"id": request_id, "result": result}
        # Validate before consuming the request; a failed write remains uncertain.
        json.dumps(payload, ensure_ascii=False, allow_nan=False)
        with self._lock:
            if request_id not in self._dynamic:
                raise ValueError("not an outstanding dynamic-tool request")
            self._dynamic.remove(request_id)
        self._send(payload, "item/tool/call response", request_id)

    def _send(self, message: dict[str, Any], method: str, request_id: int | str | None) -> None:
        line = json.dumps(message, ensure_ascii=False, allow_nan=False) + "\n"
        with self._write_lock:
            process = self._process
            if process is None or process.stdin is None or not self.alive:
                raise DeliveryUnknown(method, request_id, "server is not running")
            try:
                process.stdin.write(line)
                process.stdin.flush()
            except (OSError, ValueError) as exc:
                raise DeliveryUnknown(method, request_id, f"write failed: {exc}") from exc

    def _read_stdout(self) -> None:
        assert self._process is not None and self._process.stdout is not None
        reason = "server stdout closed"
        try:
            for line in self._process.stdout:
                try:
                    message = json.loads(line)
                    if not isinstance(message, dict):
                        raise ValueError("RPC message is not an object")
                except (ValueError, json.JSONDecodeError):
                    reason = "invalid JSON-RPC message"
                    break
                if "method" in message:
                    if message["method"] == "item/tool/call" and isinstance(message.get("id"), (str, int)):
                        with self._lock:
                            self._dynamic.add(message["id"])
                    self.events.put(message)
                else:
                    with self._lock:
                        target = self._pending.pop(message.get("id"), None)
                        if target is not None:
                            target.put_nowait(message)
                    if target is None:
                        # A late result is retained for the caller to reconcile.
                        self.events.put(message)
        except (OSError, ValueError):
            reason = "server stdout read failed"
        finally:
            self._fail_pending(reason)

    def _read_stderr(self) -> None:
        assert self._process is not None and self._process.stderr is not None
        try:
            for line in self._process.stderr:
                with self._lock:
                    self._stderr.append(line.rstrip("\r\n"))
        except (OSError, ValueError):
            pass

    def _fail_pending(self, reason: str) -> None:
        with self._lock:
            self._failure = self._failure or reason
            pending, self._pending = self._pending, {}
            for request_id, target in pending.items():
                target.put_nowait(DeliveryUnknown("request", request_id, reason))

    def close(self) -> None:
        """Stop only this instance's own child; safe to call repeatedly."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
        process = self._process
        if process is not None:
            if process.poll() is None:
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass  # The child exited between poll and terminate.
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        process.kill()
                    except ProcessLookupError:
                        pass
                    process.wait()
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except (OSError, ValueError):
                        pass
        self._fail_pending("server closed")
