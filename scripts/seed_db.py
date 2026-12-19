import random
from datetime import date, timedelta

from sqlalchemy import insert
from sqlalchemy import (
    Column,
    Date,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
)

from bi_agent.db.connection import engine

metadata = MetaData()

customers = Table(
    "customers",
    metadata,
    Column("customer_id", Integer, primary_key=True),
    Column("name", String(100), nullable=False),
    Column("city", String(50), nullable=False),
    Column("segment", String(30), nullable=False),
    Column("signup_date", Date, nullable=False),
)

products = Table(
    "products",
    metadata,
    Column("product_id", Integer, primary_key=True),
    Column("name", String(100), nullable=False),
    Column("category", String(50), nullable=False),
    Column("price", Integer, nullable=False),
)

orders = Table(
    "orders",
    metadata,
    Column("order_id", Integer, primary_key=True),
    Column("customer_id", Integer, ForeignKey("customers.customer_id"), nullable=False),
    Column("order_date", Date, nullable=False),
    Column("status", String(20), nullable=False),
)

order_items = Table(
    "order_items",
    metadata,
    Column("item_id", Integer, primary_key=True),
    Column("order_id", Integer, ForeignKey("orders.order_id"), nullable=False),
    Column("product_id", Integer, ForeignKey("products.product_id"), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("unit_price", Integer, nullable=False),
)


def create_tables() -> None:
    """Drop any old tables and create fresh, empty ones."""
    metadata.drop_all(engine)
    metadata.create_all(engine)
    print("Tables created:", ", ".join(metadata.tables.keys()))


CITIES = [
    "Mumbai", "Delhi", "Bengaluru", "Pune",
    "Hyderabad", "Chennai", "Kolkata", "Ahmedabad",
]
SEGMENTS = ["Retail", "Corporate", "Startup"]
FIRST_NAMES = [
    "Aarav", "Diya", "Rohan", "Isha", "Kabir",
    "Meera", "Vihaan", "Anaya", "Arjun", "Sara",
]
LAST_NAMES = ["Sharma", "Patil", "Iyer", "Khan", "Reddy", "Das", "Mehta"]
PRODUCT_LIST = [
    ("Laptop Pro 14", "Electronics", 65000),
    ("Wireless Mouse", "Electronics", 900),
    ("Mechanical Keyboard", "Electronics", 3500),
    ("27-inch Monitor", "Electronics", 15000),
    ("Ergonomic Chair", "Furniture", 12000),
    ("Standing Desk", "Furniture", 22000),
    ("Bookshelf", "Furniture", 6500),
    ("Desk Lamp", "Furniture", 1800),
    ("A4 Paper Ream", "Stationery", 350),
    ("Gel Pen Pack", "Stationery", 150),
    ("Notebook Set", "Stationery", 450),
    ("Whiteboard", "Stationery", 2500),
]
STATUSES = ["Delivered", "Shipped", "Cancelled", "Returned"]


def seed_data() -> None:
    """Fill the tables with repeatable, realistic sample data."""
    rng = random.Random(42)
    today = date(2026, 12, 15)

    customer_rows = []
    for i in range(40):
        customer_rows.append(
            {
                "customer_id": i + 1,
                "name": f"{FIRST_NAMES[i % 10]} {LAST_NAMES[i % 7]}",
                "city": rng.choice(CITIES),
                "segment": rng.choices(SEGMENTS, weights=[5, 3, 2])[0],
                "signup_date": date(2024, 1, 1) + timedelta(days=rng.randint(0, 600)),
            }
        )

    product_rows = [
        {"product_id": i, "name": n, "category": c, "price": p}
        for i, (n, c, p) in enumerate(PRODUCT_LIST, start=1)
    ]

    order_rows = []
    item_rows = []
    item_id = 1
    for order_id in range(1, 201):
        customer = rng.choice(customer_rows)
        days_available = (today - customer["signup_date"]).days
        order_date = customer["signup_date"] + timedelta(
            days=rng.randint(0, days_available)
        )
        order_rows.append(
            {
                "order_id": order_id,
                "customer_id": customer["customer_id"],
                "order_date": order_date,
                "status": rng.choices(STATUSES, weights=[70, 15, 10, 5])[0],
            }
        )
        for product in rng.sample(product_rows, rng.randint(1, 4)):
            item_rows.append(
                {
                    "item_id": item_id,
                    "order_id": order_id,
                    "product_id": product["product_id"],
                    "quantity": rng.randint(1, 5),
                    "unit_price": product["price"],
                }
            )
            item_id += 1

    with engine.begin() as conn:
        conn.execute(insert(customers), customer_rows)
        conn.execute(insert(products), product_rows)
        conn.execute(insert(orders), order_rows)
        conn.execute(insert(order_items), item_rows)

    print(
        f"Inserted: {len(customer_rows)} customers, {len(product_rows)} products, "
        f"{len(order_rows)} orders, {len(item_rows)} order items"
    )


if __name__ == "__main__":
    create_tables()
    seed_data()