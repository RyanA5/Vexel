import os
for _l in (open(".env",encoding="utf-8").read().splitlines() if os.path.exists(".env") else []):
    if "=" in _l and not _l.strip().startswith("#"): _k,_v=_l.strip().split("=",1); os.environ.setdefault(_k.strip(),_v.strip())
import os
_PRICE_CACHE = {"ts": 0, "price": None}
def get_vxl_usd_rate(default_rate=1.0):
    url = os.environ.get("VXL_PRICE_FEED_URL", "").strip()
    if url:
        now = int(time.time())
        if _PRICE_CACHE["price"] is not None and now - _PRICE_CACHE["ts"] < 30:
            return _PRICE_CACHE["price"]
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Vexel-Exchange/1.0"})
            data = json.loads(urllib.request.urlopen(req, timeout=5).read().decode())
            p = (data.get("pairs") or [data])[0] if isinstance(data, dict) else data[0]
            val = p.get("priceUsd") or p.get("price") or p.get("usd")
            if val is not None and float(val) > 0:
                _PRICE_CACHE["price"], _PRICE_CACHE["ts"] = round(float(val), 6), now
                return _PRICE_CACHE["price"]
        except Exception:
            pass
    env_r = os.environ.get("VXL_USD_RATE", "").strip()
    if env_r:
        try: return round(float(env_r), 6)
        except Exception: pass
    return round(float(default_rate), 6)

import urllib.request
NP_API_KEY = os.environ.get("NOWPAYMENTS_API_KEY", "")
CB_API_KEY = os.environ.get("COINBASE_API_KEY", "")
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
SERVER_PUBLIC_URL = os.environ.get("VXL_PUBLIC_URL", "http://127.0.0.1:54850").rstrip("/")

def create_checkout(q, prov="nowpayments"):
    prov = (prov or "nowpayments").lower()
    qid, fiat = q["quote_id"], q["local_fiat"] if "local_fiat" in q else q["sent_fiat"] if "sent_fiat" in q else q["total_fiat"]
    if prov == "stripe":
        if not STRIPE_SECRET_KEY: return 200, {"provider": "stripe", "mode": "dry_run_no_api_key", "quote": q, "checkout_url": None}
        import urllib.parse
        cents = max(50, int(round(float(fiat) * 100)))
        form = urllib.parse.urlencode({"mode": "payment", "success_url": f"{SERVER_PUBLIC_URL}/?paid={{CHECKOUT_SESSION_ID}}", "cancel_url": SERVER_PUBLIC_URL, "line_items[0][price_data][currency]": q["currency"].lower(), "line_items[0][price_data][product_data][name]": f"{q['amount_vxl']} VXL", "line_items[0][price_data][unit_amount]": str(cents), "line_items[0][quantity]": "1", "metadata[quote_id]": qid, "metadata[buyer_address]": q["buyer_address"]}).encode()
        req = urllib.request.Request("https://https://stripe.com", data=form, headers={"Authorization": f"Bearer {STRIPE_SECRET_KEY}", "Content-Type": "application/x-www-form-urlencoded"})
        try:
            res = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())
            return 200, {"provider": "stripe", "mode": "live", "quote": q, "checkout_url": res.get("url")}
        except Exception as e: return 520, {"error": "STRIPE_API_ERROR", "message": str(e)}
    if prov == "coinbase":
        if not CB_API_KEY: return 200, {"provider": "coinbase", "mode": "dry_run_no_api_key", "quote": q, "checkout_url": None}
        body = json.dumps({"name": f"{q['amount_vxl']} VXL", "pricing_type": "fixed_price", "local_price": {"amount": str(fiat), "currency": q["currency"]}, "metadata": {"quote_id": qid, "buyer_address": q["buyer_address"]}}).encode()
        req = urllib.request.Request("https://api.commerce.coinbase.com/charges", data=body, headers={"Content-Type": "application/json", "X-CC-Api-Key": CB_API_KEY, "X-CC-Version": "2018-03-22"})
        try:
            res = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())
            return 200, {"provider": "coinbase", "mode": "live", "quote": q, "checkout_url": res.get("data", {}).get("hosted_url")}
        except Exception as e: return 520, {"error": "COINBASE_API_ERROR", "message": str(e)}
    if not NP_API_KEY: return 200, {"provider": "nowpayments", "mode": "dry_run_no_api_key", "quote": q, "checkout_url": None}
    body = json.dumps({"price_amount": fiat, "price_currency": q["currency"].lower(), "order_id": qid, "ipn_callback_url": f"{SERVER_PUBLIC_URL}/webhook/nowpayments", "success_url": SERVER_PUBLIC_URL}).encode()
    req = urllib.request.Request("https://api.nowpayments.io/v1/invoice", data=body, headers={"Content-Type": "application/json", "x-api-key": NP_API_KEY})
    try:
        res = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())
        return 200, {"provider": "nowpayments", "mode": "live", "quote": q, "checkout_url": res.get("invoice_url")}
    except Exception as e: return 520, {"error": "NOWPAYMENTS_API_ERROR", "message": str(e)}

