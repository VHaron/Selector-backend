import logging
import os

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("standalone_selector")

ROOMS = {'GGNetwork': '246', 'iPoker': '247', 'WPN': '252', 'Pokerdom': '264', 'CoinPoker': '265'}