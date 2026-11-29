"""Drive the running Streamlit app in headless Chrome and save demo screenshots.

Usage (app must already be running on :8501):
  python scripts/capture_demo.py --idea "..." --city "..." --target "..." --out docs/screenshots
"""
from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait

logger = logging.getLogger("capture")


def _fill(driver: webdriver.Chrome, label: str, value: str) -> None:
    box = driver.find_element(By.CSS_SELECTOR, f'input[aria-label="{label}"]')
    box.clear()
    box.send_keys(value)


def _shot(driver: webdriver.Chrome, path: Path, height: int | None = None) -> None:
    if height:
        driver.set_window_size(1400, height)
        time.sleep(1.5)
    driver.save_screenshot(str(path))
    logger.info("saved %s", path)


def _content_height(driver: webdriver.Chrome) -> int:
    h = driver.execute_script(
        "const m=document.querySelector('[data-testid=\"stMain\"]')||document.querySelector('section.main');"
        "return m ? m.scrollHeight : document.body.scrollHeight;"
    )
    return min(int(h) + 80, 7000)


def _click_tab(driver: webdriver.Chrome, text: str) -> None:
    tabs = driver.find_elements(By.XPATH, f'//*[@role="tab"][contains(., "{text}")]')
    if not tabs:
        raise RuntimeError(f"tab {text!r} not found")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'}); arguments[0].click();", tabs[0])
    time.sleep(2)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8501")
    p.add_argument("--idea", required=True)
    p.add_argument("--city", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--out", default="docs/screenshots")
    p.add_argument("--timeout", type=int, default=900)
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    opts = webdriver.ChromeOptions()
    for flag in ("--headless=new", "--disable-gpu", "--no-sandbox", "--disable-extensions",
                 "--window-size=1400,1000", "--force-device-scale-factor=1"):
        opts.add_argument(flag)
    driver = webdriver.Chrome(options=opts)
    try:
        driver.get(a.url)
        wait = WebDriverWait(driver, 60)
        wait.until(ec.presence_of_element_located((By.CSS_SELECTOR, 'input[aria-label="Business idea *"]')))
        time.sleep(2)
        _fill(driver, "Business idea *", a.idea)
        _fill(driver, "City *", a.city)
        _fill(driver, "Target customer *", a.target)
        _shot(driver, out / "1-input-form.png")

        driver.find_element(By.XPATH, '//button[.//p[contains(., "Research my market")]]').click()
        time.sleep(45)
        _shot(driver, out / "2-live-progress.png", _content_height(driver))

        WebDriverWait(driver, a.timeout, poll_frequency=5).until(
            ec.presence_of_element_located((By.XPATH, '//button[.//p[contains(., "Download PDF")]]'))
        )
        time.sleep(3)
        _shot(driver, out / "3-report.png", _content_height(driver))
        _click_tab(driver, "Competitor data")
        _shot(driver, out / "4-competitor-data.png", _content_height(driver))
        _click_tab(driver, "Checks")
        _shot(driver, out / "5-checks.png", _content_height(driver))
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
