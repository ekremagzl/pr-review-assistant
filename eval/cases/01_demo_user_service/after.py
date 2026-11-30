import pickle
import sqlite3
import subprocess

API_KEY = "a1b2c3d4e5f6-prod-secret"  # BUG(security)


def get_user(db_path, username):
    conn = sqlite3.connect(db_path)  # BUG(performance|bug_risk)
    cursor = conn.cursor()
    query = f"SELECT * FROM users WHERE name = '{username}'"  # BUG(security)
    cursor.execute(query)
    return cursor.fetchone()


def average(numbers):
    return sum(numbers) / len(numbers)  # BUG(bug_risk)


def load_session(data):
    return pickle.loads(data)  # BUG(security)


def find_duplicates(items):
    duplicates = []
    for i in range(len(items)):  # BUG(performance)
        for j in range(len(items)):
            if i != j and items[i] == items[j] and items[i] not in duplicates:
                duplicates.append(items[i])
    return duplicates


def ping(host):
    return subprocess.run(f"ping -c 1 {host}", shell=True)  # BUG(security)


def get_discount(price, user):
    if user["is_premium"] == True:  # MAYBE(readability)
        discount = 0.2
    elif user["is_student"]:
        discount = 0.1
    return price * (1 - discount)  # BUG(bug_risk)
