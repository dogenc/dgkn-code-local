"""One explicit destination, with separate interactive and agent transports."""
from __future__ import annotations

import ipaddress
import os
import re
import subprocess
import tempfile

from . import connectors


def endpoint(target):
    match = re.fullmatch(
        r"(?:(?P<user>[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63})@)?"
        r"(?P<host>[a-zA-Z0-9][a-zA-Z0-9_.-]{0,252}|\[[0-9a-fA-F:.]+\])"
        r"(?::(?P<port>[0-9]{1,5}))?", target)
    if not match:
        raise ValueError("SSH-Ziel als Alias oder benutzer@host:port eingeben. Kein Passwort.")
    user, host, port = match.groups()
    if port and not 1 <= int(port) <= 65535:
        raise ValueError("SSH-Port muss zwischen 1 und 65535 liegen.")
    if host.startswith("["):
        host = str(ipaddress.IPv6Address(host[1:-1]))
    elif re.fullmatch(r"[0-9.]+", host):
        host = str(ipaddress.IPv4Address(host))
    elif any(not label or len(label) > 63 or label.endswith("-") for label in host.split(".")):
        raise ValueError("Ungültiger SSH-Hostname.")
    return user, host, port


def direct(target):
    user, host, port = endpoint(target)
    return bool(user or port or ":" in host or re.fullmatch(r"[0-9.]+", host))


def arguments(target, *, interactive=False, check=False):
    user, host, port = endpoint(target)
    args = ["-x", "-a", "-oClearAllForwardings=yes", "-oControlPath=none",
            "-oPermitLocalCommand=no", "-oConnectTimeout=8", "-oUpdateHostKeys=no",
            "-oStrictHostKeyChecking=" + ("ask" if interactive or check else "yes")]
    if direct(target):
        # Direct addresses must not be rewritten by local Host/ProxyCommand rules.
        args.extend(["-F", "none", "-p", str(int(port or "22"))])
    if user:
        args.extend(["-l", user])
    if not interactive:
        args.extend(["-T", "-oPreferredAuthentications=publickey"])
        if not check:
            args.append("-oBatchMode=yes")
    else:
        args.extend(["-t", "-oEscapeChar=none", "-oPreferredAuthentications=publickey,keyboard-interactive,password"])
    args.append(host)
    if check:
        args.append("true")
    return args


def foreground(root, target, *, check=False):
    """Use the real terminal. No captured prompt, output, password or key material."""
    exe = connectors.executable("ssh", root)
    if not exe:
        raise ValueError("OpenSSH-Client fehlt im PATH.")
    args = arguments(target, interactive=not check, check=check)
    env = {k: v for k, v in os.environ.items() if not k.startswith("DGKN_")}
    env["SSH_ASKPASS_REQUIRE"] = "never"
    with tempfile.TemporaryDirectory(prefix="dgkn-ssh-") as cwd:
        result = subprocess.run([exe, *args], cwd=cwd, env=env)
    if result.returncode:
        if check:
            raise ValueError("SSH-Schlüsseltest fehlgeschlagen. Hostschlüssel, Port und ssh-agent prüfen. "
                             "Für Passwortanmeldung /ssh BENUTZER@HOST:PORT verwenden.")
        raise ValueError(f"OpenSSH beendet mit Status {result.returncode}.")
