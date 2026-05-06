import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

PROXY_FILE = os.path.join(DATA_DIR, "proxies.json")

TEST_URLS = [
    "https://ipinfo.io/json",
    "http://icanhazip.com",
    "https://api.ipify.org?format=json",
    "https://checkip.amazonaws.com",
    "http://ifconfig.me/ip",
    "https://api.seeip.org/jsonip",
    "https://ipwho.is",
    "https://api.my-ip.io/v2/ip.json",
    "http://whatismyip.akamai.com",
    "http://bot.whatismyipaddress.com",
    "http://eth0.me",
    "http://myip.dnsomatic.com",
    "http://ip.tyk.nu",
]
TEST_URL = TEST_URLS[0]
TEST_TIMEOUT = 15
VERIFY_IP = True

MAX_CONCURRENT = 50
MAX_RETRIES = 2

SCHEDULE_INTERVAL = 1800

PROTOCOLS = ["http", "https"]

LOG_LEVEL = "INFO"
