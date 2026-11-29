"""mech_launcher.py behavior checks (no docker required — argv/lock only)."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parents[1] / "plugins" / "mech"
LAUNCHER = PLUGIN_ROOT / "scripts" / "mech_launcher.py"


def _load_launcher() -> ModuleType:
    spec = importlib.util.spec_from_file_location("mech_launcher_test", LAUNCHER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_plugin_image_pin_ships_with_plugin() -> None:
    pin = PLUGIN_ROOT / "skills" / "mech-workflow" / "tools-image.json"
    assert pin.is_file()
    data = json.loads(pin.read_text(encoding="utf-8"))
    assert data["image"].endswith("/mech-tools")
    assert data["digest"].startswith("sha256:")
    assert data["tag"]
    assert data["published_at"]
    assert data["tools"]["python"]


def test_plugin_image_pin_matches_docker_lock() -> None:
    pin = PLUGIN_ROOT / "skills" / "mech-workflow" / "tools-image.json"
    lock = Path(__file__).resolve().parents[1] / "docker" / "image-digests.json"
    if not lock.is_file():
        pytest.skip("docker/image-digests.json not in checkout")
    pinned = json.loads(pin.read_text(encoding="utf-8"))
    locked = json.loads(lock.read_text(encoding="utf-8"))["mech_tools"]
    assert pinned["image"] == locked["image"]
    assert pinned["digest"] == locked["digest"]


def test_docker_argv_transient_state_env() -> None:
    """HOME/XDG point at /tmp inside the container (host HOME is unwritable)."""
    module = _load_launcher()
    argv = module._docker_argv(image="img", source=None, inner_argv=["doctor"])
    env = {
        argv[i + 1].split("=", 1)[0]: argv[i + 1].split("=", 1)[1]
        for i, arg in enumerate(argv)
        if arg == "-e"
    }
    assert env["HOME"] == "/tmp"
    assert env["XDG_CACHE_HOME"].startswith("/tmp/")
    assert env["XDG_CONFIG_HOME"].startswith("/tmp/")
    assert env["XDG_DATA_HOME"].startswith("/tmp/")


def test_docker_argv_passes_project_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(tmp_path))
    module = _load_launcher()
    argv = module._docker_argv(image="img", source=None, inner_argv=["doctor"])
    env_pairs = [argv[i + 1] for i, arg in enumerate(argv) if arg == "-e"]
    assert env_pairs.count(f"OPENHANDS_PROJECT_DIR={tmp_path}") == 1


def test_docker_argv_does_not_forward_host_home(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOME", "/home/somebody")
    module = _load_launcher()
    argv = module._docker_argv(image="img", source=None, inner_argv=["doctor"])
    env_pairs = [argv[i + 1] for i, arg in enumerate(argv) if arg == "-e"]
    assert not any(pair == "HOME=/home/somebody" for pair in env_pairs)


def test_image_from_lock_reads_skill_pin(tmp_path: Path) -> None:
    module = _load_launcher()
    skill_dir = tmp_path / "skills" / "mech-workflow"
    skill_dir.mkdir(parents=True)
    entry = {
        "image": "ghcr.io/x/mech-tools",
        "digest": "sha256:abc",
        "tag": "t1",
        "attestation": "https://github.com/example/attestations/1",
    }
    (skill_dir / "tools-image.json").write_text(json.dumps(entry), encoding="utf-8")
    assert module._image_from_lock(tmp_path) == {
        "ref": "ghcr.io/x/mech-tools@sha256:abc",
        "image": "ghcr.io/x/mech-tools",
        "digest": "sha256:abc",
        "attestation": "https://github.com/example/attestations/1",
    }


def test_ensure_image_warn_mode_never_pulls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """pull=False must report failure without running docker pull."""
    monkeypatch.delenv("MECH_TOOLS_IMAGE", raising=False)
    module = _load_launcher()
    # Point resolution at a pin whose image cannot exist locally.
    skill_dir = tmp_path / "skills" / "mech-workflow"
    skill_dir.mkdir(parents=True)
    (skill_dir / "tools-image.json").write_text(
        json.dumps({"image": "ghcr.io/x/definitely-not-pulled", "digest": "sha256:abc"}),
        encoding="utf-8",
    )
    if module._docker() is None:
        pytest.skip("docker not on PATH")
    with pytest.raises(RuntimeError, match="not pulled locally"):
        module._ensure_image(tmp_path, pull=False)


def test_inspect_timeout_fails_without_pulling(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MECH_TOOLS_IMAGE", "ghcr.io/x/mech-tools@sha256:abc")
    module = _load_launcher()
    monkeypatch.setattr(module, "_docker", lambda: "docker")
    calls: list[tuple[list[str], int]] = []

    def timed_out(argv: list[str], *, timeout: int, **_kwargs: object) -> SimpleNamespace:
        calls.append((argv, timeout))
        raise subprocess.TimeoutExpired(argv, timeout)

    monkeypatch.setattr(module.subprocess, "run", timed_out)
    with pytest.raises(RuntimeError, match="docker image inspect timed out after 30 seconds"):
        module._ensure_image(Path("."))
    assert len(calls) == 1
    assert calls[0][0][1:3] == ["image", "inspect"]
    assert calls[0][1] == 30


def test_pull_timeout_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MECH_TOOLS_IMAGE", "ghcr.io/x/mech-tools@sha256:abc")
    module = _load_launcher()
    monkeypatch.setattr(module, "_docker", lambda: "docker")
    calls: list[tuple[list[str], int]] = []

    def fake_run(argv: list[str], *, timeout: int, **_kwargs: object) -> SimpleNamespace:
        calls.append((argv, timeout))
        if argv[1:3] == ["image", "inspect"]:
            return SimpleNamespace(returncode=1)
        raise subprocess.TimeoutExpired(argv, timeout)

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="docker pull timed out after 900 seconds"):
        module._ensure_image(Path("."))
    assert [call[1] for call in calls] == [30, 900]
    assert calls[1][0][1] == "pull"


def test_homes_includes_real_pw_dir() -> None:
    module = _load_launcher()
    import pwd as _pwd

    homes = module._homes()
    assert Path.home() in homes
    assert Path(_pwd.getpwuid(os.getuid()).pw_dir) in homes


@pytest.mark.parametrize("release_verified", [False, True])
def test_main_mcp_server_argv_is_module_string(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, release_verified: bool
) -> None:
    """`mcp_server` must exec `python -m mech.mcp_server`; every argv entry is a str."""
    module = _load_launcher()
    captured: list[list[str]] = []

    def fake_execvp(file: str, args: list[str]) -> None:
        captured.append([file, *args])

    def fake_ensure_image(_root: Path, *, pull: bool = True) -> dict[str, str | bool | None]:
        return {
            "ref": "img@sha256:abc",
            "image": "img",
            "digest": "sha256:abc",
            "attestation": None,
            "release_verified": release_verified,
        }

    def fake_resolve_source(_root: Path) -> Path:
        assert not release_verified
        return tmp_path

    monkeypatch.setattr(module, "_ensure_image", fake_ensure_image)
    monkeypatch.setattr(module, "resolve_source", fake_resolve_source)
    monkeypatch.setattr(os, "execvp", fake_execvp)
    monkeypatch.setattr(sys, "argv", ["mech_launcher.py", "mcp_server", "--extra"])
    assert module.main() == 0
    assert len(captured) == 1
    argv = captured[0]
    assert argv[0] == "docker"
    assert all(isinstance(arg, str) for arg in argv)
    assert (f"{tmp_path}:/plugin-src:ro" in argv) is not release_verified
    assert argv[-4:] == ["python", "-m", "mech.mcp_server", "--extra"]


def test_warn_fallback_json_matches_doctor_key(capsys: pytest.CaptureFixture[str]) -> None:
    """The --warn fallback payload uses the same top-level key as mech.doctor."""
    module = _load_launcher()
    assert module._warn_or_die("boom", ["doctor", "--warn"]) == 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload == {"verdict": "fail", "detail": "boom"}


def test_container_user_rootless(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rootless daemons get 0:0 — the host uid maps to an unusable subuid."""
    module = _load_launcher()
    monkeypatch.setattr(
        module,
        "_docker_info_security_options",
        lambda: '["name=seccomp,profile=builtin","name=rootless","name=cgroupns"]',
    )
    assert module._container_user() == "0:0"
    argv = module._docker_argv(image="img", source=None, inner_argv=["doctor"])
    assert argv[argv.index("--user") + 1] == "0:0"
    monkeypatch.setattr(module, "_docker_info_security_options", lambda: None)
    assert module._container_user() == f"{os.getuid()}:{os.getgid()}"
