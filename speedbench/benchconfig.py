"""Shared benchmark request defaults for SpeedBench (stdlib-only).

SpeedBench reads its default sampling/effort parameters from the single standard
config ``~/benchmark/config.json`` (override with ``BENCH_CONFIG_PATH``) so that
SpeedBench and the Promptfoo/law-exam harnesses send the same payload fields:
``reasoning_effort="medium"``, ``temperature=0.0``, ``seed=42`` and the standard
``max_tokens``/``ctx`` (SpeedBench keeps its own output caps, see below).

If the file is missing or malformed a stderr warning is printed and the built-in
fallback (identical to the standard values) is used.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

CONFIG_ENV = "BENCH_CONFIG_PATH"
DEFAULT_CONFIG_PATH = Path.home() / "benchmark" / "config.json"
SCHEMA_VERSION = 1

FALLBACK: dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "reasoning_effort": "medium",
    "max_tokens": 8192,
    "ctx": 131072,
    "temperature": 0.0,
    "seed": 42,
}


class StandardConfigError(RuntimeError):
    """Raised when the standard config is required but missing or malformed."""


def config_path() -> Path:
    override = os.environ.get(CONFIG_ENV, "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_CONFIG_PATH


def _validate(raw: Any, source: Path) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise StandardConfigError(f"{source}: top level must be a JSON object")
    merged = dict(FALLBACK)
    merged.update({k: v for k, v in raw.items() if v is not None})
    if merged.get("schema_version") != SCHEMA_VERSION:
        raise StandardConfigError(
            f"{source}: unsupported schema_version {merged.get('schema_version')!r} (expected {SCHEMA_VERSION})"
        )
    out: dict[str, Any] = {"schema_version": SCHEMA_VERSION}
    effort = merged.get("reasoning_effort")
    if not isinstance(effort, str) or not effort.strip():
        raise StandardConfigError(f"{source}: reasoning_effort must be a non-empty string")
    out["reasoning_effort"] = effort.strip()
    for key in ("max_tokens", "ctx", "seed"):
        value = merged.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise StandardConfigError(f"{source}: {key} must be a positive integer")
        out[key] = value
    temperature = merged.get("temperature")
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
        raise StandardConfigError(f"{source}: temperature must be a number")
    out["temperature"] = float(temperature)
    return out


def load_standard(path: Path | str | None = None, *, required: bool = False, warn: bool = True) -> dict[str, Any]:
    """Return the standard request defaults (see module docstring)."""
    target = Path(path).expanduser() if path is not None else config_path()
    try:
        return _validate(json.loads(target.read_text(encoding="utf-8")), target)
    except StandardConfigError as exc:
        if required:
            raise
        if warn:
            print(f"WARNING: {exc}; using built-in standard fallback", file=sys.stderr)
        return dict(FALLBACK)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        message = f"cannot read standard config {target}: {type(exc).__name__}: {exc}"
        if required:
            raise StandardConfigError(message) from exc
        if warn:
            print(f"WARNING: {message}; using built-in standard fallback", file=sys.stderr)
        return dict(FALLBACK)
