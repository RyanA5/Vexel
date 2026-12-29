import os, pathlib, re, subprocess
env_path = pathlib.Path(r'C:\Users\RyanW\Desktop\Vexel_VXL\.env')
txt = env_path.read_text(encoding='utf-8') if env_path.exists() else ''
keys = ['STRIPE_SECRET_KEY','STRIPE_WEBHOOK_SECRET','NOWPAYMENTS_API_KEY','NOWPAYMENTS_IPN_SECRET','COINBASE_API_KEY','COINBASE_WEBHOOK_SECRET','CF_TUNNEL_TOKEN','VXL_PERMANENT_URL']
print('=== Vexel Live Keys & Tunnel Configurator (leave blank to keep current) ===')
for k in keys:
    m = re.search(rf'^{k}=(.*)$', txt, flags=re.M)
    cur = m.group(1).strip() if m else ''
    masked = (cur[:6]+'...'+cur[-4:]) if len(cur)>12 else ('(set)' if cur else '(empty)')
    val = input(f'{k} [{masked}]: ').strip()
    if val:
        txt = re.sub(rf'^{k}=.*$', f'{k}={val}', txt, flags=re.M) if re.search(rf'^{k}=', txt, flags=re.M) else txt + f'\n{k}={val}\n'
env_path.write_text(txt, encoding='utf-8')
print('Saved .env! Reloading VexelNode & VexelTunnel...')
subprocess.run([r'C:\Users\RyanW\Desktop\reload_env.bat'], shell=True)