import sqlite3
from importlib import import_module
from flask import Flask, jsonify, send_from_directory
cfg = import_module("1_config")
app = Flask(__name__, static_folder="public_site", static_url_path="")
def get_chain_stats():
    if not cfg.DB_PATH.exists(): return {"height": 0, "minted_vxl": 0.0}
    conn = sqlite3.connect(cfg.DB_PATH, timeout=15.0)
    try:
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(MAX(height), 0) FROM blocks")
        h = int(cur.fetchone()[0])
        return {"height": h, "minted_vxl": round(sum(cfg.get_block_reward(i) for i in range(1, h+1)), 8)}
    except sqlite3.Error: return {"height": 0, "minted_vxl": 0.0}
    finally: conn.close()
@app.route("/")
def index(): return send_from_directory("public_site", "index.html")
@app.route("/api/status")
def api_status():
    s = get_chain_stats()
    return jsonify({"network": cfg.NETWORK_NAME, "ticker": cfg.NETWORK_TICKER, "protocol_version": cfg.PROTOCOL_VERSION, "protocol_lock_hash": cfg.PROTOCOL_LOCK_HASH, "max_supply_vxl": cfg.MAX_SUPPLY_VXL, "sale_allocation_vxl": cfg.SALE_ALLOCATION_VXL, "current_height": s["height"], "circulating_mined_vxl": s["minted_vxl"], "next_block_reward_vxl": cfg.get_block_reward(s["height"]+1)})
if __name__ == "__main__": app.run(host="127.0.0.1", port=8080, debug=False)