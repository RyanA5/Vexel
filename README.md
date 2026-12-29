# Vexel (VXL)

Lightweight Proof-of-Work cryptocurrency, local node, desktop storefront, and payment webhook processor.

## Tokenomics & Supply Rules
- **Total Cap:** 32,000,000.00 VXL
- **Sale Allocation:** 10,000,000.00 VXL (bonding curve starting at $0.00)
- **Mining Pool:** 22,000,000.00 VXL
- **Era 0 Reward:** 392.14325658 VXL (halving every 28,051 blocks across 20 eras; 1800s target block time)
- **Network Fee:** 0.01 VXL fixed fee

## Running Locally
1. Install dependencies: `pip install cryptography pywebview`
2. Start the node & storefront: `python start.py` (or open `http://127.0.0.1:54850`)
3. Launch desktop storefront: `python app.py` or `VexelVXL.exe`
4. Unified state directory: `%LOCALAPPDATA%\VexelVXL` (`vexel_vxl.db` and `wallets.json`)

## Live Checkout & Payment Webhooks
Configure `.env` in the project root:
- `VXL_PUBLIC_URL` / `VXL_PERMANENT_URL` & `CF_TUNNEL_TOKEN` (Cloudflare Tunnel)
- `STRIPE_SECRET_KEY` & `STRIPE_WEBHOOK_SECRET` -> `POST /webhook/stripe` (`checkout.session.completed`, `payment_intent.succeeded`)
- `NOWPAYMENTS_API_KEY` & `NOWPAYMENTS_IPN_SECRET` -> `POST /webhook/nowpayments` (HMAC-SHA512)
- `COINBASE_API_KEY` & `COINBASE_WEBHOOK_SECRET` -> `POST /webhook/coinbase` (`charge:confirmed`, HMAC-SHA256)

## Background Windows Services (NSSM)
- `VexelNode`: runs `start.py` on port `54850`
- `VexelTunnel`: runs `auto_sync_tunnel.py` and syncs the public HTTPS URL
