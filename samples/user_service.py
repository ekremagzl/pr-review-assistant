import pickle
import sqlite3
import subprocess

API_KEY = "a1b2c3d4e5f6-prod-secret"


def get_user(db_path, username):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    query = f"SELECT * FROM users WHERE name = '{username}'"
    cursor.execute(query)
    return cursor.fetchone()


def average(numbers):
    return sum(numbers) / len(numbers)


def load_session(data):
    return pickle.loads(data)


def find_duplicates(items):
    duplicates = []
    for i in range(len(items)):
        for j in range(len(items)):
            if i != j and items[i] == items[j] and items[i] not in duplicates:
                duplicates.append(items[i])
    return duplicates


def ping(host):
    return subprocess.run(f"ping -c 1 {host}", shell=True)


def get_discount(price, user):
    if user["is_premium"] == True:
        discount = 0.2
    elif user["is_student"]:
        discount = 0.1
    return price * (1 - discount)
