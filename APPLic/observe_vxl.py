import json
import time
from datetime import datetime, timezone
from urllib.request import urlopen


NODE_URL = "http://127.0.0.1:54850/"
REFRESH_SECONDS = 5


def read_node_state():
    with urlopen(NODE_URL, timeout=3) as response:
        if response.status != 200:
            raise RuntimeError(f"Node returned HTTP {response.status}")
        return json.load(response)


def main():
    print("Vexel VXL node monitor (read-only). Press Ctrl+C to stop.")
    try:
        while True:
            observed_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            try:
                state = read_node_state()
                last_block = datetime.fromtimestamp(state["last_timestamp"], timezone.utc)
                seconds_since_block = max(0, int((datetime.now(timezone.utc) - last_block).total_seconds()))
                print(
                    f"{observed_at} | RUNNING | height {state['height']} | "
                    f"last block {last_block:%Y-%m-%d %H:%M:%S UTC} | "
                    f"{seconds_since_block}s / {state['block_time_sec']}s target | "
                    f"supply {state['circulating_vxl']} VXL",
                    flush=True,
                )
            except (OSError, RuntimeError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
                print(f"{observed_at} | NODE UNAVAILABLE | {error}", flush=True)
            time.sleep(REFRESH_SECONDS)
    except KeyboardInterrupt:
        print("\nVXL monitor stopped.")


if __name__ == "__main__":
    main()
