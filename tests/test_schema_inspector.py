from sqlalchemy import create_engine, text

from bi_agent.db.schema_inspector import get_schema_text


def make_practice_engine():
    """Build a tiny in-memory database with two linked tables."""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(
            text("CREATE TABLE shops (shop_id INTEGER PRIMARY KEY, name TEXT)")
        )
        conn.execute(
            text(
                "CREATE TABLE sales ("
                "sale_id INTEGER PRIMARY KEY, "
                "shop_id INTEGER REFERENCES shops(shop_id), "
                "amount INTEGER)"
            )
        )
    return engine


def test_lists_all_tables():
    schema = get_schema_text(make_practice_engine())
    assert "Table: shops" in schema
    assert "Table: sales" in schema


def test_marks_primary_key():
    schema = get_schema_text(make_practice_engine())
    assert "sale_id: INTEGER (primary key)" in schema


def test_shows_foreign_key():
    schema = get_schema_text(make_practice_engine())
    assert "foreign key -> shops.shop_id" in schema