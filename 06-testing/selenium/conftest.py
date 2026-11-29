import os
import pathlib

import pytest
from selenium import webdriver

APP_URL = os.getenv("APP_URL", "http://localhost:5000")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "change-me-lab-token")
REMOTE_URL = os.getenv("SELENIUM_REMOTE_URL")  # e.g. http://localhost:4444/wd/hub (selenium/standalone-chrome)
HEADLESS = os.getenv("HEADLESS", "1") == "1"
SHOTS = pathlib.Path(__file__).resolve().parent.parent / "screenshots"


@pytest.fixture(scope="session")
def app_url():
    return APP_URL


@pytest.fixture(scope="session")
def admin_token():
    return ADMIN_TOKEN


@pytest.fixture()
def driver(request):
    opts = webdriver.ChromeOptions()
    if HEADLESS:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1280,900")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    # Selenium Manager downloads a matching chromedriver automatically for local runs
    drv = webdriver.Remote(command_executor=REMOTE_URL, options=opts) if REMOTE_URL else webdriver.Chrome(options=opts)
    drv.implicitly_wait(3)
    yield drv
    SHOTS.mkdir(exist_ok=True)
    drv.save_screenshot(str(SHOTS / f"{request.node.name}.png"))
    drv.quit()
