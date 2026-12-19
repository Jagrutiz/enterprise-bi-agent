from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from bi_agent.db.connection import engine as default_engine


def get_schema_text(db_engine: Engine | None = None) -> str:
    """Describe every table, column and relationship as plain text for the LLM."""
    inspector = inspect(db_engine or default_engine)
    lines = []

    for table in sorted(inspector.get_table_names()):
        primary_keys = set(inspector.get_pk_constraint(table)["constrained_columns"])
        foreign_keys = {}
        for fk in inspector.get_foreign_keys(table):
            target = f"{fk['referred_table']}.{fk['referred_columns'][0]}"
            foreign_keys[fk["constrained_columns"][0]] = target

        lines.append(f"Table: {table}")
        for column in inspector.get_columns(table):
            notes = []
            if column["name"] in primary_keys:
                notes.append("primary key")
            if column["name"] in foreign_keys:
                notes.append(f"foreign key -> {foreign_keys[column['name']]}")
            note_text = f" ({', '.join(notes)})" if notes else ""
            lines.append(f"  - {column['name']}: {column['type']}{note_text}")
        lines.append("")

    return "\n".join(lines).strip()