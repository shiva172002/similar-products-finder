"""Regenerate the two demonstration CSVs using only fictitious identities.

Run from the project root using python tools/generate_customers.py.
The generator never reads model predictions or writes customer labels.
"""

import csv
from datetime import date, timedelta
from pathlib import Path
from random import Random

DATA = Path(__file__).resolve().parents[1] / "backend" / "data"
SNAPSHOT = date(2026, 12, 17)
WINDOW_DAYS = 730
CUSTOMER_COUNT = 1248
SEED = 42

FIRST_NAMES = [
    "Aarav",
    "Aditi",
    "Aditya",
    "Aisha",
    "Akash",
    "Akshara",
    "Alisha",
    "Aman",
    "Ananya",
    "Aniket",
    "Anita",
    "Anjali",
    "Arjun",
    "Arpita",
    "Arvind",
    "Ashwin",
    "Bhavana",
    "Charan",
    "Chitra",
    "Deepak",
    "Dev",
    "Diya",
    "Farah",
    "Gaurav",
    "Gayatri",
    "Harish",
    "Isha",
    "Kabir",
    "Karthik",
    "Kavita",
    "Kiran",
    "Lakshmi",
    "Leela",
    "Madhav",
    "Manish",
    "Meera",
    "Mira",
    "Mohan",
    "Nandini",
    "Naveen",
    "Neha",
    "Nidhi",
    "Nisha",
    "Pooja",
    "Priya",
    "Rahul",
    "Raj",
    "Rani",
    "Rekha",
    "Riya",
    "Rohan",
    "Rohit",
    "Sakshi",
    "Sameer",
    "Sanya",
    "Sara",
    "Shruti",
    "Sid",
    "Simran",
    "Sneha",
    "Sonia",
    "Sumit",
    "Tara",
    "Varun",
    "Vikram",
    "Vinay",
    "Zoya",
]
LAST_NAMES = [
    "Agarwal",
    "Ali",
    "Arora",
    "Banerjee",
    "Bose",
    "Chandra",
    "Chawla",
    "Das",
    "Desai",
    "Dutta",
    "Gupta",
    "Iyer",
    "Jain",
    "Joshi",
    "Kapoor",
    "Kaur",
    "Khan",
    "Kumar",
    "Menon",
    "Mehta",
    "Mishra",
    "Nair",
    "Patil",
    "Patel",
    "Pillai",
    "Rao",
    "Reddy",
    "Roy",
    "Shah",
    "Sharma",
    "Singh",
    "Sinha",
    "Thomas",
    "Verma",
    "Yadav",
]
LOCATIONS = [
    ("Delhi", "Delhi"),
    ("Mumbai", "Maharashtra"),
    ("Bengaluru", "Karnataka"),
    ("Chennai", "Tamil Nadu"),
    ("Hyderabad", "Telangana"),
    ("Kolkata", "West Bengal"),
    ("Pune", "Maharashtra"),
    ("Ahmedabad", "Gujarat"),
    ("Jaipur", "Rajasthan"),
    ("Kochi", "Kerala"),
    ("Lucknow", "Uttar Pradesh"),
    ("Indore", "Madhya Pradesh"),
    ("Mysuru", "Karnataka"),
    ("Surat", "Gujarat"),
    ("Chandigarh", "Chandigarh"),
    ("Bhubaneswar", "Odisha"),
    ("Nagpur", "Maharashtra"),
    ("Patna", "Bihar"),
]
PAYMENTS = ["UPI", "Credit card", "Debit card", "Net banking", "Cash on delivery"]


