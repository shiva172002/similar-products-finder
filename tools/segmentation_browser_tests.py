"""Check Customer Segmentation against the live synthetic data and fitted model.

Start the existing FastAPI application, install Selenium, and run
python tools/segmentation_browser_tests.py from the project root. This script
requests one real analytics refresh and downloads a CSV to a temporary folder.
"""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from browser_tests import SIZES, URL, Browser, admin_login, api
from selenium import webdriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select, WebDriverWait


class Dashboard(Browser):
    """Reuse the storefront's WebDriver helpers and add analytics views."""

    def show(self, tab: str) -> None:
        self.click(f'.subnav a[href="#{tab}"]')
        self.wait.until(lambda driver: driver.current_url.endswith(f"#{tab}"))

    def ask(self, question: str) -> str:
        count = len(self.values("#chat-log .chat-bot"))
        self.find("#chat-text").send_keys(question, Keys.ENTER)
        self.wait.until(lambda _: len(self.values("#chat-log .chat-bot")) > count)
        return self.values("#chat-log .chat-bot")[-1].lower()

    def chart(self, canvas: str) -> list[list]:
        """Read actual Chart.js series and verify the canvas has screen space."""
        self.find(f"canvas#{canvas}")
        return self.wait.until(
            lambda driver: driver.execute_script(
                """
                const graph = window.Chart?.getChart(arguments[0]);
                if (!graph || !graph.width || !graph.height) return null;
                return graph.data.datasets.map(dataset => dataset.data);
                """,
                canvas,
            ),
            f"Chart {canvas} failed to render",
        )

    def check_view(self) -> None:
        self.layout(", .topbar, .dash-title, #workspace, .box, .plot, .data-table")

    def expect_customers(self, **filters: str | int) -> None:
        expected = api("/customers", page_size=self.page_size, **filters)["customers"]
        ids = [person["customer_id"] for person in expected]
        self.wait.until(
            lambda _: self.values("#people td:first-child small") == ids,
            f"Expected {ids} with {filters}",
        )

    def expect_orders(self, data: dict) -> None:
        ids = [line["order_id"] for line in data["transactions"]]
        self.wait.until(lambda _: self.values("#orders td:first-child") == ids)

    def click_slice(self, canvas: str) -> None:
        """Click the centre of the first rendered slice or bar in the browser."""
        graph = self.find(f"canvas#{canvas}")
        x, y = self.driver.execute_script(
            """
            const canvas = arguments[0];
            canvas.scrollIntoView({block:"center",behavior:"instant"});
            const point = Chart.getChart(canvas).getDatasetMeta(0).data[0].getCenterPoint();
            return [point.x - canvas.clientWidth / 2, point.y - canvas.clientHeight / 2];
            """,
            graph,
        )
        ActionChains(self.driver).move_to_element_with_offset(
            graph, int(x), int(y)
        ).click().perform()


def overview(page: Dashboard, summary: dict) -> None:
    """Revenue, customer counts and drill-down links all use the active model."""
    groups = summary["segments"]
    assert len(page.values(".kpi")) == 8
    assert len(page.values(".legend-row")) == summary["total_segments"]
    for canvas, measure in (
        ("distribution", "customer_count"),
        ("revenue", "total_revenue"),
    ):
        series = page.chart(canvas)
        assert sorted(series[0]) == sorted(group[measure] for group in groups)
    page.click("#theme")
    page.find("html[data-theme=dark]")
    page.chart("distribution")
    page.click("#theme")
    page.find("html[data-theme=light]")
    segment = page.find(".legend-row").get_attribute("data-segment")
    page.click(".legend-row")
    page.find("#people td")
    page.page_size = len(page.values("#people tbody tr"))
    assert page.page_size > 0
    page.expect_customers(segment=segment)
    for canvas in ("distribution", "revenue"):
        page.show("overview")
        page.chart(canvas)
        page.click_slice(canvas)
        page.expect_customers(segment=segment)
    print(
        "PASS dashboard KPIs, segment counts, revenue, theme and drill-down", flush=True
    )


