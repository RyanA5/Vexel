import hashlib, os, sys, urllib.request
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
TRUSTED_PUBKEY = "cc5043746546c9b0c5627916ccd7f4e861b8e4f6bd6b2ddbdddd7c0e288b771c"
SIG_URL = "https://github.com/RyanA5/Vexel/releases/download/v1.0.0/VexelVXL.exe.sig"
def enforce_binary_signature(allow_dev=True):
    if not getattr(sys, "frozen", False):
        if allow_dev: return
        sys.exit("[SECURITY HALT] Uncompiled execution disabled.")
    exe = os.path.abspath(sys.executable)
    sig = exe + ".sig"
    if not os.path.exists(sig):
        try:
            req = urllib.request.Request(SIG_URL, headers={"User-Agent": "VexelVerifier/1.0"})
            open(sig, "w").write(urllib.request.urlopen(req, timeout=10).read().decode().strip() + "\n")
        except Exception as e:
            input(f"[SECURITY HALT] Missing .sig: {e}\nPress Enter..."); sys.exit(1)
    try:
        h = hashlib.sha256()
        with open(exe, "rb") as f:
            while c := f.read(65536): h.update(c)
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(TRUSTED_PUBKEY)).verify(bytes.fromhex(open(sig).read().strip()), h.digest())
        print("[VERIFIED] Authentic Vexel binary.")
    except Exception as e:
        input(f"[SECURITY HALT] Verification failed: {e}\nPress Enter..."); sys.exit(1)
