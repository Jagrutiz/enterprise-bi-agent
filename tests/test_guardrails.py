import pytest

from bi_agent.guardrails.sql_validator import validate_sql

SAFE_QUERIES = [
    "SELECT * FROM customers",
    "select name, city from customers where city = 'Pune'",
    "SELECT * FROM customers;",
    "SELECT c.name, o.order_id FROM customers c JOIN orders o ON c.customer_id = o.customer_id",
    "WITH big AS (SELECT * FROM orders) SELECT * FROM big",
    "SELECT name FROM customers UNION SELECT name FROM products",
    "SELECT * FROM customers WHERE name = 'Drop Shipping Co'",
    "SELECT 1 /* harmless comment */",
]

UNSAFE_QUERIES = [
    "DROP TABLE customers",
    "drop table customers",
    "DELETE FROM orders",
    "DELETE FROM orders WHERE order_id = 1",
    "UPDATE customers SET city = 'Pune'",
    "INSERT INTO customers (name) VALUES ('Eve')",
    "ALTER TABLE customers ADD COLUMN age INTEGER",
    "CREATE TABLE hacked (id INTEGER)",
    "SELECT 1; DROP TABLE customers",
    "SELECT * FROM customers; DELETE FROM orders",
    "DROP/**/TABLE customers",
    "WITH gone AS (DELETE FROM orders RETURNING *) SELECT * FROM gone",
    "",
    "   ",
    "this is not sql at all",
]


@pytest.mark.parametrize("sql", SAFE_QUERIES)
def test_safe_queries_are_allowed(sql):
    assert validate_sql(sql).is_safe is True


@pytest.mark.parametrize("sql", UNSAFE_QUERIES)
def test_unsafe_queries_are_blocked(sql):
    assert validate_sql(sql).is_safe is False


def test_blocked_query_explains_why():
    result = validate_sql("DROP TABLE customers")
    assert result.reason != ""