"""Install only publisher-signed wheels into an existing dedicated venv."""

from __future__ import annotations
import base64
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from . import config, control, workbench, connectors

BASE = "https://github.com/dogenc/dgkn-code-local/releases"
PATTERN = r"dgkn_code-([0-9]+\.[0-9]+\.[0-9]+)-py3-none-any\.whl"


def verify(name, data, signature, key):
    match = re.fullmatch(PATTERN, name)
    if not match or len(data) > 32 * 1024 * 1024:
        raise ValueError("Invalid wheel")
    Ed25519PublicKey.from_public_bytes(key).verify(
        signature, name.encode() + b"\n" + hashlib.sha256(data).digest()
    )
    return match[1]


def download(url, limit):
    with httpx.stream(
        "GET", url, follow_redirects=True, timeout=60, trust_env=False
    ) as response:
        response.raise_for_status()
        data = bytearray()
        for block in response.iter_bytes():
            data.extend(block)
            if len(data) > limit:
                raise ValueError("Download too large")
        return bytes(data)


def install(rollback, confirm, local=None):
    control.authorize("rollback" if rollback else "update")
    key = base64.b64decode(os.environ.get("DGKN_RELEASE_PUBLIC_KEY", ""), validate=True)
    if len(key) not in (0, 32) or sys.prefix == sys.base_prefix:
        raise ValueError(
            "Dedicated venv and valid release verification settings required"
        )
    lock = Path(sys.prefix) / ".dgkn-update.lock"
    lock.touch(exist_ok=False)
    try:
        return _install(rollback, confirm, local, key)
    finally:
        lock.unlink(missing_ok=True)


def github_verify(name, data):
    match = re.fullmatch(PATTERN, name)
    if not match or len(data) > 32 * 1024 * 1024:
        raise ValueError("Invalid wheel")
    gh = connectors.executable("gh", Path.cwd())
    if not gh:
        raise ValueError("Install GitHub CLI with attestation verification support")
    version = match[1]
    repo = "dogenc/dgkn-code-local"
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp) / name
        dest.write_bytes(data)
        subprocess.run(
            [
                gh,
                "attestation",
                "verify",
                str(dest),
                "--repo",
                repo,
                "--signer-workflow",
                repo + "/.github/workflows/release.yml",
                "--source-ref",
                "refs/tags/v" + version,
                "--deny-self-hosted-runners",
            ],
            cwd=temp,
            check=True,
            timeout=90,
            stdout=subprocess.PIPE,
            env={
                k: v
                for k, v in os.environ.items()
                if not k.startswith(("DGKN_", "GH_HOST", "GH_REPO"))
            },
        )
    return version


def _install(rollback, confirm, local, key):
    cache = control.directory() / "releases"
    cache.mkdir(exist_ok=True, mode=0o700)
    if cache.is_symlink():
        raise ValueError("Invalid cache")
    if rollback:
        name = (cache / "previous").read_text().strip()
    elif local:
        name = Path(local).name
    else:
        name = (
            download(BASE + "/latest/download/wheel.txt", 180).decode("ascii").strip()
        )
    if not re.fullmatch(PATTERN, name):
        raise ValueError("Invalid wheel name")
    if rollback or local:
        path = cache / name if rollback else Path(local)
        data = path.read_bytes()
        signature = path.with_suffix(".whl.sig").read_bytes() if key else None
    else:
        url = BASE + "/latest/download/" + name
        signature = download(url + ".sig", 64) if key else None
        data = download(url, 32 * 1024 * 1024)
    version = verify(name, data, signature, key) if key else github_verify(name, data)
    current = config.VERSION
    if not rollback and tuple(map(int, version.split("."))) <= tuple(
        map(int, current.split("."))
    ):
        return {"current": current}
    if not confirm(f"{current} → {version} · {sys.prefix}"):
        raise ValueError("Cancelled")
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp) / name
        dest.write_bytes(data)
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "pip",
                "--isolated",
                "install",
                "--no-index",
                "--no-deps",
                "--force-reinstall",
                str(dest),
            ],
            cwd=temp,
            env={
                k: v
                for k, v in os.environ.items()
                if not k.startswith(("DGKN_", "PIP_"))
            },
            stdout=subprocess.PIPE,
            check=True,
        )
    workbench.save(cache / name, data)
    if signature:
        workbench.save(cache / (name + ".sig"), signature)
    old = f"dgkn_code-{current}-py3-none-any.whl"
    if (cache / old).exists():
        workbench.save(cache / "previous", old.encode())
    else:
        (cache / "previous").unlink(missing_ok=True)
    return {"installed": version, "rollback_available": (cache / old).exists()}
