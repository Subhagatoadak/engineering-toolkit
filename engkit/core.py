from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

DEFAULT_POLICY = {
    "version": 1,
    "max_cyclomatic": 10,
    "max_cognitive_estimate": 15,
    "max_nesting": 4,
    "require_plan": True,
    "checks": [],
    "architecture_rules": [],
    "timeout_seconds": 120,
    "hook_enabled": False,
    "hook_execute": False,
}
EXCLUDED = {".git", ".engkit", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".pytest_cache", ".mypy_cache"}


def root_for(path: str | Path = ".") -> Path:
    p = Path(path).resolve()
    try:
        out = subprocess.check_output(["git", "-C", str(p), "rev-parse", "--show-toplevel"], stderr=subprocess.DEVNULL, timeout=5)
        return Path(os.fsdecode(out).strip()).resolve()
    except (OSError, subprocess.SubprocessError):
        return p


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_path(root: Path, name: str) -> Path:
    p = root / name
    if Path(name).is_absolute() or not p.resolve().is_relative_to(root.resolve()) or p.is_symlink():
        raise ValueError("Path escapes repository or is symlink: " + name)
    return p


def files(root: Path):
    try:
        raw = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], stderr=subprocess.DEVNULL, timeout=15)
        names = sorted(set(os.fsdecode(raw).split("\0")) - {""})
    except (OSError, subprocess.SubprocessError):
        names = []
        for base, dirs, filenames in os.walk(root, followlinks=False):
            dirs[:] = [d for d in dirs if d not in EXCLUDED]
            names.extend(str((Path(base) / n).relative_to(root)) for n in filenames)
    for name in sorted(names):
        if EXCLUDED.intersection(Path(name).parts):
            continue
        p = root / name
        if not p.resolve().is_relative_to(root) or p.is_symlink() or not p.is_file():
            continue
        yield name, p


def snapshot(root: Path) -> str:
    h = hashlib.sha256()
    for name, path in files(root):
        h.update(os.fsencode(name) + b"\0")
        with path.open("rb") as f:
            item = hashlib.sha256()
            for chunk in iter(lambda: f.read(65536), b""):
                item.update(chunk)
        h.update(item.digest())
    return h.hexdigest()


def policy(root: Path) -> dict:
    p = root / ".engineering/policy.json"
    data = {**DEFAULT_POLICY, **(read_json(p) if p.exists() else {})}
    for k in ("max_cyclomatic", "max_cognitive_estimate", "max_nesting", "timeout_seconds"):
        if type(data[k]) is not int or data[k] < 1:
            raise ValueError("Invalid policy: " + k)
    if not isinstance(data["architecture_rules"], list):
        raise ValueError("architecture_rules must be a list")
    if not isinstance(data["checks"], list):
        raise ValueError("checks must be a list")
    return data


def run_check(root: Path, argv: list[str], timeout: int, execute: bool) -> dict:
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a for a in argv):
        raise ValueError("Check command must be a nonempty argv array")
    if not execute:
        return {"argv": argv, "status": "UNVERIFIED", "reason": "execution not authorized"}
    try:
        # No shell interpolation. Commands still execute project code: trusted repositories only.
        with tempfile.TemporaryFile() as out, tempfile.TemporaryDirectory(prefix="engkit-pycache-") as cache:
            # Prevent Python from reusing stale same-size, same-mtime bytecode.
            env = {**os.environ, "PYTHONPYCACHEPREFIX": cache, "PYTHONDONTWRITEBYTECODE": "1"}
            proc = subprocess.run(argv, cwd=root, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=timeout, check=False)
            out.seek(0, os.SEEK_END)
            size = out.tell()
            out.seek(max(0, size - 8000))
            tail = out.read().decode("utf-8", errors="replace")
        return {"argv": argv, "status": "PASS" if proc.returncode == 0 else "FAIL", "exit_code": proc.returncode, "output_tail": tail}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"argv": argv, "status": "UNVERIFIED", "reason": type(exc).__name__}
