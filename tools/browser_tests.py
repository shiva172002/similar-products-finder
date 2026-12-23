"""Exercise the running application in Chrome, using live API data as reference.

Start FastAPI first, install Selenium in the development environment, then run
python tools/browser_tests.py. The application itself does not need Selenium.
"""

import json
import os
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import Select, WebDriverWait

URL = os.getenv("FINDER_TEST_URL", "http://127.0.0.1:8000").rstrip("/")
SIZES = [
    (1920, 1080),
    (1440, 900),
    (1366, 768),
    (1024, 768),
    (768, 1024),
    (430, 932),
    (390, 844),
    (375, 667),
    (320, 568),
]


reference = build_opener(HTTPCookieProcessor())


def admin_login(driver):
    password = os.getenv("FINDER_ADMIN_PASSWORD") or "admin"
    driver.get(URL + "/admin")
    driver.find_element(By.NAME, "username").send_keys("admin")
    driver.find_element(By.NAME, "password").send_keys(password, Keys.ENTER)
    WebDriverWait(driver, 30).until(lambda d: "/customer-segmentation" in d.current_url)
    payload = json.dumps({"username": "admin", "password": password}).encode()
    with reference.open(Request(URL + "/admin/login", data=payload,
                                headers={"Content-Type": "application/json"})) as response:
        assert json.load(response)["authenticated"]


def api(path: str, **params: object) -> dict | list:
    """Fetch the actual reference values rather than embedding sample scores."""
    query = "?" + urlencode(params) if params else ""
    with reference.open(URL + path + query, timeout=30) as response:
        return json.load(response)


class Browser:
    """Small helpers for waiting on the UI and using normal WebDriver clicks."""

    def __init__(self, driver: webdriver.Chrome) -> None:
        self.driver = driver
        self.wait = WebDriverWait(
            driver,
            8,
            poll_frequency=0.08,
            ignored_exceptions=(StaleElementReferenceException,),
        )

    def open(self, width: int, height: int) -> None:
        self.driver.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": width,
                "height": height,
                "deviceScaleFactor": 1,
                "mobile": False,
            },
        )
        self.driver.get(URL + "/")
        self.find("#catalog .name")
        self.find("#examples .example")
        self.find("#preview .tile")
        self.driver.execute_async_script(
            "const done = arguments[0]; document.fonts.ready.then(() => done(true))"
        )

    def find(self, selector: str) -> WebElement:
        def visible(driver: webdriver.Chrome) -> WebElement | None:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)
            return next((item for item in elements if item.is_displayed()), None)

        return self.wait.until(visible, f"Not visible: {selector}")

    def click(self, selector: str) -> None:
        button = self.find(selector)
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block:'center', behavior:'instant'})", button
        )
        button.click()

    def values(self, selector: str, attribute: str = "textContent") -> list[str]:
        return self.driver.execute_script(
            """
            return Array.from(document.querySelectorAll(arguments[0]),
              el => el.getAttribute(arguments[1]) ?? el[arguments[1]]);
        """,
            selector,
            attribute,
        )

    def expect_ids(self, selector: str, items: list[dict]) -> None:
        ids = [str(p["product_id"]) for p in items]
        self.wait.until(
            lambda _: self.values(selector, "data-detail") == ids,
            f"Expected {selector} to show {ids}",
        )

    def close_panel(self) -> None:
        self.click("#panel [data-action=close]")
        self.find("body:not(:has(#panel[open]))")

    def layout(self, extra: str = "") -> None:
        """Catch overflow in the document, modal and inner scrolling regions."""
        targets = "html, body, header, .toolbar, #catalog, #pages, #stats" + extra
        overflow = self.driver.execute_script(
            """
            const width = document.documentElement.clientWidth;
            return [...document.querySelectorAll(arguments[0])].flatMap(element => {
              const rect = element.getBoundingClientRect();
              if (!rect.width) return [];
              const outside = rect.left < -1 || rect.right > width + 1;
              if (!outside && element.scrollWidth <= element.clientWidth + 1) return [];
              return [[element.id || element.className || element.tagName,
                       rect.left, rect.right, element.clientWidth, element.scrollWidth]];
            });
        """,
            targets,
        )
        assert not overflow, (
            f"Horizontal overflow (left, right, client, scroll): {overflow}"
        )

    def check_errors(self) -> None:
        errors = [
            entry["message"]
            for entry in self.driver.get_log("browser")
            if entry["level"] == "SEVERE"
        ]
        assert not errors, errors


