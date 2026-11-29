"""End-to-end browser tests for TaskApp (Selenium + pytest).

  pytest -v 06-testing/selenium --junitxml=06-testing/results/selenium.xml
A screenshot of the final page state for every test is saved to 06-testing/screenshots/.
"""
import time

import pytest
import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def set_flag(app_url, token, name, enabled):
    r = requests.put(f"{app_url}/api/flags/{name}", json={"enabled": enabled},
                     headers={"X-Admin-Token": token}, timeout=5)
    r.raise_for_status()


@pytest.fixture(autouse=True)
def reset_flags(app_url, admin_token):
    for f in ("new_ui_banner", "dark_mode", "simulate_errors", "simulate_latency"):
        set_flag(app_url, admin_token, f, False)
    yield
    for f in ("new_ui_banner", "dark_mode"):
        set_flag(app_url, admin_token, f, False)


def test_home_page_loads(driver, app_url):
    driver.get(app_url)
    assert driver.title == "TaskApp"
    assert driver.find_element(By.ID, "title").text == "TaskApp"
    assert len(driver.find_elements(By.CSS_SELECTOR, "#item-list li")) >= 1


def test_add_item_via_form(driver, app_url):
    driver.get(app_url)
    name = f"selenium task {int(time.time())}"
    driver.find_element(By.ID, "item-input").send_keys(name)
    driver.find_element(By.ID, "add-btn").click()
    WebDriverWait(driver, 5).until(EC.text_to_be_present_in_element((By.ID, "item-list"), name))
    assert f"Added: {name}" in driver.find_element(By.ID, "message").text


def test_empty_item_is_rejected_by_browser_validation(driver, app_url):
    driver.get(app_url)
    before = len(driver.find_elements(By.CSS_SELECTOR, "#item-list li"))
    driver.find_element(By.ID, "add-btn").click()  # input has `required`
    validity = driver.execute_script("return document.getElementById('item-input').validity.valueMissing")
    assert validity is True
    assert len(driver.find_elements(By.CSS_SELECTOR, "#item-list li")) == before


def test_xss_payload_is_rendered_as_text(driver, app_url):
    driver.get(app_url)
    payload = "<img src=x onerror=alert(1)>"
    driver.find_element(By.ID, "item-input").send_keys(payload)
    driver.find_element(By.ID, "add-btn").click()
    WebDriverWait(driver, 5).until(EC.text_to_be_present_in_element((By.ID, "item-list"), payload))
    assert driver.find_elements(By.CSS_SELECTOR, "#item-list img") == []


def test_feature_flag_banner_off_by_default(driver, app_url):
    driver.get(app_url)
    assert driver.find_elements(By.ID, "new-banner") == []


def test_feature_flag_banner_on(driver, app_url, admin_token):
    set_flag(app_url, admin_token, "new_ui_banner", True)
    driver.get(app_url)
    banner = driver.find_element(By.ID, "new-banner")
    assert banner.is_displayed()
    assert "redesigned" in banner.text


def test_feature_flag_dark_mode(driver, app_url, admin_token):
    set_flag(app_url, admin_token, "dark_mode", True)
    driver.get(app_url)
    assert "dark" in driver.find_element(By.TAG_NAME, "body").get_attribute("class")
