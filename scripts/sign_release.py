"""Run offline with DGKN_RELEASE_PRIVATE_KEY set by the publisher."""

import base64
import hashlib
import os
from pathlib import Path
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

wheel = Path(sys.argv[1])
key = Ed25519PrivateKey.from_private_bytes(
    base64.b64decode(os.environ["DGKN_RELEASE_PRIVATE_KEY"], validate=True)
)
sig = key.sign(
    wheel.name.encode() + b"\n" + hashlib.sha256(wheel.read_bytes()).digest()
)
wheel.with_suffix(".whl.sig").write_bytes(sig)
wheel.with_name("wheel.txt").write_bytes(wheel.name.encode())
print(base64.b64encode(key.public_key().public_bytes_raw()).decode())
