"""Isolated VSMS backend smoke test. It never opens or mutates the workshop's real database.
Run: python -m pip install -r requirements.txt && python test_backend.py
"""
import os
import shutil
import tempfile
from pathlib import Path

_TEST_DIR = Path(tempfile.mkdtemp(prefix="vsms_smoke_"))
os.environ["VSMS_DB_PATH"] = str(_TEST_DIR / "vsms_test.db")

from app import app, init_db  # noqa: E402

app.config.update(TESTING=True)
init_db()
client = app.test_client()

def csrf(c):
    with c.session_transaction() as s:
        return s.get("csrf_token", "")

def check(label, response, expected=200):
    if response.status_code != expected:
        raise SystemExit(f"FAIL: {label}: expected {expected}, got {response.status_code}")
    print(f"PASS: {label}")

try:
    check("landing", client.get("/"), 200)
    check("login page", client.get("/login"), 200)
    check("register page", client.get("/register"), 200)

    import uuid
    suffix = uuid.uuid4().hex[:8]
    email = f"test_{suffix}@vsms.local"
    check("customer registration", client.post("/register", data={
        "csrf_token": csrf(client), "name": "Test Customer", "email": email,
        "phone": "9876543210", "role": "customer", "password": "TestPass123", "confirm_password": "TestPass123"
    }, follow_redirects=True))
    check("customer login", client.post("/login", data={"email": email, "password": "TestPass123"}, follow_redirects=True))
    check("customer dashboard", client.get("/customer"))
    check("vehicles", client.get("/vehicles"))
    check("chatbot page", client.get("/chatbot"))
    check("language picker", client.get("/language/mr", follow_redirects=True))
    print("\nVSMS isolated smoke test completed successfully.")
finally:
    shutil.rmtree(_TEST_DIR, ignore_errors=True)
