import hashlib, json, math
from importlib import import_module
MAX_SUPPLY, CURVE_CAP, MINING_CAP, CURVE_SLOPE, INIT_REWARD = 32000000.0, 10000000.0, 22000000.0, 0.000002, 392.14325658
LOCK_HASH = hashlib.sha256(f'{MAX_SUPPLY:.8f}:{CURVE_CAP:.8f}:{MINING_CAP:.8f}:{CURVE_SLOPE:.8f}:{INIT_REWARD:.8f}'.encode()).hexdigest()
def assert_protocol_lock():
    c = import_module('1_config')
    assert (round(c.MAX_SUPPLY_VXL,8), round(c.BONDING_CURVE_SUPPLY_VXL,8), round(c.MINING_SUPPLY_VXL,8), round(c.CURVE_SLOPE_USD,8), round(c.INITIAL_BLOCK_REWARD_VXL,8)) == (MAX_SUPPLY, CURVE_CAP, MINING_CAP, CURVE_SLOPE, INIT_REWARD), 'Protocol lock mismatch'
def quote_curve(usd, sold=0.0):
    assert_protocol_lock()
    if sold >= CURVE_CAP: return {'status':'SOLD_OUT','vxl_out':0.0,'usd_charged':0.0,'new_sold':CURVE_CAP,'spot_price':None,'uncapped_market':True}
    t = math.sqrt(sold**2 + usd / (0.5 * CURVE_SLOPE))
    ns = min(CURVE_CAP, t)
    uc = 0.5 * CURVE_SLOPE * (ns**2 - sold**2) if t > CURVE_CAP else usd
    return {'status':'CAP_REACHED' if t>CURVE_CAP else 'FILLED','vxl_out':round(ns-sold,8),'usd_charged':round(uc,2),'new_sold':round(ns,8),'spot_price':round(CURVE_SLOPE*ns,8)}

import sqlite3
def get_curve_sold():
    c=import_module('1_config')
    with sqlite3.connect(c.DB_PATH) as db:
        db.execute('CREATE TABLE IF NOT EXISTS curve_state (id INTEGER PRIMARY KEY, sold REAL, raised REAL)')
        db.execute('INSERT OR IGNORE INTO curve_state VALUES (1, 0.0, 0.0)')
        return db.execute('SELECT sold FROM curve_state WHERE id=1').fetchone()[0]
def settle_curve_usd(usd):
    sold=get_curve_sold()
    q=quote_curve(usd, sold)
    if q['vxl_out']>0:
        c=import_module('1_config')
        with sqlite3.connect(c.DB_PATH) as db:
            db.execute('UPDATE curve_state SET sold=?, raised=ROUND(raised+?,2) WHERE id=1', (q['new_sold'], q['usd_charged']))
    return q

if __name__ == '__main__':
    assert_protocol_lock()
    print(json.dumps({'locked':True,'hash':LOCK_HASH,'max':MAX_SUPPLY,'curve_cap':CURVE_CAP,'mining_cap':MINING_CAP,'reward':INIT_REWARD}))
