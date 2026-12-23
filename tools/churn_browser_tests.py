"""Run against the local FastAPI process using headless Chrome."""

from pathlib import Path
from tempfile import TemporaryDirectory

from browser_tests import SIZES, URL, admin_login, api
from segmentation_browser_tests import Dashboard
from selenium import webdriver
from selenium.webdriver.support.ui import Select, WebDriverWait


def check(page, folder):
    page.wait = WebDriverWait(page.driver, 60, poll_frequency=0.15)
    driver = page.driver
    admin_login(driver)
    driver.get(URL + "/churn-prediction")
    s = api("/churn/summary")
    assert page.chart("bands")[0] == list(s["risk_distribution"].values())
    page.click("#refresh")
    page.find("#refresh:enabled")
    page.chart("bands")
    page.click('[data-risk="High Risk"]')
    page.find("#matches tbody")
    page.click("#export")
    page.wait.until(lambda _: (folder / "customer-churn.csv").exists())
    assert (
        len(
            (folder / "customer-churn.csv").read_text(encoding="utf-8-sig").splitlines()
        )
        == s["risk_distribution"]["High Risk"] + 1
    )
    page.click("#matches td a")
    page.chart("sensitivity")
    page.chart("months")
    page.find(".suggestion")
    page.show("predict")
    page.find("#submit:enabled")
    page.click("#submit")
    page.chart("sensitivity")
    page.click("#example")
    page.find("#submit:enabled")
    page.click("#compare-scenarios")
    page.wait.until(lambda _: "saved" in page.find("#sim-status").text)
    field = page.find("#monthly")
    field.clear()
    field.send_keys("1200")
    page.click("#compare-scenarios")
    page.wait.until(lambda _: "percentage points" in page.find("#sim-status").text)
    page.click("#chat-toggle")
    assert "sensitivity" in page.ask(
        "Predict churn for " + s["demos"][0]["customer_id"]
    )
    assert "precision" in page.ask("What is the model accuracy?")
    page.click("#chat-toggle")
    page.show("overview")
    for dim in ["recency", "frequency", "monetary"]:
        Select(page.find("#dimension")).select_by_value(dim)
        page.chart("relations")
    for width, height in [*SIZES, (820, 1180), (360, 800)]:
        driver.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride",
            dict(width=width, height=height, deviceScaleFactor=1, mobile=False),
        )
        print(width, height, flush=True)
        page.click("#theme")
        for tab, selector in [
            ("overview", "#bands"),
            ("risk", "#matches tbody"),
            ("customer/" + s["demos"][0]["customer_id"], "#months"),
            ("predict", "#submit:enabled"),
            ("retention", ".exposure"),
            ("model", "#roc"),
            ("learn", "#brain"),
            ("demo", ".jump"),
        ]:
            driver.execute_script("location.hash=arguments[0]", tab)
            page.find(selector)
            page.check_view()
            page.layout(", .subnav, .fields, .kpis, .values")
            if width in (1440, 320, 390) and tab in ("overview", "predict", "model"):
                driver.save_screenshot(f".test-output/{tab}-{width}.png")
        page.check_errors()


if __name__ == "__main__":
    Path(".test-output").mkdir(exist_ok=True)
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,900")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    with TemporaryDirectory() as folder:
        options.add_experimental_option("prefs", {"download.default_directory": folder})
        with webdriver.Chrome(options=options) as driver:
            driver.execute_cdp_cmd(
                "Emulation.setEmulatedMedia",
                {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]},
            )
            try:
                check(Dashboard(driver), Path(folder))
            except Exception:
                print(driver.current_url, driver.get_log("browser")[-3:])
                driver.save_screenshot(".test-output/churn-error.png")
                raise
    print("All churn browser checks passed.")
