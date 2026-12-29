"""CLI utility to create an administrator account in the MySQL database."""
import getpass
from werkzeug.security import generate_password_hash
from db import execute_query, query_one


def main():
    print("=== Create Admin Account ===")
    name = input("Admin Name: ").strip()
    email = input("Admin Email: ").strip().lower()
    password = getpass.getpass("Admin Password (min 8 chars): ")

    if not name or not email or len(password) < 8:
        print("Error: Name, email, and a password of at least 8 characters are required.")
        return

    existing = query_one("SELECT id FROM users WHERE email = %s", (email,))
    pw_hash = generate_password_hash(password)

    if existing:
        execute_query(
            "UPDATE users SET name = %s, password_hash = %s, role = 'admin' WHERE id = %s",
            (name, pw_hash, existing["id"]),
        )
        print(f"Existing user '{email}' promoted to admin.")
    else:
        execute_query(
            "INSERT INTO users (name, email, password_hash, role) VALUES (%s, %s, %s, 'admin')",
            (name, email, pw_hash),
        )
        print(f"Admin account '{email}' created successfully.")


if __name__ == "__main__":
    main()