import hashlib, hmac, json, os, sqlite3, time, uuid
from importlib import import_module
cfg = import_module("1_config")
wal = import_module("2_wallet")

MAX_ORDER_VXL = 1000.0
NP_IPN_SECRET = os.environ.get("NOWPAYMENTS_IPN_SECRET", "test_np_secret")
CB_WEBHOOK_SECRET = os.environ.get("COINBASE_WEBHOOK_SECRET", "test_cb_secret")

def _sort_d(o):
    if isinstance(o, dict): return {k: _sort_d(o[k]) for k in sorted(o)}
    if isinstance(o, list): return [_sort_d(x) for x in o]
    return o

def ensure_table(db_lock):
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
        conn.execute("CREATE TABLE IF NOT EXISTS vxl_quotes (quote_id TEXT PRIMARY KEY, buyer_addr TEXT NOT NULL, amount_vxl REAL NOT NULL, fee_vxl REAL NOT NULL, total_fiat REAL NOT NULL, currency TEXT NOT NULL, status TEXT NOT NULL, expires_at INTEGER NOT NULL, tx_id TEXT)")
        conn.commit(); conn.close()

def get_bonding_quote(conn, amt):
    vc = import_module('vxl_curve')
    vc.assert_protocol_lock()
    sold = float(conn.execute("SELECT COALESCE(SUM(amount_vxl), 0.0) FROM vxl_quotes WHERE status='DELIVERED'").fetchone()[0])
    s0 = round(sold, 8)
    if s0 + float(amt) > vc.CURVE_CAP:
        raise ValueError(f'Bonding curve 10,000,000 VXL cap exceeded (remaining: {round(vc.CURVE_CAP - s0, 8)} VXL)')
    s1 = round(s0 + float(amt), 8)
    usd = round(max(0.01, 0.5 * vc.CURVE_SLOPE * (s1**2 - s0**2)), 2)
    return usd, round(vc.CURVE_SLOPE * s0, 6), round(vc.CURVE_SLOPE * s1, 6), s0, round(vc.CURVE_CAP - s1, 4)

def create_quote(db_lock, buyer_addr, amount_vxl, currency="USD", rate=1.0):
    ensure_table(db_lock)
    amt = round(float(amount_vxl), 8)
    if amt <= 0 or amt > MAX_ORDER_VXL:
        return 400, {"error": "MAX_ORDER_EXCEEDED", "message": f"Max {MAX_ORDER_VXL} VXL per order"}
    if not buyer_addr or not isinstance(buyer_addr, str) or len(buyer_addr.strip()) < 10:
        return 400, {"error": "INVALID_ADDRESS", "message": "Valid buyer VXL address required"}
    now = int(time.time())
    needed = round(amt + cfg.MIN_FEE_VXL, 8)
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
        conn.execute("UPDATE vxl_quotes SET status='EXPIRED' WHERE status='PENDING' AND expires_at < ?", (now,))
        va = wal.load_wallets()["validator"]["address"]
        bal = (conn.execute("SELECT COALESCE(balance_vxl, 0.0) FROM balances WHERE address=?", (va,)).fetchone() or [0.0])[0]
        res = conn.execute("SELECT COALESCE(SUM(amount_vxl + fee_vxl), 0.0) FROM vxl_quotes WHERE status='PENDING'").fetchone()[0]
        if round(bal - res, 8) < needed:
            conn.close()
            return 503, {"error": "INSUFFICIENT_TREASURY_LIQUIDITY"}
        qid = f"VXL-QUOTE-{uuid.uuid4()}"
        try: fiat, spot_before, spot_after, prev_sold, rem_supply = get_bonding_quote(conn, amt)
        except ValueError as e: conn.close(); return 400, {"error": "CURVE_CAP_EXCEEDED", "message": str(e)}
        conn.execute("INSERT INTO vxl_quotes VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?, NULL)", (qid, buyer_addr.strip(), amt, cfg.MIN_FEE_VXL, fiat, currency.upper(), now + 300))
        conn.commit(); conn.close()
    return 200, {"quote_id": qid, "status": "PENDING", "treasury_wallet": va, "buyer_address": buyer_addr.strip(), "amount_vxl": amt, "fee_vxl": cfg.MIN_FEE_VXL, "total_fiat": fiat, "spot_price_before": spot_before, "spot_price_after": spot_after, "previous_sold_vxl": prev_sold, "remaining_supply_vxl": rem_supply, "currency": currency.upper(), "expires_at": now + 300}

