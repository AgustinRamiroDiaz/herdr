"""Hermes plugin installed by Herdr to report resumable session identity."""

# HERDR_INTEGRATION_ID=hermes
# HERDR_INTEGRATION_VERSION=6

from __future__ import annotations

import os
import subprocess
import time

_SOURCE = "herdr:hermes"
_AGENT = "hermes"
_INTERACTIVE_PLATFORMS = {"cli", "tui", "desktop", "acp"}


def _client_env():
    """The pane client's environment. Hooks run in Hermes's shared gateway, whose own
    environment has no HERDR_*: the client's arrives bound to its session (listed in
    terminal.client_env_passthrough). Older Hermes runs hooks in the pane's process."""
    try:
        from agent.session_client_env import bound_client_env

        bound = bound_client_env()
    except Exception:
        bound = None
    return os.environ if bound is None else bound


def _send_session(session_id: str, start_source: str) -> None:
    env = _client_env()
    pane_id = env.get("HERDR_PANE_ID", "").strip() if env.get("HERDR_ENV") == "1" else ""
    if not pane_id:
        return
    command = [
        env.get("HERDR_BIN_PATH") or "herdr",
        "pane",
        "report-agent-session",
        pane_id,
        "--source",
        _SOURCE,
        "--agent",
        _AGENT,
        "--seq",
        str(time.time_ns()),
        "--agent-session-id",
        session_id,
        "--session-start-source",
        start_source,
    ]
    try:
        kwargs = {
            "timeout": 1,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            # the herdr CLI finds its server through HERDR_SOCKET_PATH
            "env": {**os.environ, **{k: v for k, v in env.items() if k.startswith("HERDR_")}},
        }
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        subprocess.run(command, check=False, **kwargs)
    except Exception:
        pass


def _report_session(start_source: str, **kwargs) -> None:
    if kwargs.get("platform") not in _INTERACTIVE_PLATFORMS:
        return
    session_id = kwargs.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        return
    _send_session(session_id, start_source)


def _session_started(**kwargs) -> None:
    _report_session("startup", **kwargs)


def _session_reset(**kwargs) -> None:
    _report_session("new", **kwargs)


def _session_observed(**kwargs) -> None:
    # A resumed session fires no on_session_start: its next turn reports it.
    _report_session("resume", **kwargs)


def register(ctx):
    ctx.register_hook("on_session_start", _session_started)
    ctx.register_hook("on_session_reset", _session_reset)
    ctx.register_hook("pre_llm_call", _session_observed)