def explorer(page: Dashboard, downloads: Path, summary: dict) -> None:
    """Check the actual list and full filtered export, including non-visible pages."""
    segment = page.find('[name="segment"]').get_attribute("value")
    expected = api(f"/segments/{segment}/customers", page_size=200)
    exported = expected["customers"]
    for number in range(2, expected["pages"] + 1):
        exported.extend(
            api("/customers", page=number, page_size=200, segment=segment)["customers"]
        )
    page.click("#export")
    page.wait.until(lambda _: list(downloads.glob("*.csv")), "No CSV downloaded")
    path = next(downloads.glob("*.csv"))
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["Customer ID"] for row in rows] == [c["customer_id"] for c in exported]
    assert "email" not in {column.lower() for column in rows[0]}

    page.click('[data-task="clear"]')
    page.expect_customers()
    page.click('[data-people="2"]')
    page.expect_customers(page=2)
    page.click('[data-people="1"]')
    page.expect_customers(page=1)
    for sort in ("monetary_desc", "frequency_asc", "recency_desc", "customer_id_asc"):
        Select(page.find('[name="sort"]')).select_by_value(sort)
        page.expect_customers(sort=sort)

    person = summary["demos"][0]
    for text in (person["customer_id"], person["customer_name"], "NoSuchCustomerXYZ"):
        field = page.find('#customer-filters [name="search"]')
        field.send_keys(Keys.CONTROL, "a", Keys.NULL, text)
        if text == "NoSuchCustomerXYZ":
            page.find('#people [data-task="clear"]')
        else:
            page.expect_customers(search=text)
    page.click('#people [data-task="clear"]')
    page.expect_customers()
    limits = {
        "min_spending": 5000,
        "max_spending": 250000,
        "min_frequency": 2,
        "max_frequency": 18,
        "min_recency": 60,
        "max_recency": 330,
    }
    page.click('[data-task="ranges"]')
    for name, value in limits.items():
        page.find(f'#ranges [name="{name}"]').send_keys(str(value))
    page.click("#ranges .primary")
    page.expect_customers(**limits)
    page.find("#people td")

    page.click('[data-task="clear"]')
    Select(page.find('[name="segment"]')).select_by_value("no-history")
    page.expect_customers(segment="no-history")
    page.click("#people .text-link")
    assert "No Purchase History" in page.find(".profile .segment-badge").text
    assert not page.values(".indicator")
    assert not page.values("#monthly")
    page.check_errors()
    print(
        "PASS ID/name search, ranges, sorting, paging, filtered CSV and no history",
        flush=True,
    )


def demo_profiles(page: Dashboard, summary: dict) -> None:
    """Compare every demo, its RFM indicators and its activity series with the API."""
    for person in summary["demos"]:
        customer = person["customer_id"]
        detail = api(f"/customers/{customer}/segment")
        page.show("demo")
        page.click(f'.demo-profile[href="#customer/{customer}"]')
        assert page.find(".profile h2").text == detail["customer_name"]
        scores = person["rfm_scores"]
        assert scores["rfm_code"] in page.find("#workspace").text
        assert f"{scores['total_score']}/15" in page.find("#workspace").text
        assert page.values(".indicator b") == [
            f"{scores[metric + '_score']}/5"
            for metric in ("recency", "frequency", "monetary")
        ]
        monthly = page.chart("monthly")
        for metric in ("frequency", "monetary"):
            assert [month[metric] for month in detail["monthly_history"]] in monthly
        orders = api(f"/customers/{customer}/transactions", page_size=8)
        page.expect_orders(orders)
        assert page.values("#orders [data-similar]", "data-similar") == [
            str(row["product_id"])
            for row in orders["transactions"]
            if row["qualifying"]
        ]
        if orders["pages"] > 1:
            page.click('[data-orders="2"]')
            expected = api(f"/customers/{customer}/transactions", page_size=8, page=2)
            page.expect_orders(expected)
            page.click('[data-orders="1"]')
            page.expect_orders(orders)

    product_id = page.find("#orders [data-similar]").get_attribute("data-similar")
    matches = api(f"/products/{product_id}/similar")["recommendations"]
    page.click("#orders [data-similar]")
    page.find("#panel.results .card")
    page.expect_ids("#panel.results .name", matches)
    assert page.values("#panel.results .match") and all(
        f"{row['similarity_percentage']:.2f}%" in text
        for row, text in zip(matches, page.values("#panel.results .match"), strict=True)
    )
    page.click("#panel [data-close]")
    print(
        "PASS representative profiles, RFM scores, order histories and product matches",
        flush=True,
    )


def insights(page: Dashboard, summary: dict) -> None:
    page.show("segments")
    for pair in ("recency,frequency", "frequency,monetary", "recency,monetary"):
        Select(page.find("#axes")).select_by_value(pair)
        datasets = page.chart("scatter")
        assert sum(len(series) for series in datasets) == (
            summary["classified_customers"] + summary["total_segments"]
        )
        x, y = pair.split(",")
        for series in datasets:
            for point in series:
                assert point["x"] == point[x] and point["y"] == point[y]
    page.click("[data-toggle]")
    page.find('[data-toggle][aria-pressed="false"]')
    page.click('[data-toggle][aria-pressed="false"]')

    page.show("rfm")
    data = api("/segments/analytics")
    for metric, bins in data["distributions"].items():
        assert page.chart(metric)[0] == [item["count"] for item in bins]
    metrics = api("/segments/model-metrics")
    assert len(page.values(".data-table tbody tr")) == len(metrics["samples"])
    page.show("ml")
    page.find(".model-values")
    assert int(page.values(".model-values b")[0]) == metrics["selected_k"]
    for canvas, field in (("elbow", "inertia"), ("silhouette", "silhouette_score")):
        assert page.chart(canvas)[0] == [
            item[field] for item in metrics["elbow_results"]
        ]
    assert len(page.values(".data-table tbody tr")) == metrics["selected_k"]
    assert len(page.values(".steps details")) == 11
    page.click(".steps details:last-child summary")
    page.find(".steps details:last-child[open] p")
    print(
        "PASS three projections, visibility, distributions, model metrics and workflow",
        flush=True,
    )


