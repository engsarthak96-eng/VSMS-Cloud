"""VSMS full-page smoke test (isolated temp database — never touches vsms.db).
Logs in as admin and customer, seeds sample data, opens EVERY page and fails on any error.
Run:  python test_all_pages.py
"""
import os, re, sys, tempfile, uuid
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="vsms_pages_"))
os.environ["VSMS_DB_PATH"] = str(_TMP / "vsms_pages.db")

from app import app, init_db, db  # noqa: E402

app.config.update(TESTING=True)
init_db()

def csrf(c):
    with c.session_transaction() as s:
        return s.get("csrf_token", "")

def register_login(role, phone):
    c = app.test_client()
    c.get("/register")
    email = f"{role}_{uuid.uuid4().hex[:6]}@vsms.local"
    c.post("/register", data={"csrf_token": csrf(c), "name": f"Test {role.title()}", "email": email, "phone": phone,
                              "role": role, "password": "TestPass123", "confirm_password": "TestPass123"}, follow_redirects=True)
    c.get("/login")
    r = c.post("/login", data={"csrf_token": csrf(c), "email": email, "password": "TestPass123"}, follow_redirects=False)
    assert r.status_code in (302, 303), f"{role} login failed: {r.status_code}"
    return c, email

failures = []
def visit(c, label, path, ok=(200,)):
    r = c.get(path, follow_redirects=False)
    good = r.status_code in ok
    print(("PASS" if good else "FAIL"), f"[{label}] {path} -> {r.status_code}")
    if not good:
        failures.append((label, path, r.status_code))
    return r

# public pages
pub = app.test_client()
for p in ["/", "/login", "/register"]:
    visit(pub, "public", p)

admin, _ = register_login("admin", "9876543210")
cust, cust_email = register_login("customer", "9876543211")

# seed minimal data so charts / tables render something
conn = db()
cid = conn.execute("SELECT id FROM users WHERE email=?", (cust_email,)).fetchone()["id"]
conn.execute("INSERT INTO vehicles(customer_id,reg_no,make,model,year,fuel,color) VALUES(?,?,?,?,?,?,?)", (cid, "MH12AB1234", "Mahindra", "Scorpio", 2022, "Diesel", "Black"))
vid = conn.execute("SELECT id FROM vehicles ORDER BY id DESC LIMIT 1").fetchone()["id"]
conn.execute("INSERT INTO mechanics(name,specialization,phone,status) VALUES('Ravi','Engine','9000000000','Available')") if False else None
for i, (svc, st) in enumerate([("Full Service", "Repair Started"), ("Brake Service", "Approved"), ("Oil Change", "Delivered"), ("Full Service", "Pending")]):
    conn.execute("INSERT INTO appointments(customer_id,vehicle_id,service,appointment_date,status,priority,amount) VALUES(?,?,?,?,?,?,?)",
                 (cid, vid, svc, f"2026-12-0{i+1} 10:00", st, "Medium", 1500 + i * 500))
conn.commit()
aid = conn.execute("SELECT id FROM appointments ORDER BY id DESC LIMIT 1").fetchone()["id"]
try:
    conn.execute("INSERT INTO invoices(appointment_id,invoice_no,total,payment_status,issued_at) VALUES(?,?,?,?,?)", (aid, "INV-T-1", 2500, "Paid", "2026-11-05"))
    conn.execute("INSERT INTO invoices(appointment_id,invoice_no,total,payment_status,issued_at) VALUES(?,?,?,?,?)", (aid - 1, "INV-T-2", 1800, "Paid", "2026-12-02"))
    conn.commit()
except Exception as e:  # schema differences must not hide template failures
    print("seed invoices skipped:", e)
inv = conn.execute("SELECT id FROM invoices ORDER BY id DESC LIMIT 1").fetchone()
conn.close()

# every parameter-less GET route, per role
skip_prefixes = ("/static", "/logout", "/language", "/api/", "/pay/", "/receipt")
def routes():
    for rule in app.url_map.iter_rules():
        if "GET" in rule.methods and not rule.arguments and not rule.rule.startswith(skip_prefixes):
            yield rule.rule

for p in sorted(set(routes())):
    if p.startswith("/admin") or p in ("/reports", "/analytics", "/settings", "/inventory", "/mechanics", "/customers", "/job-cards", "/invoices", "/payments", "/appointments"):
        visit(admin, "admin", p, ok=(200, 302))
    visit(cust, "customer", p, ok=(200, 302, 403))

visit(admin, "admin", "/admin", ok=(200,))
visit(cust, "customer", "/customer", ok=(200,))
visit(admin, "admin", "/profile")
visit(cust, "customer", "/profile")
visit(cust, "customer", "/tracking")
visit(cust, "customer", "/book")
visit(cust, "customer", "/invoices")
if inv:
    visit(cust, "customer", f"/receipt/{inv['id']}", ok=(200, 302, 403, 404))
    visit(admin, "admin", f"/receipt/{inv['id']}", ok=(200, 302, 403, 404))
    visit(cust, "customer", f"/pay/{inv['id']}", ok=(200, 302, 403, 404))

# API endpoints used by the UI
for p in ["/api/notifications", "/api/maintenance-recommendation"]:
    visit(cust, "api", p, ok=(200, 400, 404))

print()
if failures:
    print("FAILED:", failures)
    sys.exit(1)
print("ALL PAGES OK")
