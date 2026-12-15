#!/usr/bin/env python3
"""Non-destructive preflight check for local tools and documented provider env vars (stdlib only)."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MIN_PYTHON = (3, 9)
BINARIES = ("ffmpeg", "ffprobe")
PROVIDER_GROUPS = {
    "Image": [("OPENAI_API_KEY", "OpenAI DALL-E")],
    "Video": [("RUNWAY_API_TOKEN", "Runway")],
    "TTS": [],
    "Music/SFX": [],
}
KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load_env_file(path: Path, environ: dict[str, str]) -> dict:
    """Load simple KEY=VALUE lines without executing code or overwriting existing env vars."""
    info = {"path": str(path), "exists": path.is_file(), "loaded_count": 0}
    if not info["exists"]:
        return info
    applied = 0
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except Exception:
        info["error"] = "unreadable"
        return info
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not KEY_RE.match(key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key not in environ:
            environ[key] = value
            applied += 1
    info["loaded_count"] = applied
    return info


def binary_info(name: str) -> dict:
    path = shutil.which(name)
    info = {"available": bool(path), "path": path, "version": None}
    if not path:
        return info
    try:
        result = subprocess.run(
            [path, "-version"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=10,
        )
        output = (result.stdout or result.stderr or "").strip()
        if output:
            info["version"] = output.splitlines()[0].strip()
    except Exception:
        pass
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description="Check local documentary production environment.")
    parser.add_argument("--env-file", default=".env", help="Path to .env file (default: .env)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args()

    env_file = Path(args.env_file).expanduser()
    env_info = load_env_file(env_file, os.environ)

    py_version = ".".join(str(x) for x in sys.version_info[:3])
    py_ok = sys.version_info[:2] >= MIN_PYTHON

    binaries = {name: binary_info(name) for name in BINARIES}
    errors: list[str] = []
    warnings: list[str] = []

    if not py_ok:
        errors.append(f"Python >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]} required; found {py_version}")
    for name in BINARIES:
        if not binaries[name]["available"]:
            errors.append(f"Required binary not found on PATH: {name}")

    providers: dict[str, list[dict]] = {}
    for group, entries in PROVIDER_GROUPS.items():
        rows = []
        for var, provider in entries:
            configured = bool(os.environ.get(var, "").strip())
            rows.append({"variable": var, "provider": provider, "configured": configured})
            if not configured:
                warnings.append(f"Missing {group} provider env var: {var} ({provider})")
        providers[group] = rows

    ok = not errors
    report = {
        "ok": ok,
        "python": {
            "version": py_version,
            "supported": py_ok,
            "minimum": f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]}",
        },
        "binaries": binaries,
        "env_file": env_info,
        "providers": providers,
        "warnings": warnings,
        "errors": errors,
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("AI Documentary Studio environment preflight")
        print(f"Python: {py_version} ({'OK' if py_ok else 'FAIL'}: requires >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]})")
        for name in BINARIES:
            b = binaries[name]
            if b["available"]:
                detail = b["version"] or "version unavailable"
                print(f"{name}: OK ({b['path']}) - {detail}")
            else:
                print(f"{name}: FAIL (not found on PATH)")
        if env_info["exists"]:
            print(f".env file: loaded {env_info['loaded_count']} new variable(s) from {env_info['path']}")
        else:
            print(f".env file: not found ({env_info['path']}); using OS environment only")
        print("Provider API keys (status only; values never printed):")
        for group, rows in providers.items():
            print(f"  {group}:")
            if not rows:
                print("    (no documented provider env vars)")
            for row in rows:
                state = "SET" if row["configured"] else "MISSING"
                print(f"    [{state}] {row['variable']} ({row['provider']})")
        if warnings:
            print("Warnings:")
            for item in warnings:
                print(f"  WARN: {item}")
        if errors:
            print("Errors:")
            for item in errors:
                print(f"  ERROR: {item}")
        print(f"Result: {'PASS' if ok else 'FAIL'} (warnings: {len(warnings)}, errors: {len(errors)})")

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
