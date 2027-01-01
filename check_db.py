"""Quick check that Python can reach the database as bank_app."""
from db import get_connection

with get_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("SELECT CURRENT_USER(), DATABASE()")
    user, database = cursor.fetchone()
    print("Connected as:", user)
    print("Database:", database)

    # Parameterised query: the input is sent as data, never as SQL.
    username = "x' OR '1'='1"
    cursor.execute("SELECT COUNT(*) FROM users WHERE username = %s", (username,))
    print("Users matching the attack string:", cursor.fetchone()[0])
    cursor.close()
