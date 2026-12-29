import os, pathlib, re, subprocess, sys
for l in (open(".env",encoding="utf-8").read().splitlines() if os.path.exists(".env") else []):
    if "=" in l and not l.strip().startswith("#"): k,v=l.strip().split("=",1); os.environ.setdefault(k.strip(),v.strip())
def sync(u):
    q = chr(34)
    c = pathlib.Path("1_config.py")
    c.write_text(re.sub(r"SEED_NODES\s*=\s*"+q+r".*?"+q, f"SEED_NODES = {q}{u}{q}", c.read_text(encoding="utf-8")), encoding="utf-8")
    e = pathlib.Path(".env")
    txt = e.read_text(encoding="utf-8") if e.exists() else ""
    txt = re.sub(r"VXL_PUBLIC_URL=.*$", f"VXL_PUBLIC_URL={u}", txt, flags=re.M) if "VXL_PUBLIC_URL=" in txt else txt + f"\nVXL_PUBLIC_URL={u}\n"
    e.write_text(txt, encoding="utf-8")
    v = pathlib.Path("vexel.py")
    if v.exists():
        vs = v.read_text(encoding="utf-8")
        vs = re.sub(r"SEED_NODES\s*=\s*\[.*?\]", f"SEED_NODES = [{q}{u}{q}]", vs, flags=re.S)
        vs = re.sub(r"SEED_NODES\s*=\s*"+q+r".*?"+q, f"SEED_NODES = {q}{u}{q}", vs)
        v.write_text(vs, encoding="utf-8")
    print("\n=== LIVE VEXEL WEBSITE READY:", u, "===\n", flush=True)
tok = os.environ.get("CF_TUNNEL_TOKEN", "").strip()
perm = os.environ.get("VXL_PERMANENT_URL", "").strip().rstrip("/")
if tok:
    if perm: sync(perm)
    cmd = ["cloudflared", "tunnel", "--protocol", "http2", "run", "--token", tok]
else:
    cmd = ["cloudflared", "tunnel", "--protocol", "http2", "--url", "http://127.0.0.1:54850"]
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
for line in p.stdout:
    sys.stdout.write(line); sys.stdout.flush()
    m = re.search(r"https://[a-z0-9.-]+\.trycloudflare\.com", line)
    if m and not tok: sync(m.group(0))