def fulfill_quote(db_lock, quote_id):
    ensure_table(db_lock)
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
        row = conn.execute("SELECT buyer_addr, amount_vxl, status, expires_at, tx_id FROM vxl_quotes WHERE quote_id=?", (quote_id,)).fetchone()
        if not row:
            conn.close(); return {"ok": False, "error": "Quote not found"}
        buyer_addr, amt, status, exp, existing_tx = row
        if status == "DELIVERED":
            conn.close(); return {"ok": True, "status": "DELIVERED", "tx_id": existing_tx, "idempotent": True}
        if status != "PENDING" or int(time.time()) > exp or amt <= 0 or amt > MAX_ORDER_VXL:
            conn.close(); return {"ok": False, "error": "Quote expired or invalid"}
        conn.close()
        import_module("vxl_curve").assert_protocol_lock(); wal.send_vxl("validator", buyer_addr, amt)
        conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
        tx_row = conn.execute("SELECT tx_id FROM tx_log WHERE recipient=? AND amount_vxl=? ORDER BY timestamp DESC LIMIT 1", (buyer_addr, amt)).fetchone()
        tx_id = tx_row[0] if tx_row else "confirmed"
        conn.execute("UPDATE vxl_quotes SET status='DELIVERED', tx_id=? WHERE quote_id=?", (tx_id, quote_id))
        conn.commit(); conn.close()
    return {"ok": True, "quote_id": quote_id, "status": "DELIVERED", "sent_vxl": amt, "recipient": buyer_addr, "tx_id": tx_id}

def handle_post(path, remote_ip, headers, raw, db_lock):
    if path == "/test-pay":
        if remote_ip != "127.0.0.1": return 403, {"error": "Local requests only."}
        try: p = json.loads(raw.decode("utf-8"))
        except Exception: return 400, {"error": "Invalid JSON"}
        return 200, fulfill_quote(db_lock, p.get("quote_id",""))
    if path in ("/quote", "/create-checkout"):
        if remote_ip != "127.0.0.1" and os.environ.get("VXL_PUBLIC_CHECKOUT", "1") != "1": return 403, {"error": "Public checkout disabled."}
        try: p = json.loads(raw.decode("utf-8"))
        except Exception: return 400, {"error": "Invalid JSON"}
        rate = get_vxl_usd_rate(p.get("rate", 1.0))
        code, q = create_quote(db_lock, p.get("buyer_address",""), p.get("amount_vxl",0), p.get("currency","USD"), rate)
        if path == "/quote" or code != 200: return code, q
        return create_checkout(q, p.get("provider","nowpayments"))
    if path == "/webhook/stripe":
        if not STRIPE_WEBHOOK_SECRET: return 503, {"error": "STRIPE_WEBHOOK_SECRET_NOT_CONFIGURED"}
        sig_hdr = headers.get("Stripe-Signature", "")
        parts = dict(item.split("=", 1) for item in sig_hdr.split(",") if "=" in item)
        ts_s, v1 = parts.get("t", ""), parts.get("v1", "")
        if not ts_s.isdigit() or abs(int(time.time()) - int(ts_s)) > 300: return 401, {"error": "Stale or missing Stripe timestamp"}
        signed_payload = f"{ts_s}.{raw.decode('utf-8', errors='replace')}".encode()
        exp = hmac.new(STRIPE_WEBHOOK_SECRET.encode(), signed_payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(exp, v1.strip()): return 401, {"error": "Invalid Stripe signature"}
        try: data = json.loads(raw.decode("utf-8"))
        except Exception: return 400, {"error": "Invalid JSON"}
        if data.get("type") in ("checkout.session.completed", "payment_intent.succeeded"):
            obj = data.get("data", {}).get("object", {})
            qid = (obj.get("metadata") or {}).get("quote_id", "")
            return 200, {"received": True, "fulfillment": fulfill_quote(db_lock, qid)}
        return 200, {"received": True, "event_type": data.get("type")}
    if path == "/webhook/nowpayments":
        sig = headers.get("x-nowpayments-sig", "")
        try: data = json.loads(raw.decode("utf-8"))
        except Exception: return 400, {"error": "Invalid JSON"}
        exp = hmac.new(NP_IPN_SECRET.encode(), json.dumps(_sort_d(data), separators=(",",":")).encode(), hashlib.sha512).hexdigest()
        if not hmac.compare_digest(exp, sig.strip()): return 401, {"error": "Invalid signature"}
        if data.get("payment_status") == "finished":
            return 200, {"received": True, "fulfillment": fulfill_quote(db_lock, data.get("order_id",""))}
        return 200, {"received": True, "status": data.get("payment_status")}
    if path == "/webhook/coinbase":
        sig = headers.get("X-CC-Webhook-Signature", "")
        exp = hmac.new(CB_WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(exp, sig.strip()): return 401, {"error": "Invalid signature"}
        try: data = json.loads(raw.decode("utf-8"))
        except Exception: return 400, {"error": "Invalid JSON"}
        ev = data.get("event", {})
        if ev.get("type") == "charge:confirmed":
            qid = ev.get("data", {}).get("metadata", {}).get("quote_id","")
            return 200, {"received": True, "fulfillment": fulfill_quote(db_lock, qid)}
        return 200, {"received": True, "event_type": ev.get("type")}
    return None, None
