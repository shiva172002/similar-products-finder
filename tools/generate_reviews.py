"""Reproducible original synthetic English reviews linked to completed purchases."""

import random
from datetime import timedelta

import pandas as pd

from backend.config import DATA_PATH, REFERENCE_DATE, TRANSACTIONS_PATH
from backend.services.review_text import DATA, LABELS, SEED, clean

FEATURES = {
    "Smartphones": "camera quality|battery life|display|gaming performance|charging speed",
    "Smartwatches": "battery backup|strap comfort|display|step tracking|heart rate sensor",
    "Laptops": "keyboard|display|battery backup|speakers|performance|trackpad",
    "Cameras": "photo quality|battery life|focus speed|lens|image detail",
    "Shoes": "fit|sole|heel support|comfort|grip|stitching",
    "Headphones": "sound quality|bass|comfort|microphone|noise isolation",
    "Gaming Accessories": "response time|design|grip|performance|build quality",
    "Home Appliances": "power use|finish|design|performance|durability",
}
WORDS = [
    "terrible|awful|completely useless|horrible|unacceptable|the worst|a disaster|broken|really bad",
    "poor|disappointing|bad|below average|not good|unreliable|a letdown|quite weak|frustrating",
    "average|okay|ordinary|fine|nothing special|as expected|acceptable|neither good nor bad|just decent",
    "good|pretty nice|reliable|better than expected|really good|not bad|quite impressive|very good|solid",
    "excellent|fantastic|perfect|outstanding|amazing|superb|absolutely brilliant|beautiful|exceptional",
]
ENDS = [
    "I hate it|Asked for a refund|Never again|Worst purchase ever|It stopped working within days|Support was unhelpful|Completely disappointed 😡",
    "I am disappointed|I cannot recommend it|I expected better|Wouldn't buy it again|It barely meets my needs|Not worth the price 👎",
    "It does the job|Works as described|I have mixed feelings|Nothing impressive|It works as expected|Some room for improvement",
    "Happy with my purchase|Worth the money|I like it|Would buy again|Good value for money|I am pleased 👍",
    "Highly recommended|I absolutely love it|Definitely worth every rupee|Best purchase ever|Love this product 😍|Exceeded my expectations",
]
# Each complete sentence frame belongs to one split only. Vocabulary overlaps intentionally.
FRAMES = [
    "The {a} is {x}, {join} the {b} is {y}. {end}",
    "{end}. I found the {a} {x} and the {b} {y}",
    "My take on the {brand} purchase: {x} {a}, {y} {b}. {end}",
    "After {days} days I think the {a} is {x}. {end}",
    "{x} {a}! As for the {b}, it is {y}. {end}",
    "I ordered this for {who}. The {a} was {x}. {end}",
    "First impression: {x} {a}. After more use the {b} seems {y}",
    "Is it worth the price? {end}. The {a} seems {x}",
    "I rarely post reviews. {end}. {x} {a} and {y} {b}",
    "With daily use the {a} feels {x}, {join} I find the {b} {y}",
    "{brand} got the {a} {x} this time. {end}",
    "For {who} this was a gift. {end}. The {b} was {y}, {join} the {a} was {x}",
    "Compared with my old one this has {x} {a}. {end}",
    "{x} {a}. {end}",
    "Writing after {days} days of use. {end}. My experience with the {a} was {x}",
    "Quick update from {who}: {a} seems {x}, {join} {b} seems {y}",
    "What stands out is the {a}. It is {x}. {end}",
    "I chose {brand} for the {a} and it is {x}. {end}",
    "So far I would describe the {a} as {x} and the {b} as {y}. {end}",
    "{end}. After {days} days my verdict on the {a} is {x}",
]


def generate():
    rng = random.Random(SEED)
    pick = lambda s: rng.choice(s.split("|"))
    products = pd.read_csv(DATA_PATH).set_index("product_id")
    orders = pd.read_csv(TRANSACTIONS_PATH)
    orders = orders[orders.order_status == "Completed"].drop_duplicates(
        ["customer_id", "product_id"]
    )
    seen, rows = set(), []
    for i, order in enumerate(orders.sample(6000, random_state=SEED).itertuples()):
        p = products.loc[order.product_id]
        bias = (order.product_id % 7) - 3
        stars = rng.choices(
            range(1, 6), [13 - 2 * bias, 16 - bias, 18, 26 + bias, 27 + 2 * bias]
        )[0]
        frame = i % len(FRAMES)
        age = (REFERENCE_DATE - pd.Timestamp(order.order_date).date()).days
        days = rng.randint(min(1, age), min(45, age))
        features = FEATURES.get(
            p.category, "fabric|fit|colour|comfort|stitching|design"
        )
        for attempt in range(500):
            a, b = rng.sample(
                (features + "|packaging|delivery|customer support|quality|price").split(
                    "|"
                ),
                2,
            )
            other = rng.choice(range(1, 6)) if rng.random() < 0.4 else stars
            end = pick(ENDS[stars - 1])
            if (
                a in ("fit", "fabric", "sole", "colour", "stitching", "comfort")
                and "working" in end
            ):
                end = "Very disappointed"
            text = FRAMES[frame].format(
                a=a,
                b=b,
                x=pick(WORDS[stars - 1]),
                y=pick(WORDS[other - 1]),
                join="but" if abs(other - stars) > 1 else "and",
                brand=p.brand,
                days=days,
                who=pick(
                    "my sister|my son|my wife|my husband|my parents|my friend|my brother"
                ),
                end=end,
            )
            normalized = clean(text)
            if normalized not in seen:
                seen.add(normalized)
                break
        else:
            raise RuntimeError("Review variation exhausted")
        text = text[0].upper() + text[1:] + rng.choice([".", ".", "!", "...", "!!", ""])
        if rng.random() < 0.09:
            text = text.upper()
        if rng.random() < 0.12:
            text = (
                text.replace("good", "goood")
                .replace("quality", "quailty")
                .replace("excellent", "excelent")
                .replace("delivery", "delivry")
            )
        rows.append(
            {
                "review_id": f"REV{i + 1:05}",
                "customer_id": order.customer_id,
                "product_id": order.product_id,
                "product_name": p.product_name,
                "category": p.category,
                "brand": p.brand,
                "review_title": a.capitalize(),
                "review_text": text,
                "actual_rating": stars,
                "sentiment_label": LABELS[[0, 0, 1, 2, 2][stars - 1]],
                "review_date": REFERENCE_DATE - timedelta(days=age - days),
                "verified_purchase": True,
                "helpful_votes": int(rng.expovariate(0.32)),
                "template_id": frame,
            }
        )
    df = pd.DataFrame(rows)
    df.to_csv(DATA, index=False)
    print(df.groupby("actual_rating").size(), df.product_id.nunique())


if __name__ == "__main__":
    generate()
