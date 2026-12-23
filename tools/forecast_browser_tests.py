"""Run with a live local app and an already installed Chrome and driver."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from browser_tests import SIZES, URL, admin_login
from segmentation_browser_tests import Dashboard
from selenium import webdriver
from selenium.webdriver.support.ui import Select, WebDriverWait


def check(d, downloads):
    admin_login(d)
    p = Dashboard(d)
    p.wait = WebDriverWait(d, 60, poll_frequency=0.15)
    d.get(URL + "/sales-forecasting")
    p.chart("sales")
    assert len(p.values("[data-product]")) == 3
    p.click('[data-product="2"]')
    p.find("#sales")
    for days in [14, 30, 7]:
        Select(p.find("#horizon")).select_by_value(str(days))
        p.wait.until(lambda _: len(p.values("tbody tr")) == days)
    Select(p.find("#kind")).select_by_value("category")
    p.chart("sales")
    p.click("#export")
    p.wait.until(lambda _: list(downloads.glob("*.csv")))
    p.show("backtest")
    assert len(p.chart("sales")) == 3
    p.show("inventory")
    p.find("#plan")
    p.show("model")
    assert len(p.chart("loss")) == 2
    p.click("#chat-toggle")
    assert "units" in p.ask("Forecast product 1 for 14 days")
    p.click("#chat-toggle")
    d.get(URL + "/sales-forecasting?product_id=1&horizon=30")
    p.chart("sales")
    for w, h in [*SIZES, (1280, 720), (820, 1180), (360, 800), (1251, 820), (1321, 820)]:
        print(w, h, flush=True)
        d.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride",
            dict(width=w, height=h, deviceScaleFactor=1, mobile=False),
        )
        if w == 1280:
            p.click("#menu")
            p.find('#nav a[href="/sales-forecasting"]')
            p.click("#menu")
        for view, marker in [
            ("forecast", "#sales"),
            ("backtest", "#origin"),
            ("inventory", "#plan"),
            ("model", "#loss"),
        ]:
            d.execute_script("location.hash=arguments[0]", view)
            p.find(marker)
            p.chart("loss" if view == "model" else "sales")
            p.check_view()
            p.layout(", #selection, .subnav, .topbar, .kpis")
            if view == "forecast" and w in (1440, 390, 320):
                d.save_screenshot(f".test-output/sales-{w}.png")
        p.click("#theme")
        p.check_errors()


if __name__ == "__main__":
    os.environ["SE_OFFLINE"] = "true"
    os.environ["SE_AVOID_STATS"] = "true"
    Path(".test-output").mkdir(exist_ok=True)
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,900")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    with TemporaryDirectory() as folder:
        options.add_experimental_option("prefs", {"download.default_directory": folder})
        with webdriver.Chrome(options=options) as d:
            d.execute_cdp_cmd(
                "Emulation.setEmulatedMedia",
                {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]},
            )
            try:
                check(d, Path(folder))
            except Exception:
                d.save_screenshot(".test-output/sales-error.png")
                print(d.current_url, d.get_log("browser")[-3:])
                raise
    print("All sales browser checks passed")
