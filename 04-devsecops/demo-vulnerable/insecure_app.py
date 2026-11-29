# INTENTIONALLY INSECURE - used only to demonstrate what SAST tools detect.
# This file is never deployed. Each line below maps to a Bandit finding.
import hashlib
import pickle
import subprocess

import yaml

DB_PASSWORD = "admin123"  # B105 hard-coded password


def run(cmd):
    return subprocess.call(cmd, shell=True)  # B602 shell injection


def load_config(text):
    return yaml.load(text)  # B506 unsafe YAML load


def load_session(blob):
    return pickle.loads(blob)  # B301 insecure deserialisation


def hash_password(pw):
    return hashlib.md5(pw.encode()).hexdigest()  # B324 weak hash


def query(cursor, user):
    cursor.execute("SELECT * FROM users WHERE name = '%s'" % user)  # B608 SQL injection


def calc(expr):
    return eval(expr)  # B307 use of eval