def order_schedule(rng: Random) -> tuple[int, list[int], float]:
    """Sample account histories in days before the snapshot, then a price preference.

    A shorter reorder interval tends to produce many more purchases. Some
    customers stopped shopping months ago, and some registered only recently.
    Payment status, refunds and amounts are sampled independently afterwards.
    """
    tenure = rng.randint(370, WINDOW_DAYS)
    cadence = rng.random()
    if cadence < 0.04:
        return rng.randint(3, WINDOW_DAYS), [], 1.0
    if cadence < 0.19:
        # A newly opened account, possibly with a second order.
        tenure = rng.randint(6, 44)
        dates = rng.sample(range(min(tenure, 24)), rng.choice([1, 1, 1, 2]))
        return tenure, dates, rng.uniform(0.8, 1.6)
    if cadence < 0.34:
        dates = rng.sample(range(220, tenure), rng.choice([1, 1, 2, 2, 3]))
        return tenure, dates, rng.uniform(1.0, 1.9)
    if cadence < 0.47:
        gap, count = rng.randint(125, 305), rng.randint(8, 17)
        budget = rng.uniform(0.7, 1.25)
        tenure = rng.randint(max(420, gap + 200), WINDOW_DAYS)
    elif cadence < 0.64:
        gap, count = rng.randint(13, 60), rng.randint(4, 8)
        budget = rng.uniform(1.1, 1.8)
        tenure = rng.randint(105, 320)
    elif cadence < 0.86:
        gap, count = rng.randint(12, 50), rng.randint(11, 18)
        budget = rng.uniform(1.1, 1.6)
    else:
        gap, count = rng.randint(1, 16), rng.randint(21, 30)
        budget = rng.uniform(0.2, 0.6)
        tenure = rng.randint(510, WINDOW_DAYS)
    earlier = rng.sample(range(gap + 1, tenure), count - 1)
    return tenure, [gap, *earlier], budget


def generate() -> None:
    """Create the same two files on every run with this seed and catalog."""
    rng = Random(SEED)
    names = rng.sample(
        [f"{a} {b}" for a in FIRST_NAMES for b in LAST_NAMES], CUSTOMER_COUNT
    )
    with (DATA / "products.csv").open(encoding="utf-8-sig") as stream:
        products = [
            (row["product_id"], int(row["price"])) for row in csv.DictReader(stream)
        ]

    customers = []
    orders = []
    for index, name in enumerate(names, 1):
        customer_id = f"CUST{index:04d}"
        tenure, dates, preference = order_schedule(rng)
        registered = SNAPSHOT - timedelta(days=tenure)
        city, state = rng.choice(LOCATIONS)
        customers.append(
            (
                customer_id,
                name,
                f"shopper{index:04d}@example.com",
                city,
                state,
                registered,
            )
        )

        # Expensive items are bought less frequently. Each shopper has a
        # different preference, and every product still has a chance to sell.
        weights = [price**-preference for _, price in products]
        for days in dates:
            ordered = SNAPSHOT - timedelta(days=days)
            product_id, price = rng.choices(products, weights)[0]
            quantity = 2 if price < 5000 and rng.random() < 0.12 else 1
            # Perform all accounting in paise. No floating point rounding enters a bill.
            gross = price * quantity * 100
            discount = price * quantity * rng.choice([0, 0, 0, 5, 10, 15, 20])
            total = gross - discount
            status = rng.choices(
                ["Completed", "Cancelled", "Refunded", "Partially Refunded"],
                weights=[91, 4, 3, 2],
            )[0]
            refund = 0
            if status == "Refunded":
                refund = total
            elif status == "Partially Refunded":
                refund = total * rng.choice([10, 20, 25, 40, 50]) // 100
            payment = rng.choices(PAYMENTS, weights=[51, 23, 11, 5, 10])[0]
            orders.append(
                (
                    customer_id,
                    product_id,
                    ordered,
                    quantity,
                    price,
                    f"{discount / 100:.2f}",
                    f"{total / 100:.2f}",
                    f"{refund / 100:.2f}",
                    status,
                    payment,
                )
            )

    with (DATA / "customers.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "customer_id",
                "customer_name",
                "email",
                "city",
                "state",
                "registration_date",
            ]
        )
        writer.writerows(customers)

    # Assign chronological order numbers independent of customer IDs.
    rng.shuffle(orders)
    orders.sort(key=lambda row: row[2])
    with (DATA / "transactions.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "order_id",
                "customer_id",
                "product_id",
                "order_date",
                "quantity",
                "unit_price",
                "discount_amount",
                "total_amount",
                "refund_amount",
                "order_status",
                "payment_method",
            ]
        )
        for number, row in enumerate(orders, 1):
            writer.writerow([f"ORD{number:06d}", *row])
    print(f"Created {len(customers)} synthetic profiles and {len(orders)} orders.")


if __name__ == "__main__":
    generate()
