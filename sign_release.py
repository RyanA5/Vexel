import hashlib, os, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

exe = sys.argv[1] if len(sys.argv) > 1 else os.path.join("dist", "VexelVXL.exe")
priv_hex = open("release_private.key").read().strip()
h = hashlib.sha256()
with open(exe, "rb") as f:
    while chunk := f.read(65536): h.update(chunk)
sig = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(priv_hex)).sign(h.digest()).hex()
open(exe + ".sig", "w").write(sig + "\n")
print("Signed:", exe + ".sig")