def results(page: Browser, source: int, count: int = 5) -> list[dict]:
    response = api(f"/products/{source}/similar", top_n=count)
    matches = response["recommendations"]
    page.expect_ids("#content .name", matches)
    assert page.find(".source h3").text == response["selected_product"]["product_name"]
    for index, row in enumerate(matches, 1):
        card = f"#content article:nth-child({index})"
        assert (
            f"{row['similarity_percentage']:.2f}%" in page.find(card + " .match").text
        )
        assert page.values(card + " .reasons li") == row["reasons"]
    return matches


def compare(page: Browser, first: int, second: int) -> None:
    data = api(f"/products/{first}/compare/{second}")
    page.find(".compare-table")
    assert page.values(".pickers select", "value") == [str(first), str(second)]
    assert (
        f"{data['similarity_percentage']:.2f}%" in page.find(".breakdown .match").text
    )
    assert page.values(".breakdown .points b") == [
        f"{value:.2f} pp" for value in data["contributions"].values()
    ]


def responsive(page: Browser, width: int, height: int) -> None:
    """Use an actual dialog, result, comparison, sidebar and chat at every size."""
    page.open(width, height)
    page.layout(", .card, #examples, #workflow")
    if width <= 1050:
        page.click("#menu")
        page.find("#nav [data-action=compare]")
        page.layout(", #nav")
        page.click("#menu")
    if width <= 700:
        page.click("#search-toggle")
        page.find("#nav-search input").send_keys("iph")
        page.find("#nav-search .suggestions button")
        page.layout(", #nav-search, #nav-search .suggestions")
        page.click("#search-toggle")
    page.click("[data-action=filters]")
    page.find("#drawer[open]")
    page.layout(", #drawer, #filters")
    page.click("#drawer [data-action=close]")

    page.click("#catalog .check")
    page.click("#catalog .card:nth-child(2) .check")
    page.layout(", #tray")
    page.click("#tray [data-action=reset]")
    page.click("#catalog .card-actions [data-detail]")
    page.find(".detail")
    page.layout(", #panel, #content, .detail")
    page.click(".detail [data-similar]")
    page.find("#content .compare-link")
    page.layout(", #panel, #content, .source, #content .card")
    page.click("#content .compare-link")
    page.find(".compare-table")
    page.layout(", #panel, #content, .compare-table, .breakdown")
    page.close_panel()

    page.click("#chat-toggle")
    page.find("#chat-text").send_keys("Show similar headphones", Keys.ENTER)
    page.find(".chat-card")
    page.layout(", #chat, #chat-log, .chat-card, #chat-form")
    page.click("[data-chat-close]")
    page.check_errors()
    print(f"PASS {width} x {height}", flush=True)


