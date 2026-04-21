from __future__ import annotations
from sqlalchemy import text
from database import engine

def run_sql(query: str):
    """Run a SQL query on the same DB used be `database.py` and return the results.
    
    Example:
        rows = run_sql("SELECT * FROM appointments")
        print(rows)
    """

    with engine.begin() as conn:
        result = conn.execute(text(query))
        return result.fetchall() if result.returns_rows else result.rowcount

query = "SELECT * FROM appointments"
# query = "INSERT INTO appointments (patient_name, reason, start_time, cancelled, created_at, updated_at) VALUES ('John Doe', 'Headache', '2026-04-24 10:00:00', false, datetime('now'), datetime('now'))"
rows = run_sql(query)
print(rows)