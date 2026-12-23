"""Regression, leakage and end-to-end review checks with the actual saved model."""

import re

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.config import FRONTEND_DIR, TRANSACTIONS_PATH
from backend.main import create_app
from backend.services.review_intelligence import ReviewService
from backend.services.review_model import predict, read, restore
from backend.services.review_text import LIMIT, clean, load
from backend.tests.admin_client import sign_in
from backend.training.evaluate_review_model import evaluate

SAMPLES = [
    "The camera quality is absolutely amazing. The battery easily lasts an entire day, and the performance is excellent. Definitely worth the money.",
    "The laptop is fast and lightweight. The display is good, although the speakers could have been better.",
    "The product works as described. Nothing particularly impressive, but it does the job.",
    "The battery drains very quickly, and the phone becomes hot after a few minutes of usage. Disappointed with the purchase.",
    "Worst product I have ever purchased. It stopped working within two days, and customer support was completely unhelpful.",
    "The camera and display are excellent, but the battery life is terrible. The phone also heats up while gaming. Overall, I have mixed feelings about this purchase.",
    "I expected this product to be bad, but it is actually really good.",
    "Great job! The headphones stopped working after just one day.",
    "Not goood!!! Poor quailty...",
    "Good camera",
    "Bad battery " * 160,
]


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:
        for path in [
            "/reviews",
            "/reviews/feedback-risk",
            "/reviews/model-metrics",
            "/reviews/customer/CUST0525",
            "/health?include_reviews=true",
        ]:
            assert c.get(path).status_code == 401
        assert c.get("/review-analysis").url.path == "/admin/login"
        assert (
            c.post("/reviews/analyze", json={"review_text": "Good sound"}).status_code
            == 401
        )
        public = c.get("/products/1/review-summary").json()
        assert public["total_reviews"] and "customer_id" not in str(public)
        sign_in(c)
        yield c


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("  NOT  Good!!!   ", "not good"),
        ("<b>bad</b><script>evil</script>", "bad"),
        ("www.example.com nice a@example.com", "nice"),
        ("can't isn't wasn't wouldn't don't", "cannot is not was not would not do not"),
        ("👍😡", "good angry"),
        ("ＮＥＶＥＲ barely hardly no", "never barely hardly no"),
        (None, ""),
    ],
)
def test_clean(raw, expected):
    assert clean(raw) == expected


def test_split_and_source(tmp_path):
    data, audit = load()
    assert len(data) == 6000 and audit["duplicates"] == 0
    assert data.groupby("template_id").split.nunique().max() == 1
    assert data.cleaned_review.is_unique and data.review_id.is_unique
    # Audit character overlap only after splitting. These features never enter training.
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    matrix = TfidfVectorizer(analyzer="char", ngram_range=(4, 4)).fit_transform(
        data.cleaned_review
    )
    for a, b in [("test", "train"), ("test", "validation"), ("validation", "train")]:
        left, right = [(data.split == s).to_numpy() for s in (a, b)]
        assert cosine_similarity(matrix[left], matrix[right]).max() < 0.90
    train = data[data.split == "train"]
    words = set(" ".join(train.cleaned_review).split())
    vocab = read("vocabulary")
    assert {w for w in vocab[2:] if " " not in w} == words
    demo = re.findall(
        r'^  \["\w+","([^"]+)"',
        (FRONTEND_DIR / "js/review-api.js").read_text(encoding="utf8"),
        re.MULTILINE,
    )
    assert len(demo) == 6
    assert not set(map(clean, demo + SAMPLES)).intersection(data.cleaned_review)
    orders = pd.read_csv(TRANSACTIONS_PATH).query("order_status=='Completed'")
    joined = data.merge(orders, on=["customer_id", "product_id"])
    assert joined[joined.order_date <= joined.review_date].review_id.nunique() == len(
        data
    )
    file = tmp_path / "bad.csv"
    subset = pd.concat([data.head(3), data.head(1)], ignore_index=True)
    subset.loc[1, "review_text"] = None
    subset.loc[2, "actual_rating"] = 9
    subset.to_csv(file, index=False)
    assert len(load(file)[0]) == 1


