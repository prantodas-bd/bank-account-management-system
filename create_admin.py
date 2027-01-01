"""Create an admin login. Admins cannot register from the menu."""
from getpass import getpass

from mysql.connector import IntegrityError

import auth
from db import get_connection

username = input("Admin username: ")
password = getpass("Password (hidden): ")

if password != getpass("Repeat password: "):
    print("Passwords do not match.")
else:
    try:
        auth.check_username(username)
        password_hash = auth.hash_password(password)
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) "
                "VALUES (%s, %s, 'admin')", (username, password_hash))
            auth.log(cursor, cursor.lastrowid, "create_admin", True)
            conn.commit()
        print("Admin created.")
    except ValueError as error:
        print(error)
    except IntegrityError:
        print("That username cannot be used.")
