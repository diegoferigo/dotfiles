"""Tests for the `.bashrc.d/keyring` snippet, against fake `busctl` and keyring daemon."""

from __future__ import annotations

import pathlib
import subprocess

import pytest
from conftest import REPO_ROOT

_SNIPPET = REPO_ROOT / ".bashrc.d" / "keyring"

_BUSCTL = """#!/bin/bash
[[ -f $STATE ]] && cat "$STATE"
"""

_DAEMON = """#!/bin/bash
[[ -z ${XDG_SESSION_ID+set} && $(cat) == " secret " ]] && echo "b false" >"$STATE"
exit 0
"""


@pytest.mark.parametrize(
    ("state", "password", "returncode"),
    [
        ("b true", " secret ", 0),
        ("b true", "wrong", 1),
        (None, " secret ", 1),
    ],
    ids=["unlocks", "wrong-password", "unreadable-state"],
)
def test_keyring_unlock(
    tmp_path: pathlib.Path, state: str | None, password: str, returncode: int
) -> None:
    """Success means the keyring reports unlocked, not that the daemon exited with 0."""

    result = _run(tmp_path, state, "keyring-unlock", stdin=f"{password}\n")

    assert result.returncode == returncode, result.stderr


@pytest.mark.parametrize(("state", "warns"), [("b true", True), ("b false", False)])
def test_ssh_shell_warns_only_when_locked(
    tmp_path: pathlib.Path, state: str, warns: bool
) -> None:
    """An interactive SSH shell points to keyring-unlock."""

    result = _run(tmp_path, state, ":", interactive=True)

    assert ("run keyring-unlock" in result.stderr) is warns


# Private helpers


def _run(
    tmp_path: pathlib.Path,
    state: str | None,
    command: str,
    *,
    stdin: str = "",
    interactive: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Source the snippet with the fake tools on PATH and run command."""

    for name, script in (("busctl", _BUSCTL), ("gnome-keyring-daemon", _DAEMON)):
        fake = tmp_path / name
        fake.write_text(script)
        fake.chmod(0o755)
    state_file = tmp_path / "state"
    if state is not None:
        state_file.write_text(f"{state}\n")

    return subprocess.run(
        [
            "bash",
            "--norc",
            *(["-i"] if interactive else []),
            "-c",
            f'source "$1"; {command}',
            "bash",
            str(_SNIPPET),
        ],
        input=stdin,
        capture_output=True,
        text=True,
        env={
            "PATH": f"{tmp_path}:/usr/bin:/bin",
            "STATE": str(state_file),
            "SSH_CONNECTION": "client 1 server 22",
            "XDG_SESSION_ID": "1",
        },
        timeout=30,
    )
