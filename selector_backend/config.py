import logging
import os
import urllib3

UPSTREAM_TLS_VERIFY = os.getenv("UPSTREAM_TLS_VERIFY", "true").strip().lower() not in {"0", "false", "no"}
if not UPSTREAM_TLS_VERIFY:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("mvp_selector")

ROOMS = {'GGNetwork': '246', 'iPoker': '247', 'WPN': '252', 'Pokerdom': '264', 'CoinPoker': '265'}
