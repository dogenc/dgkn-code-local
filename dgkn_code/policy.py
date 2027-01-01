"""Optional machine policy. Bind identities to OS credentials, never to login environment strings."""

import json
import os
from pathlib import Path
import stat

POLICY = Path("/etc/dgkn-code/policy.json")


def machine():
    if os.name == "nt":
        import ctypes
        import winreg

        try:
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\DGKN\Code",
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            )
        except FileNotFoundError:
            return None
        with key:
            raw, kind = winreg.QueryValueEx(key, "Policy")
            if kind != winreg.REG_SZ:
                raise ValueError("Invalid policy type")
        user = ctypes.create_unicode_buffer(512)
        length = ctypes.c_ulong(len(user))
        if not ctypes.windll.secur32.GetUserNameExW(2, user, ctypes.byref(length)):
            raise PermissionError("Unknown Windows principal")
        principal = user.value.casefold()
    else:
        try:
            parent = POLICY.parent.lstat()
        except FileNotFoundError:
            return None
        if not stat.S_ISDIR(parent.st_mode) or parent.st_uid or parent.st_mode & 0o022:
            raise PermissionError("Unsafe system policy directory")
        try:
            info = POLICY.lstat()
        except FileNotFoundError:
            return None
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid
            or info.st_mode & 0o022
            or info.st_size > 65536
        ):
            raise PermissionError("Unsafe system policy file")
        raw = POLICY.read_text(encoding="utf-8")
        principal = str(os.geteuid())
    return resolve(json.loads(raw), principal)


def resolve(data, principal):
    if not isinstance(data, dict) or set(data) != {"roles", "image", "host"}:
        raise ValueError("Invalid machine policy")
    roles = data["roles"]
    if not isinstance(roles, dict) or not all(
        isinstance(k, str) and v in ("viewer", "developer", "admin")
        for k, v in roles.items()
    ):
        raise ValueError("Invalid roles")
    if principal not in roles:
        raise PermissionError("Account not authorized by system policy")
    from .fleet import local

    if (
        not local(data["host"])
        or not isinstance(data["image"], str)
        or not data["image"]
    ):
        raise ValueError("Invalid host or image")
    return dict(role=roles[principal], host=data["host"], image=data["image"])


def activate():
    policy = machine()
    if policy is not None:
        for name in ("DGKN_REPLICAS", "DGKN_MODEL_PINS", "DGKN_RELEASE_PUBLIC_KEY"):
            os.environ.pop(name, None)
        os.environ["DGKN_ROLE"] = policy["role"]
        os.environ["DGKN_SANDBOX_IMAGE"] = policy["image"]
        from . import config

        if os.name != "nt":
            import pwd

            home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
        else:
            import ctypes

            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 40, None, 0, buf) != 0:
                raise PermissionError("Missing Windows user profile")
            home = Path(buf.value)
        config.CONFIG_DIR = home / ".dgkn"
        config.CONFIG_FILE = config.CONFIG_DIR / "config.json"
    return policy