def test_restored_model(client, tmp_path):
    model, vec, _meta = restore()
    ids = vec(["good unknownxyz", "battery " * 200]).numpy()
    assert (
        ids.shape == (2, LIMIT) and ids[0, 1] == 1 and ids[0, 3] == 0 and ids[1, -1] > 1
    )
    assert ids[0, 0] == read("vocabulary").index("good")
    path = tmp_path / "copy.keras"
    model.save(path)
    from backend.services.churn_model import tensorflow

    copy = tensorflow().keras.models.load_model(path, compile=False)
    for k, p in predict(model, ids).items():
        np.testing.assert_allclose(p, predict(copy, ids)[k], atol=1e-6)
    test = load()[0].query("split=='test'")
    report = evaluate(test, predict(model, vec(test.cleaned_review.tolist())))
    saved = read("metrics")["comparison"]["Embedding"]
    for key in ["rating", "sentiment"]:
        assert report[key]["matrix"] == saved[key]["matrix"]


@pytest.mark.parametrize("text", SAMPLES)
def test_predictions(client, text):
    response = client.post("/reviews/analyze", json={"review_text": text})
    assert response.status_code == 200, response.text
    r = response.json()
    print(r["sentiment"], r["confidence"], r["predicted_rating"])
    for key, n in [("rating", 5), ("sentiment", 3)]:
        p = list(r[key + "_probabilities"].values())
        assert (
            len(p) == n and min(p) >= 0 and max(p) <= 1 and sum(p) == pytest.approx(1)
        )
    assert 1 <= r["predicted_rating"] <= 5 and len(r["sequence"]) == LIMIT
    assert r["embedding_preview"] and "contributions" in r


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "x",
        "12345",
        "未知词汇",
        "😞",
        "xyzzy wxyz",
        "a" * 3001,
        "<script>bad</script>",
    ],
)
def test_invalid(client, text):
    assert (
        client.post("/reviews/analyze", json={"review_text": text}).status_code == 422
    )


def test_no_label_leakage(client):
    row = {"review_text": "Excellent quality"}
    for key, value in [
        ("actual_rating", 1),
        ("sentiment_label", "Negative"),
        ("product_id", 99999),
        ("customer_id", "CUST9999"),
    ]:
        assert (
            client.post("/reviews/analyze", json={**row, key: value}).status_code == 422
        )
    outputs = []
    for rating in (1, 5):
        response = client.post(
            "/reviews/batch-summary",
            json={"reviews": [dict(row, actual_rating=rating), row]},
        )
        data = response.json()
        assert data["total_reviews"] == 1 and len(data["errors"]) == 1
        outputs.append(data["reviews"][0]["rating_probabilities"])
    assert outputs[0] == outputs[1]


def test_csv(client):
    url = "/reviews/upload"
    csv = b"review_text,actual_rating\nGood sound,4\nBad design,8\n,2"
    response = client.post(url, files={"file": ("sample.csv", csv, "text/csv")})
    assert response.status_code == 200, response.text
    assert len(response.json()["errors"]) == 2
    headers = {"Content-Type": "text/csv"}
    assert (
        client.post(url + "?preview=true", headers=headers, content=csv).json()["count"]
        == 3
    )
    for bad in [
        b"",
        b"wrong\nvalue",
        b"review_text\n" + bytes([255]),
        b"review_text\n",
        b"a" * 524289,
        b"review_text\n" + b"ok\n" * 101,
    ]:
        assert client.post(url, headers=headers, content=bad).status_code in (413, 422)


def test_dashboard(client):
    summary = client.get("/reviews/summary").json()
    assert sum(summary["sentiment_distribution"].values()) == 6000
    assert sum(r["count"] for r in summary["monthly"]) == 6000
    assert (
        client.get("/reviews/analytics?start=2030-01-01").json()["total_reviews"] == 0
    )
    assert (
        client.get("/reviews/model-metrics").json()["metadata"]["splits"]["test"][
            "total"
        ]
        == 900
    )
    assert client.get("/reviews/product/1").json()["recent"]
    assert client.get("/reviews/customer/CUST0525").json()["segment"]
    assert client.get("/reviews/feedback-risk").json()["churn_available"]
    rows = client.get("/reviews?sentiment=Negative&sort=lowest&page_size=2").json()[
        "reviews"
    ]
    assert len(rows) == 2 and rows[0]["sentiment"] == "Negative"
    assert client.get("/reviews/" + rows[0]["review_id"]).json()["contributions"]
    assert client.get("/reviews/unknown").status_code == 404
    assert client.get("/health?include_reviews=true").json()["reviews"]["model_loaded"]


def test_missing_model(tmp_path):
    with TestClient(create_app()) as c:
        sign_in(c)
        c.app.state.reviews = ReviewService(tmp_path)
        assert c.get("/reviews/summary").status_code == 503
        assert (
            c.get("/health?include_reviews=true").json()["reviews"]["status"]
            == "unavailable"
        )
        assert c.get("/products/1/similar").status_code == 200