def catalog(page: Browser) -> None:
    page.open(1440, 900)
    assert len(page.values("#stats .stat")) == 4
    assert len(page.values("#workflow li")) == 8
    page.click("#theme")
    page.find("html[data-theme=dark]")
    page.driver.refresh()
    page.find("html[data-theme=dark] #catalog .card")
    page.click("#theme")
    page.find("html[data-theme=light]")

    for section in ("explore", "how", "home"):
        page.click(f'#nav a[href="#{section}"]')
        assert page.driver.current_url.endswith("#" + section)
    page.find("body").send_keys(Keys.CONTROL, "k")
    search = page.find("#nav-search input:focus")
    search.send_keys("headphon")
    page.find("#nav-search .suggestions button")
    search.send_keys(Keys.ARROW_DOWN)
    page.find("#nav-search .suggestions button:focus").send_keys(Keys.ENTER)
    page.find(".detail")
    page.driver.switch_to.active_element.send_keys(Keys.ESCAPE)
    page.find("body:not(:has(#panel[open]))")
    page.click("#applied [data-remove=search]")
    page.find("#hero-search input").send_keys("iph")
    page.click("#hero-search .suggestions button")
    assert "iPhone" in page.find(".detail h3").text
    page.close_panel()
    page.click("#hero-search button[type=submit]")
    page.expect_ids("#catalog .name", api("/products", search="iph")["products"])
    page.click("#applied [data-action=clear]")
    page.find("#nav-search input").send_keys("NoSuchProduct789", Keys.ENTER)
    page.find("#catalog .empty")
    page.click("#catalog [data-action=clear]")

    page.click("[data-view=list]")
    page.find("#catalog.list")
    page.click("[data-view=grid]")
    page.find("#catalog:not(.list)")
    page.find("#catalog .name")
    size = len(page.values("#catalog .name"))
    for sort in ("price_asc", "price_desc", "rating_desc", "name_asc", "featured"):
        Select(page.find("#sort")).select_by_value(sort)
        expected = api("/products", sort=sort, page_size=size)
        page.expect_ids("#catalog .name", expected["products"])
    page.click('#pages [aria-label="Next page"]')
    page.expect_ids(
        "#catalog .name", api("/products", page=2, page_size=size)["products"]
    )
    page.click('#pages [aria-label="Previous page"]')
    page.expect_ids("#catalog .name", api("/products", page_size=size)["products"])

    Select(page.find("#category")).select_by_value("Laptops")
    laptops = api("/products", category="Laptops", page_size=size)
    page.expect_ids("#catalog .name", laptops["products"])
    page.click("[data-action=filters]")
    filters = {"category": "Smartphones", "brand": "Samsung"}
    for name, value in filters.items():
        Select(page.find(f"#filters [name={name}]")).select_by_value(value)
    page.find("#filters [name=min_price]").send_keys("10000")
    maximum = page.find("#filters [name=max_price]")
    maximum.send_keys("5000")
    page.click("#filters .primary")
    page.find("#drawer[open] input:invalid")
    maximum.clear()
    maximum.send_keys("60000")
    page.click("#filters .primary")
    expected = api("/products", **filters, min_price=10000, max_price=60000)
    assert expected["total"] > 0
    page.expect_ids("#catalog .name", expected["products"])
    page.click("[data-action=filters]")
    page.click("#filters [data-action=clear]")
    page.expect_ids("#catalog .name", api("/products", page_size=size)["products"])
    page.check_errors()
    print(
        "PASS theme, search, empty state, view, sorting, pages and filters", flush=True
    )


def recommendations(page: Browser) -> None:
    showcase = api("/showcase")
    page.click("[data-action=demo]")
    assert page.find("#examples-popup")
    assert len(page.values("#examples-popup button")) == 3
    for index, product in enumerate(showcase["demos"]):
        source = product["product_id"]
        section = "#examples-popup" if index == 0 else "#examples"
        page.click(f'{section} [data-demo="{source}"]')
        results(page, source)
        page.close_panel()

    hero = showcase["hero"]["product_id"]
    page.click(".feature-photo")
    matches = results(page, hero)
    page.close_panel()
    page.click("#preview .tile-0")
    compare(page, hero, matches[0]["product_id"])
    page.close_panel()

    source = int(page.find("#catalog .name").get_attribute("data-detail"))
    page.click("#catalog .picture")
    page.find(".detail .specs")
    Select(page.find("#top-n")).select_by_value("3")
    page.click(".detail [data-similar]")
    for n in (3, 10, 15, 20, 5):
        if n != 3:
            Select(page.find("#top-n")).select_by_value(str(n))
        matches = results(page, source, n)
    other = matches[0]["product_id"]
    page.click("#content .compare-link")
    compare(page, source, other)
    page.click("#back")
    page.click("#content .name")
    assert page.find(".detail h3").text == matches[0]["product_name"]
    page.click("#back")
    page.click("#content [data-similar]")
    results(page, other)
    page.close_panel()
    page.click("#catalog [data-similar]")
    results(page, source)
    page.close_panel()
    page.check_errors()
    print(
        "PASS three demos, hero, detail, top N, ranking, reasons, compare and back",
        flush=True,
    )


