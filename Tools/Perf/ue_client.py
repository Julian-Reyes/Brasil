"""Persistent Unreal Python Remote Execution client for Tools/Perf.

Reuses the macOS BSD multicast/unicast workaround from Tools/GeoPipeline/unreal/ue_remote.py,
and keeps a single command connection open across multiple remote Python calls so benchmark
steps incur minimal overhead and never block the Unreal GameThread during waits.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

# Locate UE's remote_execution.py across macOS / Windows installs
_CANDIDATE_ENGINE_PY = [
    os.environ.get("UE_PYTHON_REMOTE_DIR", ""),
    "/Users/Shared/Epic Games/UE_5.8/Engine/Plugins/Experimental/PythonScriptPlugin/Content/Python",
    "C:/Program Files/Epic Games/UE_5.8/Engine/Plugins/Experimental/PythonScriptPlugin/Content/Python",
]


def _import_rex():
    for cand in _CANDIDATE_ENGINE_PY:
        if cand and Path(cand).is_dir():
            if cand not in sys.path:
                sys.path.insert(0, cand)
            break
    import remote_execution as rex  # type: ignore
    return rex


rex = _import_rex()

# macOS workaround: editor binds discovery socket to 127.0.0.1:6766; BSD stacks drop
# multicast packets on unicast-bound sockets, so send both multicast + unicast and bind "".
if sys.platform == "darwin":
    _Broadcast = rex._RemoteExecutionBroadcastConnection

    def _init_socket_any(self):
        bind_address = self._config.multicast_bind_address
        self._config.multicast_bind_address = ""
        try:
            sock = rex._socket.socket(rex._socket.AF_INET, rex._socket.SOCK_DGRAM, rex._socket.IPPROTO_UDP)
            sock.setsockopt(rex._socket.SOL_SOCKET, rex._socket.SO_REUSEPORT, 1)
            sock.bind(("", self._config.multicast_group_endpoint[1]))
            iface = rex._socket.inet_aton(bind_address)
            sock.setsockopt(rex._socket.IPPROTO_IP, rex._socket.IP_MULTICAST_LOOP, 1)
            sock.setsockopt(rex._socket.IPPROTO_IP, rex._socket.IP_MULTICAST_TTL, self._config.multicast_ttl)
            sock.setsockopt(rex._socket.IPPROTO_IP, rex._socket.IP_MULTICAST_IF, iface)
            sock.setsockopt(
                rex._socket.IPPROTO_IP,
                rex._socket.IP_ADD_MEMBERSHIP,
                rex._socket.inet_aton(self._config.multicast_group_endpoint[0]) + iface,
            )
            sock.settimeout(0.1)
            self._broadcast_socket = sock
        finally:
            self._config.multicast_bind_address = bind_address

    def _broadcast_both(self, message):
        data = message.to_json_bytes()
        self._broadcast_socket.sendto(data, self._config.multicast_group_endpoint)
        self._broadcast_socket.sendto(
            data, (self._config.multicast_bind_address, self._config.multicast_group_endpoint[1])
        )

    _Broadcast._init_broadcast_socket = _init_socket_any
    _Broadcast._broadcast_message = _broadcast_both


JSON_MARKER = "__PERF_JSON__:"


class UEClient:
    """Context manager maintaining a persistent connection to a running Unreal Editor."""

    def __init__(self, bind_address: str = "127.0.0.1", timeout: float = 20.0):
        self.bind_address = bind_address
        self.timeout = timeout
        self._remote: Any = None

    def __enter__(self) -> "UEClient":
        cfg = rex.RemoteExecutionConfig()
        cfg.multicast_bind_address = self.bind_address
        self._remote = rex.RemoteExecution(cfg)
        self._remote.start()
        deadline = time.time() + self.timeout
        while not self._remote.remote_nodes and time.time() < deadline:
            time.sleep(0.15)
        if not self._remote.remote_nodes:
            self._remote.stop()
            self._remote = None
            raise RuntimeError(
                "No running Unreal Editor found via Remote Execution. "
                "Ensure Unreal Editor is open and Python Remote Execution is enabled (127.0.0.1)."
            )
        self._remote.open_command_connection(self._remote.remote_nodes[0]["node_id"])
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._remote is not None:
            try:
                self._remote.stop()
            finally:
                self._remote = None

    def run(self, code: str, args: dict[str, Any] | None = None) -> tuple[str, dict[str, Any] | None]:
        """Execute Python code in UE; returns (stdout_text, parsed_json_if_emitted)."""
        assert self._remote is not None, "UEClient must be used inside a with-block"
        prefix = f"import unreal, json\nARGS = json.loads({json.dumps(args or {})!r})\n"
        res = self._remote.run_command(prefix + code, unattended=True, exec_mode=rex.MODE_EXEC_FILE)
        lines = [entry.get("output", "").rstrip("\r\n") for entry in res.get("output", [])]
        if not res.get("success"):
            err = res.get("result") or "\n".join(lines)
            raise RuntimeError(f"Unreal remote command failed:\n{err}")
        parsed = None
        clean_lines = []
        for line in lines:
            if JSON_MARKER in line:
                payload = line.split(JSON_MARKER, 1)[1]
                parsed = json.loads(payload)
            else:
                clean_lines.append(line)
        return "\n".join(clean_lines), parsed

    def run_json(self, code: str, args: dict[str, Any] | None = None) -> Any:
        """Execute Python code that assigns `RESULT` and return it decoded from JSON."""
        wrapped = (
            code
            + f"\nprint({JSON_MARKER!r} + json.dumps(RESULT, default=str))\n"
        )
        out, parsed = self.run(wrapped, args=args)
        if parsed is None:
            raise RuntimeError(f"Expected JSON result from Unreal, got output:\n{out}")
        return parsed
