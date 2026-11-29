"""Take browser screenshots of the lab web UIs with Selenium (headless Chrome).

usage: python web_screenshots.py <out_dir> <name>=<url>[@wait_seconds] ...
Special: grafana login is performed automatically for http://localhost:3000 URLs.
"""
import os
import sys
import time

import requests
from selenium import webdriver

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
opts = webdriver.ChromeOptions()
opts.add_argument("--headless=new")
opts.add_argument("--window-size=1600,1000")
opts.add_argument("--force-device-scale-factor=1")
drv = webdriver.Chrome(options=opts)
drv.implicitly_wait(5)
logged_in = False
try:
    for spec in sys.argv[2:]:
        name, url = spec.split("=", 1)
        wait = 6
        if "@" in url.rsplit("/", 1)[-1]:
            url, w = url.rsplit("@", 1)
            wait = int(w)
        if url.startswith("http://localhost:3000") and not logged_in:
            # log in via the API and hand the session cookie to the browser
            s = requests.Session()
            r = s.post("http://localhost:3000/login", timeout=10,
                       json={"user": "admin", "password": os.getenv("GRAFANA_PASSWORD", "admin")})
            r.raise_for_status()
            drv.get("http://localhost:3000/robots.txt")
            for c in s.cookies:
                drv.add_cookie({"name": c.name, "value": c.value, "path": "/"})
            logged_in = True
        drv.get(url)
        time.sleep(wait)
        path = os.path.join(out, f"{name}.png")
        drv.save_screenshot(path)
        print("saved", path)
finally:
    drv.quit()
