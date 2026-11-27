"""Merge shared Claude Code settings with private overrides, keeping backups."""
import json
import os
from pathlib import Path
import shutil
import sys


def read_json(path):
    return json.loads(path.read_text()) if path.exists() else {}


def merge(*layers):
    # Later layers win. Object values merge one level deep, so plugins and
    # per-model settings that Claude Code adds later survive a reinstall.
    merged = {}
    for layer in layers:
        for key, value in layer.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = merged[key] | value
            else:
                merged[key] = value
    return merged


def prune(current, old_base, new_base):
    # Drop what the repo used to set but no longer does, at the same depth
    # merge() works at. Keys Claude Code added itself are never in old_base.
    result = dict(current)
    for key, old in old_base.items():
        if key not in new_base:
            result.pop(key, None)
        elif all(isinstance(v, dict) for v in (old, new_base[key], result.get(key))):
            result[key] = {k: v for k, v in result[key].items()
                           if k in new_base[key] or k not in old}
    return result


def main():
    home = Path.home()
    root = Path(__file__).resolve().parents[1]
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude"))
    config.mkdir(parents=True, exist_ok=True)
    target = config / "settings.json"
    private = home / ".config/flint/local/claude.json"
    # The shared settings applied last time, so removed keys can be removed.
    state = Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")) / "flint"
    applied = state / "claude-base.json"
    base = read_json(root / "config/claude/settings.json")
    current = read_json(target)
    # Seed private overrides with account-specific keys on first install.
    if not private.exists():
        local = {key: value for key, value in current.items() if key not in base}
        private.write_text(json.dumps(local, indent=4) + "\n")
        private.chmod(0o600)
    local = read_json(private)
    # Keep keys Claude Code wrote itself; shared keys follow the repo.
    merged = merge(prune(current, read_json(applied), base), base, local)
    if current != merged:
        if target.exists():
            backup = Path(sys.argv[1]) / target.relative_to(home)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        temp = target.with_suffix(".flint-tmp")
        temp.write_text(json.dumps(merged, indent=2) + "\n")
        temp.chmod(0o600)
        os.replace(temp, target)
    state.mkdir(parents=True, exist_ok=True)
    applied.write_text(json.dumps(base, indent=4) + "\n")


if __name__ == "__main__":
    main()
