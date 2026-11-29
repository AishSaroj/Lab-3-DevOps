"""Take browser screenshots of the lab web UIs with Selenium (headless Chrome).

usage: python web_screenshots.py <out_dir> <name>=<url>[@wait_seconds] ...
Special: grafana login is performed automatically for http://localhost:3000 URLs.
"""
import os
import sys
import time

from selenium import webdriver
from selenium.webdriver.common.by import By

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
            drv.get("http://localhost:3000/login")
            time.sleep(3)
            drv.find_element(By.NAME, "user").send_keys("admin")
            drv.find_element(By.NAME, "password").send_keys(os.getenv("GRAFANA_PASSWORD", "admin"))
            drv.find_element(By.CSS_SELECTOR, "button[type=submit]").click()
            time.sleep(3)
            if "change-password" in drv.current_url or "Skip" in drv.page_source:
                try:
                    drv.find_element(By.XPATH, "//*[text()='Skip']").click()
                except Exception:
                    pass
            logged_in = True
        drv.get(url)
        time.sleep(wait)
        path = os.path.join(out, f"{name}.png")
        drv.save_screenshot(path)
        print("saved", path)
finally:
    drv.quit()