def assistant(page: Dashboard, summary: dict) -> None:
    page.click("#chat-toggle")
    ask = page.ask
    person = summary["demos"][0]
    customer = person["customer_id"]
    groups = {group["segment_id"]: group for group in summary["segments"]}
    assert "high-value" in ask("Show high-value customers")
    assert "at-risk" in ask("Show at-risk customers")
    loyal = ask("How many loyal customers do we have?")
    assert str(groups["loyal"]["customer_count"]) in loyal
    assert person["customer_name"].lower() in ask(f"Show customer {customer}")
    assert person["rfm_scores"]["rfm_code"] in ask(
        f"What is the RFM score of {customer}?"
    )
    highest = max(groups.values(), key=lambda segment: segment["total_revenue"])
    assert highest["segment_id"] in ask(
        "Which customer segment generates the most revenue?"
    )
    assert "90" in ask("Show customers who have not purchased in 90 days")
    assert "cluster" in ask("Explain K-Means clustering")
    assert "days" in ask("What does recency mean?")
    assert "at-risk" in ask("Which customers need re-engagement?")
    page.click("[data-chat-close]")
    page.check_errors()
    print(
        "PASS analytics assistant questions with live segment and profile values",
        flush=True,
    )


def responsive(page: Dashboard, width: int, height: int) -> None:
    page.driver.execute_cdp_cmd(
        "Emulation.setDeviceMetricsOverride",
        {
            "width": width,
            "height": height,
            "deviceScaleFactor": 1,
            "mobile": False,
        },
    )
    page.driver.get(URL + "/customer-segmentation")
    page.chart("distribution")
    page.check_view()
    for tab, target in (
        ("explorer", "#people td"),
        ("segments", "#scatter"),
        ("rfm", "#monetary"),
        ("ml", "#elbow"),
        ("demo", ".demo-profile"),
    ):
        page.show(tab)
        page.find(target)
        page.check_view()
    page.click(".demo-profile")
    page.find("#orders td")
    page.check_view()
    page.click("#orders [data-similar]")
    page.find("#panel.results .card")
    page.layout(", #panel, #content, #content .card")
    page.click("#panel [data-close]")
    page.click("#chat-toggle")
    assert "high-value" in page.ask("Show high-value customers")
    page.layout(", #chat, #chat-log, #chat-form")
    page.click("[data-chat-close]")
    page.check_errors()
    print(f"PASS analytics at {width} × {height}", flush=True)


def storefront_privacy(page: Dashboard, example: dict) -> None:
    """Product chat should never fetch customer details or expose their values."""
    page.driver.get(URL + "/")
    page.find("#catalog .name")
    page.click("#chat-toggle")
    result = page.ask(f"Show customer {example['customer_id']}")
    assert example["customer_name"].lower() not in result
    assert not page.driver.execute_script(
        """
        return performance.getEntriesByType("resource").some(entry => {
            const path = new URL(entry.name).pathname;
            return path.startsWith("/customers") || path.startsWith("/segments");
        });
        """
    )
    page.click("[data-chat-close]")
    print("PASS storefront chat stays separate from customer analytics", flush=True)


def main() -> None:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,1000")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    with TemporaryDirectory() as folder:
        options.add_experimental_option("prefs", {"download.default_directory": folder})
        with webdriver.Chrome(options=options) as driver:
            driver.execute_cdp_cmd(
                "Emulation.setEmulatedMedia",
                {
                    "features": [{"name": "prefers-reduced-motion", "value": "reduce"}],
                },
            )
            admin_login(driver)
            health = api("/health", include_segmentation=True)
            assert health["engine_status"] == "ready"
            assert health["segmentation"]["clustering_status"] == "ready"
            summary = api("/segments/summary")
            page = Dashboard(driver)
            storefront_privacy(page, summary["demos"][0])
            page.click("#admin-link")
            page.chart("distribution")
            page.click("#refresh")
            WebDriverWait(driver, 30).until(
                lambda _: (
                    api("/segments/summary")["last_updated"] != summary["last_updated"]
                )
            )
            page.find("#refresh:enabled")
            page.chart("distribution")
            overview(page, summary)
            explorer(page, Path(folder), summary)
            demo_profiles(page, summary)
            insights(page, summary)
            assistant(page, summary)
            for width, height in SIZES:
                responsive(page, width, height)
    print("All analytics browser checks passed. No severe console errors.")


if __name__ == "__main__":
    main()
