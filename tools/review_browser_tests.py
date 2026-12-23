"""Run with the shared local server, installed Chrome and cached driver."""

from pathlib import Path
from tempfile import TemporaryDirectory

from browser_tests import SIZES, URL, admin_login
from segmentation_browser_tests import Dashboard
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait


def check(d, folder):
    admin_login(d)
    p = Dashboard(d)
    p.wait = WebDriverWait(d, 60, poll_frequency=0.15)
    d.get(URL + "/review-analysis")
    assert sum(p.chart("sentiment")[0]) == 6000
    p.show("demo")
    p.click("#all")
    p.find("#demoResult td")
    assert len(p.values("#demoResult tbody tr")) == 6
    print(p.find("#demoResult").text, flush=True)
    p.click("[data-example]")
    p.find("#network")
    p.click("#clear")
    p.click("#live")
    p.find("#text").send_keys("Excellent camera but poor battery")
    p.find("#prediction .stars")
    p.show("batch")
    p.click("#many")
    p.chart("ratings")
    p.click("#batch-export")
    p.wait.until(lambda _: (folder / "review-results.csv").exists())
    f = folder / "upload.csv"
    f.write_text(
        "comment,actual_rating\nGreat quality,5\nBad product,1", encoding="utf8"
    )
    d.find_element("id", "file").send_keys(str(f))
    p.find("#column")
    p.click("#send")
    p.find("#batch-out td")
    p.click("[data-row]")
    p.find("#inspect .stars")
    p.click("#dismiss")
    p.show("explore")
    p.click("[data-review]")
    p.find("#inspect .stars")
    p.click("#dismiss")
    p.show("product")
    p.click("#better")
    p.find("#alternatives td")
    p.click("#chat-toggle")
    assert "stars" in p.ask("Analyze this review: Excellent camera quality")
    assert "positive" in p.ask("Compare sentiment for products 1 and 2")
    p.click("#chat-toggle")
    for w, h in [*SIZES, (820, 1180), (360, 800), (1321, 800)]:
        print(w, h, flush=True)
        d.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride",
            {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": False},
        )
        for tab, selector in [
            ("overview", "#trend"),
            ("analyze", "#network"),
            ("batch", "#drop"),
            ("explore", "[data-review]"),
            ("product", "#choose"),
            ("risk", "#risks"),
            ("nlp", "#network"),
            ("model", "#accuracy"),
            ("learn", "#layers"),
            ("demo", "#all"),
        ]:
            d.execute_script("location.hash=arguments[0]", tab)
            p.find(selector)
            if w <= 1320:
                assert d.execute_script(
                    "return document.querySelector('#menu').getBoundingClientRect().right <= document.querySelector('#chat-toggle').getBoundingClientRect().left"
                ), w
            p.layout(", #workspace, .subnav, .topbar, .dash-title, .kpis")
            if tab in ("analyze", "overview") and w in (320, 1440):
                d.save_screenshot(f".test-output/reviews-{tab}-{w}.png")
        p.click("#theme")
        p.check_errors()
    d.get(URL + "/")
    p.click("#catalog .card-actions [data-detail]")
    p.click("[data-feedback] summary")
    p.click("[data-feedback] button")
    p.wait.until(
        lambda _: (
            "Compare" in p.find("[data-feedback] div").text
            or "No higher" in p.find("[data-feedback] div").text
        )
    )
    p.check_errors()


if __name__ == "__main__":
    opts = webdriver.ChromeOptions()
    opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1440,950")
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    Path(".test-output").mkdir(exist_ok=True)
    with TemporaryDirectory() as temp:
        opts.add_experimental_option("prefs", {"download.default_directory": temp})
        with webdriver.Chrome(options=opts) as d:
            d.execute_cdp_cmd(
                "Emulation.setEmulatedMedia",
                {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]},
            )
            try:
                check(d, Path(temp))
            except Exception:
                print(d.current_url, d.get_log("browser")[-3:])
                d.save_screenshot(".test-output/review-error.png")
                raise
    print("Review browser checks passed")
