import hashlib, os, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

TRUSTED_PUBKEY = "cc5043746546c9b0c5627916ccd7f4e861b8e4f6bd6b2ddbdddd7c0e288b771c"

def enforce_binary_signature(allow_dev=True):
    if not getattr(sys, "frozen", False):
        if allow_dev: return
        sys.exit("[SECURITY HALT] Uncompiled execution disabled.")
    exe = os.path.abspath(sys.executable)
    sig = exe + ".sig"
    if not os.path.exists(sig): sys.exit("[SECURITY HALT] Missing .sig file.")
    try:
        h = hashlib.sha256()
        with open(exe, "rb") as f:
            while chunk := f.read(65536): h.update(chunk)
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(TRUSTED_PUBKEY)).verify(bytes.fromhex(open(sig).read().strip()), h.digest())
        print("[VERIFIED] Authentic Vexel binary.")
    except Exception as e:
        sys.exit(f"[SECURITY HALT] Verification failed: {e}")
