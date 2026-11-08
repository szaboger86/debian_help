"""Build-információ: git ág/commit/dátum és a kiadási csatorna (GUI-független).

A verziószám forrása a gyökérbeli version_info.py. A git adatok futáskor, a helyi repóból
olvasódnak. Telepített (.deb) példányban nincs git: ilyenkor a csomagoló szkript által írt
`sugo/_build_stamp.py` (BRANCH, COMMIT, DATE, CHANNEL) adja az adatokat; ennek hiányában a
mezők üresek maradnak, a csatorna pedig stable.
"""
from __future__ import annotations

import functools
import subprocess
from pathlib import Path

from .config import ROOT_DIR

CHANNELS = ("dev", "preview", "stable")
_BRANCH_CHANNEL = {"main": "stable", "master": "stable", "preview": "preview", "dev": "dev"}


def _git(args: list[str], cwd: Path) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                                timeout=2, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    out = result.stdout.strip()
    return out if result.returncode == 0 and out else None


def git_info(repo_dir: Path | str | None = None) -> dict:
    """{'branch', 'commit', 'date'}: a git adatok, vagy None-ok, ha nem érhetők el."""
    cwd = Path(repo_dir) if repo_dir is not None else ROOT_DIR
    branch = _git(["rev-parse", "--abbrev-ref", "HEAD"], cwd)
    if branch == "HEAD":                      # leválasztott HEAD: nincs ág
        branch = None
    return {
        "branch": branch,
        "commit": _git(["rev-parse", "--short", "HEAD"], cwd),
        "date": _git(["log", "-1", "--format=%cs"], cwd),
    }


def resolve_channel(configured: str, branch: str | None) -> str:
    """A kiadási csatorna. Rögzített érték esetén az; "auto" esetén az ágból (main -> stable, preview,
    dev és minden más ág -> dev); git nélkül stable."""
    if configured in CHANNELS:
        return configured
    if not branch:
        return "stable"
    return _BRANCH_CHANNEL.get(branch, "dev")


def baked_stamp() -> dict | None:
    """A csomagoláskor beégetett build-bélyeg (sugo/_build_stamp.py), ha van."""
    try:
        from . import _build_stamp as stamp          # type: ignore[attr-defined]
    except ImportError:
        return None
    return {
        "branch": getattr(stamp, "BRANCH", None) or None,
        "commit": getattr(stamp, "COMMIT", None) or None,
        "date": getattr(stamp, "DATE", None) or None,
        "channel": getattr(stamp, "CHANNEL", None) or None,
    }


@functools.lru_cache(maxsize=1)
def build_info() -> dict:
    """Verzió + csatorna + git adatok egyben. Sorrend: beégetett bélyeg, különben élő git."""
    from .config import APP_VERSION, BUILD_CHANNEL
    stamp = baked_stamp()
    git = stamp if stamp is not None else git_info()
    channel = (stamp or {}).get("channel") or resolve_channel(BUILD_CHANNEL, git["branch"])
    return {
        "version": APP_VERSION,
        "channel": channel,
        "branch": git["branch"],
        "commit": git["commit"],
        "date": git["date"],
    }