def chatbot(page: Browser) -> None:
    page.click("#chat-toggle")
    page.click("[data-chat-prompt]")
    last = "#chat-log > .chat-bot:last-child"
    page.find(last + " .chat-prompts")
    assert page.values(last + " [data-chat-prompt]") == api("/categories")

    def ask(text: str) -> None:
        page.find("#chat-text").send_keys(text)
        page.click("#chat-send")
        page.find(last)

    ask("Show laptops under ₹60,000")
    laptops = api("/products", category="Laptops", max_price=59999.99)
    page.expect_ids(last + " .chat-detail", laptops["products"][:3])
    if laptops["total"] > 3:
        page.click(last + " [data-chat-page]")
        page.expect_ids(last + " .chat-detail", laptops["products"][3:6])
    ask("Find Samsung smartphones")
    phones = api("/products", category="Smartphones", brand="Samsung")
    page.expect_ids(last + " .chat-detail", phones["products"][:3])
    page.click(last + " .chat-detail")
    assert page.find(".detail h3").text == phones["products"][0]["product_name"]
    page.close_panel()
    ask("Find similar products to iPhone 15")
    choices = api("/products", search="iPhone 15")["products"]
    page.expect_ids(last + " .chat-detail", choices[:3])
    source = choices[0]["product_id"]
    page.click(last + " [data-chat-match]")
    matches = api(f"/products/{source}/similar", top_n=3)["recommendations"]
    page.expect_ids(last + " .chat-detail", matches)
    page.click(last + " [data-similar]")
    results(page, source)
    page.close_panel()

    ask("<strong>unknownxyz</strong>")
    assert not page.values(".chat-user strong")
    page.find(last + " .chat-prompts")
    page.click("[data-chat-hide]")
    page.click("#chat-toggle")
    page.find(".chat-user")
    page.click("[data-chat-clear]")
    assert not page.values(".chat-user")
    ask("Compare two selected products")
    page.find(".compare-table")
    page.close_panel()
    page.click("[data-chat-close]")
    page.check_errors()
    print(
        "PASS chat prompts, queries, selection, matches, comparison and controls",
        flush=True,
    )


def selections(page: Browser) -> None:
    a, b, c = [int(value) for value in page.values("#catalog .check", "data-pick")[:3]]
    page.click(f'[data-pick="{a}"]')
    page.click(f'[data-pick="{b}"]')
    page.click(f'[data-pick="{c}"]')
    assert page.values("#tray [data-pick-remove]", "data-pick-remove") == [
        str(a),
        str(b),
    ]
    page.click("#tray [data-action=compare]")
    compare(page, a, b)
    Select(page.find(".pickers label:last-child select")).select_by_value(str(c))
    compare(page, a, c)
    page.close_panel()
    chatbot(page)
    page.click(f'[data-pick-remove="{b}"]')
    page.click("#tray [data-action=reset]")
    page.click("#nav [data-action=compare]")
    Select(page.find(".pickers label:first-child select")).select_by_value(str(a))
    Select(page.find(".pickers label:last-child select")).select_by_value(str(b))
    compare(page, a, b)
    page.close_panel()
    page.check_errors()
    print("PASS comparison tray, dropdowns, selection limit and reset", flush=True)


def images(page: Browser) -> None:
    products = api("/products", page_size=200)["products"]
    failed = page.driver.execute_async_script(
        """
        const [paths, done] = arguments;
        Promise.all(paths.map(src => {
          const image = new Image();
          image.src = src;
          return image.decode().then(() => null, () => src);
        })).then(results => done(results.filter(Boolean)));
    """,
        [item["image_url"] for item in products],
    )
    assert not failed, failed
    # An invalid in-memory image exercises the fallback without a real 404.
    page.driver.execute_script("""
        document.querySelector('#catalog img').src = 'data:image/png;base64,AA==';
    """)
    fallback = page.find('#catalog img[src$="fallback.svg"]')
    page.wait.until(lambda _: fallback.get_property("naturalWidth") > 0)
    page.check_errors()
    print(f"PASS {len(products)} catalog images and broken-image fallback", flush=True)


def main() -> None:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    with webdriver.Chrome(options=options) as driver:
        # Honor the app's reduced-motion styles to avoid racing smooth scrolling.
        driver.execute_cdp_cmd(
            "Emulation.setEmulatedMedia",
            {
                "features": [{"name": "prefers-reduced-motion", "value": "reduce"}],
            },
        )
        page = Browser(driver)
        catalog(page)
        recommendations(page)
        selections(page)
        images(page)
        for width, height in SIZES:
            responsive(page, width, height)
    print("All browser checks passed. No severe console errors.")


if __name__ == "__main__":
    main()
