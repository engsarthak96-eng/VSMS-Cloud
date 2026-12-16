from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort, send_file
from functools import wraps
from datetime import datetime, timedelta
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from email.message import EmailMessage
from secrets import token_urlsafe, compare_digest
from urllib.parse import quote
import sqlite3, os, re, io, uuid, time, hmac, hashlib, platform, subprocess, json, urllib.request, urllib.parse, base64
import smtplib
import ssl

try:
    import qrcode
except ImportError:
    qrcode = None

try:
    import razorpay
except ImportError:
    razorpay = None

try:
    from ai.analytics import build_analytics
except Exception:
    build_analytics = None

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
_db_setting = Path(os.environ.get("VSMS_DB_PATH", str(BASE_DIR / "vsms.db"))).expanduser()
DB_PATH = (_db_setting if _db_setting.is_absolute() else BASE_DIR / _db_setting).resolve()

app = Flask(__name__)

def load_persistent_secret_key():
    """Keep local Flask sessions stable across normal server restarts.
    An explicit VSMS_SECRET_KEY environment variable always takes precedence.
    """
    configured = os.environ.get("VSMS_SECRET_KEY", "").strip()
    if configured:
        return configured
    secret_file = BASE_DIR / ".vsms_secret_key"
    try:
        if secret_file.exists():
            value = secret_file.read_text(encoding="utf-8").strip()
            if len(value) >= 32:
                return value
        value = token_urlsafe(48)
        secret_file.write_text(value, encoding="utf-8")
        try:
            os.chmod(secret_file, 0o600)
        except OSError:
            pass
        return value
    except OSError:
        # Last-resort process secret if the installation folder is read-only.
        return token_urlsafe(48)

app.config.update(
    SECRET_KEY=load_persistent_secret_key(),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("VSMS_HTTPS", "0") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)

SERVICE_CATALOG_DEFAULTS = [
    ("General Service", "Routine vehicle inspection and maintenance", 1500),
    ("Full Service", "Comprehensive preventive vehicle service", 4000),
    ("Oil Change & Filter", "Engine oil and oil-filter replacement", 1800),
    ("Engine Diagnostics", "Computer diagnostics and fault-code scan", 5000),
    ("Engine Repair", "Engine troubleshooting and repair", 7500),
    ("AC Service & Refill", "AC inspection, cleaning and refrigerant refill", 4000),
    ("AC Repair", "AC system diagnosis and repair", 6000),
    ("Brake Inspection", "Brake pads, discs and fluid inspection", 1000),
    ("Brake Service", "Brake cleaning, adjustment and servicing", 1800),
    ("Brake Pad Replacement", "Brake pad replacement service", 2500),
    ("Clutch Service", "Clutch inspection and adjustment", 2500),
    ("Clutch Replacement", "Clutch kit replacement", 9000),
    ("Battery Service", "Battery health check, testing and replacement", 1500),
    ("Battery Replacement", "Battery replacement and testing", 5500),
    ("Wheel Alignment", "Computer wheel alignment", 900),
    ("Wheel Balancing", "Wheel balancing and vibration check", 800),
    ("Tyre Rotation", "Tyre rotation, pressure and wear check", 700),
    ("Tyre Replacement", "Tyre replacement and fitment", 5000),
    ("Suspension Check", "Suspension, steering and shock absorber inspection", 1800),
    ("Suspension Repair", "Suspension component repair/replacement", 6000),
    ("Steering Repair", "Steering inspection and repair", 4500),
    ("Electrical Diagnosis", "Vehicle electrical fault diagnosis", 1500),
    ("Electrical Repair", "Electrical system repair", 3000),
    ("Headlight Repair", "Headlight and lighting repair", 1200),
    ("Denting", "Panel dent repair", 3000),
    ("Painting", "Body panel painting", 4500),
    ("Car Washing", "Exterior wash and cleaning", 500),
    ("Interior Cleaning", "Interior deep cleaning", 1200),
    ("Exterior Cleaning", "Exterior detailing and cleaning", 1000),
    ("Pickup & Drop", "Vehicle pickup and delivery service", 800),
    ("Periodic Maintenance", "Scheduled periodic maintenance", 3000),
    ("Emergency Repair", "Priority/emergency vehicle repair", 2500),
    ("Other", "Custom workshop service", 1000),
]
SERVICES = [(n, d) for n, d, _ in SERVICE_CATALOG_DEFAULTS]
VALID_STATUSES = ("Payment Pending", "Pending", "Confirmed", "Approved", "Repair Started", "Waiting for Parts", "Completed", "Delivered", "Cancelled")
VALID_PRIORITIES = ("Low", "Medium", "High")
ADVANCE_AMOUNT = 1000.0
LANGUAGES = {
    "en": "English", "mr": "मराठी", "hi": "हिंदी", "gu": "ગુજરાતી",
    "bn": "বাংলা", "ta": "தமிழ்", "te": "తెలుగు", "kn": "ಕನ್ನಡ",
    "pa": "ਪੰਜਾਬੀ", "ml": "മലയാളം", "or": "ଓଡ଼ିଆ", "as": "অসমীয়া", "ur": "اردو"
}

# Shared navigation and booking labels are translated locally; no third-party
# translation service or customer data is sent to an external translation API.
UI_TRANSLATIONS = {
    "en": {},
    "mr": {
        "Dashboard":"डॅशबोर्ड", "Customers":"ग्राहक", "Vehicles":"वाहने", "Mechanics":"मेकॅनिक",
        "Appointments":"अपॉइंटमेंट्स", "My Appointments":"माझ्या अपॉइंटमेंट्स", "Book Service":"सर्व्हिस बुक करा",
        "Invoices":"बिले", "Payments":"पेमेंट्स", "Profile":"प्रोफाइल", "Settings":"सेटिंग्ज",
        "Logout":"लॉग आउट", "Search":"शोधा", "Status":"स्थिती", "Service":"सर्व्हिस",
        "Date":"तारीख", "Filter":"फिल्टर", "Reset":"रीसेट", "Vehicle":"वाहन",
        "Service Type":"सर्व्हिसचा प्रकार", "Preferred Service Date":"पसंतीची सर्व्हिस तारीख",
        "Preferred Time":"पसंतीची वेळ", "Service Required By":"सर्व्हिस हवी असलेली अंतिम तारीख",
        "Preferred Mechanic":"पसंतीचा मेकॅनिक", "Priority":"प्राधान्य", "Additional Notes":"अधिक माहिती",
        "Pay ₹1,000 & Confirm Booking →":"₹1,000 भरा आणि बुकिंग निश्चित करा →", "Download PDF":"PDF डाउनलोड करा",
        "Print":"प्रिंट", "Payment Receipt":"पेमेंट पावती", "Workshop name":"वर्कशॉपचे नाव",
        "Available":"उपलब्ध", "Not Available":"उपलब्ध नाही", "Save":"सेव्ह करा"
    },
    "hi": {
        "Dashboard":"डैशबोर्ड", "Customers":"ग्राहक", "Vehicles":"वाहन", "Mechanics":"मैकेनिक",
        "Appointments":"अपॉइंटमेंट", "My Appointments":"मेरी अपॉइंटमेंट", "Book Service":"सर्विस बुक करें",
        "Invoices":"इनवॉइस", "Payments":"भुगतान", "Profile":"प्रोफ़ाइल", "Settings":"सेटिंग्स",
        "Logout":"लॉग आउट", "Search":"खोजें", "Status":"स्थिति", "Service":"सर्विस",
        "Date":"तारीख", "Filter":"फ़िल्टर", "Reset":"रीसेट", "Vehicle":"वाहन",
        "Service Type":"सर्विस का प्रकार", "Preferred Service Date":"पसंदीदा सर्विस तारीख",
        "Preferred Time":"पसंदीदा समय", "Service Required By":"सर्विस की अंतिम तारीख",
        "Preferred Mechanic":"पसंदीदा मैकेनिक", "Priority":"प्राथमिकता", "Additional Notes":"अतिरिक्त जानकारी",
        "Pay ₹1,000 & Confirm Booking →":"₹1,000 भुगतान करें और बुकिंग पक्की करें →", "Download PDF":"PDF डाउनलोड करें",
        "Print":"प्रिंट", "Payment Receipt":"भुगतान रसीद", "Workshop name":"वर्कशॉप का नाम",
        "Available":"उपलब्ध", "Not Available":"उपलब्ध नहीं", "Save":"सेव करें"
    },
    "gu": {"Dashboard":"ડેશબોર્ડ","Customers":"ગ્રાહકો","Vehicles":"વાહનો","Appointments":"બુકિંગ","My Appointments":"મારા બુકિંગ","Book Service":"સર્વિસ બુક કરો","Invoices":"ઇન્વૉઇસ","Payments":"ચુકવણી","Profile":"પ્રોફાઇલ","Settings":"સેટિંગ્સ","Logout":"લૉગ આઉટ","Search":"શોધો","Status":"સ્થિતિ","Service":"સર્વિસ","Date":"તારીખ","Filter":"ફિલ્ટર","Reset":"રીસેટ","Vehicle":"વાહન","Service Type":"સર્વિસનો પ્રકાર","Preferred Service Date":"પસંદગીની તારીખ","Preferred Time":"પસંદગીનો સમય","Priority":"પ્રાથમિકતા","Additional Notes":"વધારાની માહિતી","Download PDF":"PDF ડાઉનલોડ","Print":"પ્રિન્ટ","Save":"સેવ કરો"},
    "bn": {"Dashboard":"ড্যাশবোর্ড","Customers":"গ্রাহক","Vehicles":"গাড়ি","Appointments":"অ্যাপয়েন্টমেন্ট","My Appointments":"আমার অ্যাপয়েন্টমেন্ট","Book Service":"সার্ভিস বুক করুন","Invoices":"ইনভয়েস","Payments":"পেমেন্ট","Profile":"প্রোফাইল","Settings":"সেটিংস","Logout":"লগ আউট","Search":"খুঁজুন","Status":"অবস্থা","Service":"সার্ভিস","Date":"তারিখ","Filter":"ফিল্টার","Reset":"রিসেট","Vehicle":"গাড়ি","Service Type":"সার্ভিসের ধরন","Preferred Service Date":"পছন্দের তারিখ","Preferred Time":"পছন্দের সময়","Priority":"অগ্রাধিকার","Additional Notes":"অতিরিক্ত তথ্য","Download PDF":"PDF ডাউনলোড","Print":"প্রিন্ট","Save":"সংরক্ষণ করুন"},
    "ta": {"Dashboard":"டாஷ்போர்டு","Customers":"வாடிக்கையாளர்கள்","Vehicles":"வாகனங்கள்","Appointments":"முன்பதிவுகள்","My Appointments":"என் முன்பதிவுகள்","Book Service":"சேவையை முன்பதிவு செய்","Invoices":"விலைப்பட்டியல்","Payments":"கட்டணங்கள்","Profile":"சுயவிவரம்","Settings":"அமைப்புகள்","Logout":"வெளியேறு","Search":"தேடு","Status":"நிலை","Service":"சேவை","Date":"தேதி","Filter":"வடிகட்டி","Reset":"மீட்டமை","Vehicle":"வாகனம்","Service Type":"சேவை வகை","Preferred Service Date":"விருப்பமான தேதி","Preferred Time":"விருப்பமான நேரம்","Priority":"முன்னுரிமை","Additional Notes":"கூடுதல் குறிப்புகள்","Download PDF":"PDF பதிவிறக்கு","Print":"அச்சிடு","Save":"சேமி"},
    "te": {"Dashboard":"డాష్‌బోర్డ్","Customers":"కస్టమర్లు","Vehicles":"వాహనాలు","Appointments":"అపాయింట్‌మెంట్లు","My Appointments":"నా అపాయింట్‌మెంట్లు","Book Service":"సర్వీస్ బుక్ చేయండి","Invoices":"ఇన్వాయిస్‌లు","Payments":"చెల్లింపులు","Profile":"ప్రొఫైల్","Settings":"సెట్టింగ్‌లు","Logout":"లాగ్ అవుట్","Search":"వెతకండి","Status":"స్థితి","Service":"సర్వీస్","Date":"తేదీ","Filter":"ఫిల్టర్","Reset":"రీసెట్","Vehicle":"వాహనం","Service Type":"సర్వీస్ రకం","Preferred Service Date":"ఇష్టమైన తేదీ","Preferred Time":"ఇష్టమైన సమయం","Priority":"ప్రాధాన్యత","Additional Notes":"అదనపు వివరాలు","Download PDF":"PDF డౌన్‌లోడ్","Print":"ప్రింట్","Save":"సేవ్ చేయండి"},
    "kn": {"Dashboard":"ಡ್ಯಾಶ್‌ಬೋರ್ಡ್","Customers":"ಗ್ರಾಹಕರು","Vehicles":"ವಾಹನಗಳು","Appointments":"ಬುಕಿಂಗ್‌ಗಳು","My Appointments":"ನನ್ನ ಬುಕಿಂಗ್‌ಗಳು","Book Service":"ಸರ್ವಿಸ್ ಬುಕ್ ಮಾಡಿ","Invoices":"ಇನ್‌ವಾಯ್ಸ್‌ಗಳು","Payments":"ಪಾವತಿಗಳು","Profile":"ಪ್ರೊಫೈಲ್","Settings":"ಸೆಟ್ಟಿಂಗ್‌ಗಳು","Logout":"ಲಾಗ್ ಔಟ್","Search":"ಹುಡುಕಿ","Status":"ಸ್ಥಿತಿ","Service":"ಸರ್ವಿಸ್","Date":"ದಿನಾಂಕ","Filter":"ಫಿಲ್ಟರ್","Reset":"ಮರುಹೊಂದಿಸಿ","Vehicle":"ವಾಹನ","Service Type":"ಸರ್ವಿಸ್ ಪ್ರಕಾರ","Preferred Service Date":"ಆದ್ಯತೆಯ ದಿನಾಂಕ","Preferred Time":"ಆದ್ಯತೆಯ ಸಮಯ","Priority":"ಆದ್ಯತೆ","Additional Notes":"ಹೆಚ್ಚುವರಿ ಟಿಪ್ಪಣಿಗಳು","Download PDF":"PDF ಡೌನ್‌ಲೋಡ್","Print":"ಪ್ರಿಂಟ್","Save":"ಉಳಿಸಿ"},
    "pa": {"Dashboard":"ਡੈਸ਼ਬੋਰਡ","Customers":"ਗਾਹਕ","Vehicles":"ਵਾਹਨ","Appointments":"ਬੁਕਿੰਗਾਂ","My Appointments":"ਮੇਰੀਆਂ ਬੁਕਿੰਗਾਂ","Book Service":"ਸਰਵਿਸ ਬੁੱਕ ਕਰੋ","Invoices":"ਇਨਵੌਇਸ","Payments":"ਭੁਗਤਾਨ","Profile":"ਪ੍ਰੋਫ਼ਾਈਲ","Settings":"ਸੈਟਿੰਗਾਂ","Logout":"ਲੌਗ ਆਉਟ","Search":"ਖੋਜੋ","Status":"ਸਥਿਤੀ","Service":"ਸਰਵਿਸ","Date":"ਤਾਰੀਖ","Filter":"ਫਿਲਟਰ","Reset":"ਰੀਸੈੱਟ","Vehicle":"ਵਾਹਨ","Service Type":"ਸਰਵਿਸ ਕਿਸਮ","Preferred Service Date":"ਪਸੰਦੀਦਾ ਤਾਰੀਖ","Priority":"ਤਰਜੀਹ","Additional Notes":"ਵਾਧੂ ਜਾਣਕਾਰੀ","Download PDF":"PDF ਡਾਊਨਲੋਡ","Print":"ਪ੍ਰਿੰਟ","Save":"ਸੇਵ ਕਰੋ"},
    "ml": {"Dashboard":"ഡാഷ്ബോർഡ്","Customers":"ഉപഭോക്താക്കൾ","Vehicles":"വാഹനങ്ങൾ","Appointments":"അപ്പോയിന്റ്മെന്റുകൾ","My Appointments":"എന്റെ അപ്പോയിന്റ്മെന്റുകൾ","Book Service":"സർവീസ് ബുക്ക് ചെയ്യുക","Invoices":"ഇൻവോയ്സുകൾ","Payments":"പേയ്മെന്റുകൾ","Profile":"പ്രൊഫൈൽ","Settings":"ക്രമീകരണങ്ങൾ","Logout":"ലോഗ് ഔട്ട്","Search":"തിരയുക","Status":"നില","Service":"സർവീസ്","Date":"തീയതി","Filter":"ഫിൽട്ടർ","Reset":"റീസെറ്റ്","Vehicle":"വാഹനം","Service Type":"സർവീസ് തരം","Preferred Service Date":"ആഗ്രഹിക്കുന്ന തീയതി","Priority":"മുൻഗണന","Additional Notes":"കൂടുതൽ വിവരങ്ങൾ","Download PDF":"PDF ഡൗൺലോഡ്","Print":"പ്രിന്റ്","Save":"സേവ്"},
    "or": {"Dashboard":"ଡ୍ୟାସବୋର୍ଡ","Customers":"ଗ୍ରାହକ","Vehicles":"ଯାନବାହନ","Appointments":"ବୁକିଂ","My Appointments":"ମୋ ବୁକିଂ","Book Service":"ସର୍ଭିସ ବୁକ୍ କରନ୍ତୁ","Invoices":"ଇନଭଏସ","Payments":"ପେମେଣ୍ଟ","Profile":"ପ୍ରୋଫାଇଲ","Settings":"ସେଟିଂସ","Logout":"ଲଗ୍ ଆଉଟ","Search":"ଖୋଜନ୍ତୁ","Status":"ସ୍ଥିତି","Service":"ସର୍ଭିସ","Date":"ତାରିଖ","Filter":"ଫିଲ୍ଟର","Reset":"ରିସେଟ","Vehicle":"ଯାନ","Service Type":"ସର୍ଭିସ ପ୍ରକାର","Preferred Service Date":"ପସନ୍ଦର ତାରିଖ","Priority":"ପ୍ରାଥମିକତା","Additional Notes":"ଅତିରିକ୍ତ ସୂଚନା","Download PDF":"PDF ଡାଉନଲୋଡ","Print":"ପ୍ରିଣ୍ଟ","Save":"ସେଭ"},
    "as": {"Dashboard":"ডেশ্বব’ৰ্ড","Customers":"গ্ৰাহক","Vehicles":"বাহন","Appointments":"এপইণ্টমেণ্ট","My Appointments":"মোৰ এপইণ্টমেণ্ট","Book Service":"চাৰ্ভিচ বুক কৰক","Invoices":"ইনভইচ","Payments":"পেমেণ্ট","Profile":"প্ৰফাইল","Settings":"ছেটিংছ","Logout":"লগ আউট","Search":"বিচাৰক","Status":"স্থিতি","Service":"চাৰ্ভিচ","Date":"তাৰিখ","Filter":"ফিল্টাৰ","Reset":"ৰিছেট","Vehicle":"বাহন","Service Type":"চাৰ্ভিচৰ ধৰণ","Preferred Service Date":"পছন্দৰ তাৰিখ","Priority":"অগ্ৰাধিকাৰ","Additional Notes":"অতিৰিক্ত তথ্য","Download PDF":"PDF ডাউনলোড","Print":"প্ৰিণ্ট","Save":"ছেভ"},
    "ur": {"Dashboard":"ڈیش بورڈ","Customers":"گاہک","Vehicles":"گاڑیاں","Appointments":"اپائنٹمنٹس","My Appointments":"میری اپائنٹمنٹس","Book Service":"سروس بک کریں","Invoices":"انوائس","Payments":"ادائیگیاں","Profile":"پروفائل","Settings":"ترتیبات","Logout":"لاگ آؤٹ","Search":"تلاش","Status":"حالت","Service":"سروس","Date":"تاریخ","Filter":"فلٹر","Reset":"ری سیٹ","Vehicle":"گاڑی","Service Type":"سروس کی قسم","Preferred Service Date":"پسندیدہ تاریخ","Priority":"ترجیح","Additional Notes":"اضافی معلومات","Download PDF":"PDF ڈاؤن لوڈ","Print":"پرنٹ","Save":"محفوظ کریں"}
}
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_SMS_FROM = os.environ.get("TWILIO_SMS_FROM", "")
TWILIO_WHATSAPP_FROM = os.environ.get("TWILIO_WHATSAPP_FROM", "")
TWILIO_WHATSAPP_CONTENT_SID = os.environ.get("TWILIO_WHATSAPP_CONTENT_SID", "")
VSMS_EMAIL_HOST = os.environ.get("VSMS_EMAIL_HOST", "smtp.gmail.com")
VSMS_EMAIL_PORT = int(os.environ.get("VSMS_EMAIL_PORT", "587"))
VSMS_EMAIL_FROM = os.environ.get("VSMS_EMAIL_FROM", "").strip()
VSMS_EMAIL_PASSWORD = os.environ.get("VSMS_EMAIL_PASSWORD", "")
VSMS_EMAIL_ENABLED = os.environ.get("VSMS_EMAIL_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")
VSMS_PUBLIC_BASE_URL = os.environ.get("VSMS_PUBLIC_BASE_URL", "").rstrip("/")
VSMS_UPI_ID = os.environ.get("VSMS_UPI_ID", "")
VSMS_PAYEE_NAME = os.environ.get("VSMS_PAYEE_NAME", "VSMS Vehicle Service Center")
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "")

LOGIN_BUCKET = {}

# Workshop installation security: the license is bound to the machine running the Flask server.
# This is intentionally server-side (not browser fingerprinting), so customers can still use the
# same workshop installation from their phones/laptops.

def _machine_identity():
    parts = [platform.node(), platform.system(), platform.machine()]
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                parts.append(str(winreg.QueryValueEx(key, "MachineGuid")[0]))
        except Exception:
            pass
    else:
        try:
            parts.append(Path("/etc/machine-id").read_text().strip())
        except Exception:
            pass
    return "|".join(parts)

def device_fingerprint():
    return hashlib.sha256(_machine_identity().encode("utf-8", "ignore")).hexdigest()

def make_license_key():
    raw = token_urlsafe(18).upper().replace("-", "").replace("_", "")[:16]
    return "VSMS-" + "-".join(raw[i:i+4] for i in range(0, 16, 4))

def make_recovery_code():
    return token_urlsafe(12).upper().replace("-", "").replace("_", "")[:16]

def ensure_installation_license(conn):
    row = conn.execute("SELECT * FROM workshop_license WHERE id=1").fetchone()
    if row:
        return row
    key = make_license_key()
    recovery = make_recovery_code()
    fp = device_fingerprint()
    conn.execute("INSERT INTO workshop_license(id,workshop_name,license_key,recovery_hash,device_fingerprint,status) VALUES(1,?,?,?,?,?)",
                 ("My Workshop", key, generate_password_hash(recovery), fp, "Active"))
    conn.commit()
    return conn.execute("SELECT * FROM workshop_license WHERE id=1").fetchone()

def installation_status(conn):
    row = ensure_installation_license(conn)
    return row, compare_device(row["device_fingerprint"])

def compare_device(stored):
    return bool(stored and hmac.compare_digest(stored, device_fingerprint()))

def license_blocked_response():
    return render_template("license_blocked.html"), 403


def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def normalize_reg(value):
    value = re.sub(r"\s+", "", (value or "").upper())
    if not re.fullmatch(r"[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{1,4}", value):
        raise ValueError("Enter a valid vehicle registration number, e.g. MH21SB1111.")
    return value


def safe_float(value, default=0.0, minimum=0.0):
    try:
        return max(minimum, float(value))
    except (TypeError, ValueError):
        return default


def safe_int(value, default=0, minimum=0, maximum=None):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    if maximum is not None:
        n = min(n, maximum)
    return max(minimum, n)


def ensure_column(conn, table, column, definition):
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def hash_existing_passwords(conn):
    rows = conn.execute("SELECT id,password FROM users").fetchall()
    for row in rows:
        password = row["password"] or ""
        if not password.startswith("pbkdf2:") and not password.startswith("scrypt:"):
            conn.execute("UPDATE users SET password=? WHERE id=?", (generate_password_hash(password), row["id"]))


def init_db():
    # Refuse to initialize an invalid database: never let startup mutate a damaged file.
    if DB_PATH.exists() and DB_PATH.stat().st_size:
        try:
            with DB_PATH.open("rb") as fh:
                header = fh.read(16)
            if header != b"SQLite format 3\x00":
                raise RuntimeError(f"Database file is not a valid SQLite database: {DB_PATH}. Keep this file unchanged, make a copy, and select a verified working VSMS database using VSMS_DB_PATH.")
            probe_uri = urllib.parse.quote(DB_PATH.as_posix(), safe="/:")
            probe = sqlite3.connect(f"file:{probe_uri}?mode=ro", uri=True, timeout=5)
            integrity = probe.execute("PRAGMA integrity_check").fetchone()
            probe.close()
            if not integrity or integrity[0] != "ok":
                raise RuntimeError(f"Database integrity check failed for {DB_PATH}: {integrity[0] if integrity else 'no result'}. Keep this file unchanged and restore a verified backup.")
        except sqlite3.DatabaseError as exc:
            raise RuntimeError(f"Database is unreadable: {DB_PATH}. Original data was not intentionally overwritten; verify a backup before recovery.") from exc
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin','customer')),
        phone TEXT DEFAULT '',
        status TEXT DEFAULT 'Active',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS vehicles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        reg_no TEXT UNIQUE NOT NULL,
        make TEXT NOT NULL,
        model TEXT NOT NULL,
        year INTEGER,
        fuel TEXT DEFAULT 'Petrol',
        color TEXT DEFAULT '',
        chassis_number TEXT DEFAULT '',
        engine_number TEXT DEFAULT '',
        FOREIGN KEY(customer_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS mechanics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, phone TEXT DEFAULT '', email TEXT DEFAULT '',
        specialization TEXT DEFAULT '', status TEXT DEFAULT 'Available', created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, part_no TEXT DEFAULT '', category TEXT DEFAULT '',
        stock INTEGER DEFAULT 0, min_stock INTEGER DEFAULT 5, supplier TEXT DEFAULT '', price REAL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL, vehicle_id INTEGER NOT NULL, service TEXT NOT NULL,
        appointment_date TEXT NOT NULL, mechanic_id INTEGER, priority TEXT DEFAULT 'Medium',
        status TEXT DEFAULT 'Pending', notes TEXT DEFAULT '', amount REAL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(customer_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
        FOREIGN KEY(mechanic_id) REFERENCES mechanics(id) ON DELETE SET NULL
    );
    CREATE TABLE IF NOT EXISTS job_cards (
        id INTEGER PRIMARY KEY AUTOINCREMENT, appointment_id INTEGER NOT NULL UNIQUE,
        job_number TEXT UNIQUE NOT NULL, mechanic_id INTEGER, inspection_notes TEXT DEFAULT '',
        work_performed TEXT DEFAULT '', parts_used TEXT DEFAULT '', labour_hours REAL DEFAULT 0,
        estimated_cost REAL DEFAULT 0, status TEXT DEFAULT 'Assigned', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(appointment_id) REFERENCES appointments(id) ON DELETE CASCADE,
        FOREIGN KEY(mechanic_id) REFERENCES mechanics(id) ON DELETE SET NULL
    );
    CREATE TABLE IF NOT EXISTS invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT, appointment_id INTEGER NOT NULL UNIQUE,
        invoice_no TEXT UNIQUE NOT NULL, subtotal REAL DEFAULT 0, tax REAL DEFAULT 0,
        discount REAL DEFAULT 0, total REAL DEFAULT 0, payment_status TEXT DEFAULT 'Pending',
        gateway_order_id TEXT DEFAULT '', payment_id TEXT DEFAULT '', issued_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_id INTEGER NOT NULL, customer_id INTEGER NOT NULL,
        transaction_id TEXT UNIQUE NOT NULL, gateway_payment_id TEXT DEFAULT '', method TEXT NOT NULL,
        amount REAL NOT NULL, status TEXT NOT NULL, paid_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(invoice_id) REFERENCES invoices(id) ON DELETE CASCADE,
        FOREIGN KEY(customer_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL, appointment_id INTEGER,
        rating INTEGER NOT NULL, message TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(customer_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(appointment_id) REFERENCES appointments(id) ON DELETE SET NULL
    );
    CREATE TABLE IF NOT EXISTS workshop_license (
        id INTEGER PRIMARY KEY CHECK(id=1),
        workshop_name TEXT NOT NULL DEFAULT 'My Workshop',
        license_key TEXT UNIQUE NOT NULL,
        recovery_hash TEXT NOT NULL,
        device_fingerprint TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Active',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS workshop_settings (
        id INTEGER PRIMARY KEY CHECK(id=1),
        daily_capacity INTEGER NOT NULL DEFAULT 5,
        work_days TEXT NOT NULL DEFAULT '0,1,2,3,4,5',
        language TEXT NOT NULL DEFAULT 'en'
    );
    CREATE TABLE IF NOT EXISTS workshop_closures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        closed_date TEXT UNIQUE NOT NULL,
        reason TEXT DEFAULT 'Workshop unavailable',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS service_catalog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT DEFAULT '',
        price REAL NOT NULL DEFAULT 0,
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, channel TEXT NOT NULL, recipient TEXT DEFAULT '',
        event_type TEXT NOT NULL, message TEXT NOT NULL, status TEXT NOT NULL,
        provider_id TEXT DEFAULT '', error_message TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)
    ensure_column(conn, "users", "phone", "TEXT DEFAULT ''")
    ensure_column(conn, "users", "status", "TEXT DEFAULT 'Active'")
    ensure_column(conn, "vehicles", "chassis_number", "TEXT DEFAULT ''")
    ensure_column(conn, "vehicles", "engine_number", "TEXT DEFAULT ''")
    ensure_column(conn, "mechanics", "email", "TEXT DEFAULT ''")
    ensure_column(conn, "invoices", "discount", "REAL DEFAULT 0")
    ensure_column(conn, "invoices", "gateway_order_id", "TEXT DEFAULT ''")
    ensure_column(conn, "invoices", "payment_id", "TEXT DEFAULT ''")
    ensure_column(conn, "payments", "gateway_payment_id", "TEXT DEFAULT ''")
    ensure_column(conn, "appointments", "updated_at", "TEXT DEFAULT CURRENT_TIMESTAMP")
    ensure_column(conn, "appointments", "required_by", "TEXT DEFAULT ''")
    ensure_column(conn, "appointments", "actual_service_date", "TEXT DEFAULT ''")
    ensure_column(conn, "appointments", "booking_advance", "REAL DEFAULT 1000")
    ensure_column(conn, "appointments", "advance_paid", "REAL DEFAULT 0")
    ensure_column(conn, "invoices", "advance_due", "REAL DEFAULT 1000")
    ensure_column(conn, "invoices", "advance_paid", "REAL DEFAULT 0")
    ensure_column(conn, "invoices", "receipt_no", "TEXT DEFAULT ''")

    # Safe one-time backfill for databases created before advance/balance payments.
    # Never reset an existing non-zero advance_paid value. Reconcile legacy invoices
    # from successful payment records so customers are not charged twice after upgrade.
    conn.execute("""
        UPDATE invoices
           SET advance_paid = CASE
               WHEN COALESCE((SELECT SUM(p.amount) FROM payments p
                               WHERE p.invoice_id=invoices.id AND p.status='Success'), 0) > 0
               THEN (SELECT ROUND(SUM(p.amount), 2) FROM payments p
                     WHERE p.invoice_id=invoices.id AND p.status='Success')
               WHEN payment_status='Paid' THEN COALESCE(total, 0)
               ELSE 0
           END
         WHERE COALESCE(advance_paid, 0)=0
    """)
    conn.execute("""
        UPDATE invoices
           SET payment_status = CASE
               WHEN COALESCE(advance_paid, 0) >= COALESCE(total, 0)-0.01 THEN 'Paid'
               WHEN COALESCE(advance_paid, 0) > 0 THEN 'Partially Paid'
               ELSE COALESCE(payment_status, 'Pending')
           END
         WHERE COALESCE(advance_paid, 0) > 0
    """)
    hash_existing_passwords(conn)
    ensure_installation_license(conn)
    conn.execute("INSERT OR IGNORE INTO workshop_settings(id,daily_capacity,work_days,language) VALUES(1,5,'0,1,2,3,4,5','en')")
    for name, desc, price in SERVICE_CATALOG_DEFAULTS:
        conn.execute("INSERT OR IGNORE INTO service_catalog(name,description,price,active) VALUES(?,?,?,1)",(name,desc,price))
    conn.commit(); conn.close()


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = token_urlsafe(32)
    return session["csrf_token"]


def csrf_valid(value):
    expected = session.get("csrf_token", "")
    return bool(value and expected and hmac.compare_digest(value, expected))


def password_ok(password):
    return bool(password and len(password) >= 8 and re.search(r"[A-Za-z]", password) and re.search(r"\d", password))


def valid_email(email):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""))


def rate_limited(key, limit=8, window=300):
    now = time.time(); hits = LOGIN_BUCKET.get(key, [])
    hits = [t for t in hits if now - t < window]
    LOGIN_BUCKET[key] = hits
    if len(hits) >= limit:
        return True
    hits.append(now); LOGIN_BUCKET[key] = hits
    return False


@app.before_request
def security_guard():
    # Mobile API authenticates with bearer tokens, not browser CSRF sessions.
    if request.path.startswith("/api/mobile/"):
        return None

    # Ensure every browser session has a CSRF nonce before any form is rendered.
    # This also makes the token available consistently on fresh browser tabs.
    if "csrf_token" not in session:
        session["csrf_token"] = token_urlsafe(32)

    if request.method == "POST" and request.endpoint not in {"login"}:
        token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not csrf_valid(token):
            if request.path.startswith("/api/"):
                return jsonify(error="CSRF validation failed."), 400
            # Public auth forms can be opened in a stale browser tab after a
            # server restart. Refresh the form instead of leaving the user on
            # an "expired token" dead end. The token itself is still required.
            if request.endpoint in {"register"}:
                session["csrf_token"] = token_urlsafe(32)
                response = redirect(url_for("register", csrf_refresh="1"))
                response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
                return response
            flash("Security token expired. Please retry the action.", "error")
            return redirect(request.referrer or url_for("dashboard"))


@app.context_processor
def globals_processor():
    lang = session.get("language", "en")
    def tr(label):
        return UI_TRANSLATIONS.get(lang, {}).get(label, label)
    return {"now": datetime.now(), "current_user": session.get("name"), "role": session.get("role"), "csrf_token": csrf_token, "tr": tr, "active_language": lang, "languages": LANGUAGES}

@app.after_request
def auth_cache_headers(response):
    if request.endpoint in {"login", "register"}:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") == "admin":
            conn = db(); row = ensure_installation_license(conn); ok = compare_device(row["device_fingerprint"]); conn.close()
            if not ok:
                session.clear(); return license_blocked_response()
        if session.get("role") != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper


def customer_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "customer":
            flash("Customer access required.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper


def valid_service(name):
    return bool(name and name in {x[0] for x in SERVICES})


def get_service_catalog(conn, active_only=False):
    sql = "SELECT * FROM service_catalog" + (" WHERE active=1" if active_only else "") + " ORDER BY name"
    return conn.execute(sql).fetchall()


def service_price(conn, name):
    row = conn.execute("SELECT price FROM service_catalog WHERE name=? AND active=1", (name,)).fetchone()
    return float(row["price"]) if row else 0.0


def get_workshop_settings(conn):
    row = conn.execute("SELECT * FROM workshop_settings WHERE id=1").fetchone()
    if not row:
        conn.execute("INSERT INTO workshop_settings(id,daily_capacity,work_days,language) VALUES(1,5,'0,1,2,3,4,5','en')")
        conn.commit(); row = conn.execute("SELECT * FROM workshop_settings WHERE id=1").fetchone()
    return row


def availability_for_date(conn, date_str):
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return {"available": False, "reason": "Invalid date", "booked": 0, "capacity": 0}
    settings = get_workshop_settings(conn)
    work_days = {int(x) for x in (settings["work_days"] or "").split(",") if x.strip().isdigit()}
    if d.weekday() not in work_days:
        return {"available": False, "reason": "Workshop is closed on this weekday.", "booked": 0, "capacity": int(settings["daily_capacity"])}
    closure = conn.execute("SELECT reason FROM workshop_closures WHERE closed_date=?", (date_str,)).fetchone()
    if closure:
        return {"available": False, "reason": closure["reason"] or "Workshop unavailable.", "booked": 0, "capacity": int(settings["daily_capacity"])}
    booked = conn.execute("""SELECT COUNT(*) c FROM appointments
        WHERE status NOT IN ('Cancelled','Pending')
          AND (status!='Payment Pending' OR datetime(created_at)>=datetime('now','-30 minutes'))
          AND ((COALESCE(actual_service_date,'')!='' AND actual_service_date=?)
            OR (COALESCE(actual_service_date,'')='' AND status NOT IN ('Payment Pending','Pending','Cancelled') AND substr(appointment_date,1,10)=?))""", (date_str,date_str)).fetchone()["c"]
    capacity = int(settings["daily_capacity"])
    return {"available": booked < capacity, "reason": "Available" if booked < capacity else "Daily capacity is full.", "booked": booked, "capacity": capacity}


def availability_for_slot(conn, date_str, time_str, exclude_id=None):
    """Validate working day, daily capacity and exclusive appointment time."""
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        slot = datetime.strptime(time_str or "09:00", "%H:%M").strftime("%H:%M")
    except (ValueError, TypeError):
        return {"available": False, "slot_available": False, "reason": "Choose a valid date and service time.", "booked": 0, "capacity": 0}
    settings = get_workshop_settings(conn)
    capacity = int(settings["daily_capacity"])
    work_days = {int(x) for x in (settings["work_days"] or "").split(",") if x.strip().isdigit()}
    if d.weekday() not in work_days:
        return {"available": False, "slot_available": False, "reason": "Workshop is closed on this weekday.", "booked": 0, "capacity": capacity}
    closure = conn.execute("SELECT reason FROM workshop_closures WHERE closed_date=?", (date_str,)).fetchone()
    if closure:
        return {"available": False, "slot_available": False, "reason": closure["reason"] or "Workshop unavailable.", "booked": 0, "capacity": capacity}
    day_sql = "SELECT COUNT(*) c FROM appointments WHERE status NOT IN ('Cancelled','Pending') AND (status!='Payment Pending' OR datetime(created_at)>=datetime('now','-30 minutes')) AND ((COALESCE(actual_service_date,'')!='' AND actual_service_date=?) OR (COALESCE(actual_service_date,'')='' AND status NOT IN ('Payment Pending','Pending','Cancelled') AND substr(appointment_date,1,10)=?))"
    day_params = [date_str, date_str]
    slot_sql = day_sql + " AND substr(appointment_date,12,5)=?"
    slot_params = [date_str, date_str, slot]
    if exclude_id is not None:
        day_sql += " AND id<>?"; day_params.append(exclude_id)
        slot_sql += " AND id<>?"; slot_params.append(exclude_id)
    booked = conn.execute(day_sql, day_params).fetchone()["c"]
    if booked >= capacity:
        return {"available": False, "slot_available": False, "reason": "Daily capacity is full.", "booked": booked, "capacity": capacity, "time": slot}
    slot_booked = conn.execute(slot_sql, slot_params).fetchone()["c"]
    if slot_booked:
        return {"available": False, "slot_available": False, "reason": "This time is already booked. Please choose another time or date.", "booked": booked, "capacity": capacity, "slot_booked": slot_booked, "time": slot}
    return {"available": True, "slot_available": True, "reason": "Available", "booked": booked, "capacity": capacity, "time": slot}


def get_owned_vehicle(conn, vehicle_id, customer_id):
    return conn.execute("SELECT * FROM vehicles WHERE id=? AND customer_id=?", (vehicle_id, customer_id)).fetchone()


def normalize_phone(phone):
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        return "+91" + digits
    if phone and phone.strip().startswith("+"):
        return "+" + digits
    return ("+" + digits) if digits else ""


def log_notification(conn, user_id, channel, recipient, event_type, message, status, provider_id="", error_message=""):
    conn.execute("INSERT INTO notifications(user_id,channel,recipient,event_type,message,status,provider_id,error_message) VALUES(?,?,?,?,?,?,?,?)", (user_id,channel,recipient,event_type,message,status,provider_id,error_message))


def send_twilio(channel, to_phone, body):
    if not (TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN):
        return False, "Twilio credentials are not configured."
    recipient = normalize_phone(to_phone)
    if not recipient:
        return False, "Customer phone number is missing or invalid."
    from_number = TWILIO_SMS_FROM if channel == "sms" else TWILIO_WHATSAPP_FROM
    if not from_number:
        return False, f"Twilio {channel} sender is not configured."
    to_value = recipient if channel == "sms" else (recipient if recipient.startswith("whatsapp:") else "whatsapp:" + recipient)
    from_value = from_number if channel == "sms" else (from_number if from_number.startswith("whatsapp:") else "whatsapp:" + from_number)
    endpoint = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json"
    fields = {"To": to_value, "From": from_value}
    if channel == "whatsapp" and TWILIO_WHATSAPP_CONTENT_SID:
        # Production-initiated WhatsApp notifications should use an approved template.
        fields["ContentSid"] = TWILIO_WHATSAPP_CONTENT_SID
        fields["ContentVariables"] = json.dumps({"1": "VSMS", "2": body[:900]})
    else:
        fields["Body"] = body
    payload = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(endpoint, data=payload, method="POST")
    token = base64.b64encode(f"{TWILIO_ACCOUNT_SID}:{TWILIO_AUTH_TOKEN}".encode()).decode()
    req.add_header("Authorization", "Basic " + token); req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return True, data.get("sid", "")

    except urllib.error.HTTPError as exc:
        try:
            error_body = exc.read().decode("utf-8", errors="replace")
            data = json.loads(error_body)
            code = data.get("code", "unknown")
            message = data.get("message", "Unknown Twilio error")
            return False, f"Twilio HTTP {exc.code}, code={code}: {message}"
        except Exception:
            return False, f"Twilio HTTP {exc.code}: response could not be parsed"

    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:300]}"


def send_email_notification(
    to_email, subject, body, attachment_bytes=None, attachment_filename=None
):
    """Send an email via configured SMTP, optionally attaching a PDF receipt."""
    if not VSMS_EMAIL_ENABLED:
        return False, "Email notifications are disabled (set VSMS_EMAIL_ENABLED=1)."
    if not (VSMS_EMAIL_FROM and VSMS_EMAIL_PASSWORD):
        return False, "Email sender or SMTP app password is not configured."
    if not to_email or "@" not in str(to_email):
        return False, "Customer email address is missing or invalid."

    msg = EmailMessage()
    msg["From"] = VSMS_EMAIL_FROM
    msg["To"] = str(to_email).strip()
    msg["Subject"] = subject
    msg.set_content(body)

    if attachment_bytes is not None:
        msg.add_attachment(
            attachment_bytes,
            maintype="application",
            subtype="pdf",
            filename=attachment_filename or "VSMS_Payment_Receipt.pdf",
        )

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(VSMS_EMAIL_HOST, VSMS_EMAIL_PORT, timeout=20) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(VSMS_EMAIL_FROM, VSMS_EMAIL_PASSWORD.replace(" ", ""))
            server.send_message(msg)
        detail = "SMTP accepted message with PDF attachment" if attachment_bytes is not None else "SMTP accepted message"
        return True, detail
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:250]}"


def send_customer_notification(user, event_type, message, invoice_id=None):
    """Send configured customer notifications and attach a receipt for payment success."""
    if not user:
        return

    conn = db()
    try:
        # Keep the existing SMS and WhatsApp behavior.
        for channel in ("sms", "whatsapp"):
            ok, detail = send_twilio(channel, user["phone"], message)
            configured = bool(
                TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and
                (TWILIO_SMS_FROM if channel == "sms" else TWILIO_WHATSAPP_FROM)
            )
            state = "Sent" if ok else ("Failed" if configured else "Not configured")
            log_notification(
                conn, user["id"], channel, normalize_phone(user["phone"]),
                event_type, message, state, detail if ok else "", "" if ok else detail
            )

        attachment_bytes = None
        attachment_filename = None
        pdf_note = ""

        if event_type == "payment_success" and invoice_id is not None:
            try:
                from reportlab.lib.pagesizes import A4
                from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
                from reportlab.lib import colors
                from reportlab.lib.styles import getSampleStyleSheet
                from reportlab.lib.units import mm

                row = conn.execute("""
                    SELECT i.*, a.service, a.customer_id, a.actual_service_date,
                           v.reg_no, v.make || ' ' || v.model AS vehicle,
                           u.name AS customer
                    FROM invoices i
                    JOIN appointments a ON a.id = i.appointment_id
                    JOIN vehicles v ON v.id = a.vehicle_id
                    JOIN users u ON u.id = a.customer_id
                    WHERE i.id = ? AND a.customer_id = ?
                """, (invoice_id, user["id"])).fetchone()
                if not row:
                    raise ValueError("Invoice not found for this customer.")

                payments = conn.execute("""
                    SELECT transaction_id, gateway_payment_id, method, amount, paid_at
                    FROM payments WHERE invoice_id = ? AND status = 'Success' ORDER BY id
                """, (invoice_id,)).fetchall()
                workshop = workshop_name(conn)
                out = io.BytesIO()
                styles = getSampleStyleSheet()
                doc = SimpleDocTemplate(
                    out, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
                    topMargin=16 * mm, bottomMargin=16 * mm
                )
                story = [
                    Paragraph(workshop, styles["Title"]),
                    Paragraph("VEHICLE SERVICE PAYMENT RECEIPT", styles["Heading2"]),
                    Spacer(1, 8),
                ]
                data = [
                    ["Receipt No.", row["receipt_no"] or row["invoice_no"], "Invoice No.", row["invoice_no"]],
                    ["Customer", row["customer"], "Vehicle", f'{row["reg_no"]} - {row["vehicle"]}'],
                    ["Service", row["service"], "Status", row["payment_status"]],
                    ["Total", f'INR {float(row["total"]):,.2f}', "Advance Paid", f'INR {float(row["advance_paid"] or 0):,.2f}'],
                    ["Balance", f'INR {max(0, float(row["total"]) - float(row["advance_paid"] or 0)):,.2f}', "Service Date", row["actual_service_date"] or "-"],
                ]
                table = Table(data, colWidths=[30 * mm, 55 * mm, 30 * mm, 55 * mm])
                table.setStyle(TableStyle([
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dbe3ef")),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f4f7fb")),
                    ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f4f7fb")),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                ]))
                story.extend([table, Spacer(1, 12), Paragraph("Payments", styles["Heading3"])])
                payment_data = [["Transaction", "Gateway Payment", "Method", "Amount", "Date"]]
                for payment in payments:
                    payment_data.append([
                        payment["transaction_id"] or "-", payment["gateway_payment_id"] or "-",
                        payment["method"] or "-", f'INR {float(payment["amount"]):,.2f}',
                        str(payment["paid_at"] or "-"),
                    ])
                payment_table = Table(payment_data, colWidths=[35 * mm, 40 * mm, 25 * mm, 25 * mm, 45 * mm])
                payment_table.setStyle(TableStyle([
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dbe3ef")),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#edf3ff")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]))
                story.extend([
                    payment_table, Spacer(1, 18),
                    Paragraph("Thank you for choosing " + workshop + ". Keep this receipt for your records.", styles["Normal"]),
                ])
                doc.build(story)
                attachment_bytes = out.getvalue()
                attachment_filename = f'{row["receipt_no"] or row["invoice_no"]}.pdf'
                if not attachment_bytes.startswith(b"%PDF-"):
                    raise ValueError("Generated receipt does not appear to be a valid PDF.")
                pdf_note = " PDF receipt attached."
            except Exception as exc:
                app.logger.exception("PDF attachment generation failed for invoice %s", invoice_id)
                pdf_note = f" PDF attachment failed: {type(exc).__name__}: {str(exc)[:150]}"

        email_subject = f"VSMS {event_type.replace('_', ' ').title()}"
        email_ok, email_detail = send_email_notification(
            user["email"], email_subject, message,
            attachment_bytes=attachment_bytes,
            attachment_filename=attachment_filename,
        )
        if email_ok and pdf_note:
            email_detail += pdf_note
        email_configured = bool(VSMS_EMAIL_ENABLED and VSMS_EMAIL_FROM and VSMS_EMAIL_PASSWORD)
        email_state = "Sent" if email_ok else ("Failed" if email_configured else "Not configured")
        log_notification(
            conn, user["id"], "email", str(user["email"] or ""), event_type,
            message, email_state, email_detail if email_ok else "", "" if email_ok else email_detail,
        )
        conn.commit()
    finally:
        conn.close()

def workshop_name(conn):
    row = ensure_installation_license(conn)
    return row["workshop_name"]


def create_invoice(conn, appointment_id, amount):
    amount = round(max(0, float(amount)), 2)
    if amount <= 0: return None
    subtotal = round(amount / 1.18, 2); tax = round(amount - subtotal, 2)
    existing = conn.execute("SELECT id FROM invoices WHERE appointment_id=?", (appointment_id,)).fetchone()
    if existing:
        conn.execute("UPDATE invoices SET subtotal=?,tax=?,total=?,advance_due=?,advance_paid=COALESCE(advance_paid,0) WHERE id=?", (subtotal,tax,amount,min(ADVANCE_AMOUNT, amount),existing["id"]))
        return existing["id"]
    number = f"INV-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
    receipt = f"REC-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
    cur = conn.execute("INSERT INTO invoices(appointment_id,invoice_no,subtotal,tax,total,payment_status,advance_due,advance_paid,receipt_no) VALUES(?,?,?,?,?,?,?,?,?)", (appointment_id,number,subtotal,tax,amount,"Pending",min(ADVANCE_AMOUNT,amount),0,receipt))
    return cur.lastrowid


@app.route("/")
def index():
    return redirect(url_for("dashboard")) if session.get("user_id") else render_template("landing.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    license_mismatch = False
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower(); password = request.form.get("password", "")
        if rate_limited(f"login:{request.remote_addr}:{email}"):
            flash("Too many login attempts. Please try again later.", "error")
            return render_template("login.html"), 429
        conn = db(); license_row = ensure_installation_license(conn)
        license_mismatch = not compare_device(license_row["device_fingerprint"])
        user = conn.execute("SELECT * FROM users WHERE lower(email)=? AND status='Active'", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            if license_mismatch and user["role"] == "admin":
                recovery = request.form.get("recovery_code", "").strip()
                if recovery and check_password_hash(license_row["recovery_hash"], recovery):
                    conn.execute("UPDATE workshop_license SET device_fingerprint=?, updated_at=CURRENT_TIMESTAMP WHERE id=1", (device_fingerprint(),))
                    conn.commit(); license_mismatch = False
                else:
                    conn.close(); flash("This administrator account is locked to another workshop computer. Enter the Installation Recovery Code to securely re-bind this installation.", "error")
                    return render_template("login.html", license_mismatch=True), 403
            session.clear(); session.permanent = True
            session["user_id"] = user["id"]; session["name"] = user["name"]; session["email"] = user["email"]; session["role"] = user["role"]; csrf_token()
            conn.close()
            next_url = request.args.get("next") or url_for("dashboard")
            if not next_url.startswith("/") or next_url.startswith("//"): next_url = url_for("dashboard")
            return redirect(next_url)
        conn.close()
        flash("Invalid email or password.", "error")
    return render_template("login.html", license_mismatch=license_mismatch)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); phone=request.form.get("phone","").strip(); password=request.form.get("password",""); confirm=request.form.get("confirm_password",""); role=request.form.get("role","customer")
        if role not in ("customer","admin"): role="customer"
        phone_clean=re.sub(r"[\s()-]", "", phone)
        if not name or len(name) < 2 or not valid_email(email): flash("Enter a valid name and email.","error")
        elif not re.fullmatch(r"(?:\+91)?[6-9]\d{9}", phone_clean): flash("Enter a valid Indian mobile number so booking/payment updates can reach you.","error")
        elif not password_ok(password): flash("Password must be at least 8 characters and contain letters and numbers.","error")
        elif password != confirm: flash("Passwords do not match.","error")
        else:
            conn=db()
            try:
                conn.execute("INSERT INTO users(name,email,password,role,phone) VALUES(?,?,?,?,?)",(name,email,generate_password_hash(password),role,normalize_phone(phone))); conn.commit(); user=conn.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone(); conn.close(); send_customer_notification(user,"registration",f"Welcome to VSMS! Your customer account has been registered successfully. You can now book and track vehicle service."); flash("Registration successful. You can now sign in. A welcome SMS/WhatsApp is sent when notification provider is configured.","success"); return redirect(url_for("login"))
            except sqlite3.IntegrityError: flash("This email is already registered.","error")
            finally: conn.close()
    return render_template("register.html")


@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard(): return redirect(url_for("admin_dashboard" if session["role"]=="admin" else "customer_dashboard"))


@app.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    conn=db(); stats={
        "customers":conn.execute("SELECT COUNT(*) c FROM users WHERE role='customer'").fetchone()["c"],
        "vehicles":conn.execute("SELECT COUNT(*) c FROM vehicles").fetchone()["c"],
        "appointments":conn.execute("SELECT COUNT(*) c FROM appointments").fetchone()["c"],
        "mechanics":conn.execute("SELECT COUNT(*) c FROM mechanics").fetchone()["c"],
        "parts":conn.execute("SELECT COUNT(*) c FROM inventory").fetchone()["c"],
        "revenue":conn.execute("SELECT COALESCE(SUM(total),0) t FROM invoices WHERE payment_status='Paid'").fetchone()["t"],
        "active":conn.execute("SELECT COUNT(*) c FROM appointments WHERE status IN ('Pending','Approved','Repair Started')").fetchone()["c"]}
    low_stock=conn.execute("SELECT * FROM inventory WHERE stock<min_stock ORDER BY stock").fetchall()
    recent=conn.execute("SELECT a.*,u.name customer,v.reg_no,v.make||' '||v.model vehicle,m.name mechanic FROM appointments a JOIN users u ON u.id=a.customer_id JOIN vehicles v ON v.id=a.vehicle_id LEFT JOIN mechanics m ON m.id=a.mechanic_id ORDER BY a.id DESC LIMIT 10").fetchall()
    status_counts=conn.execute("SELECT status,COUNT(*) count FROM appointments GROUP BY status ORDER BY count DESC").fetchall()
    revenue=conn.execute("SELECT substr(issued_at,1,7) month,ROUND(SUM(total),2) total FROM invoices WHERE payment_status='Paid' GROUP BY substr(issued_at,1,7) ORDER BY month DESC LIMIT 6").fetchall()[::-1]
    service_counts=conn.execute("SELECT service,COUNT(*) count FROM appointments GROUP BY service ORDER BY count DESC LIMIT 6").fetchall()
    conn.close(); return render_template("admin_dashboard.html",stats=stats,low_stock=low_stock,recent=recent,status_counts=status_counts,revenue=revenue,service_counts=service_counts)


@app.route("/customer")
@login_required
@customer_required
def customer_dashboard():
    conn=db(); cid=session["user_id"]
    vehicles=conn.execute("SELECT * FROM vehicles WHERE customer_id=? ORDER BY id DESC",(cid,)).fetchall()
    appointments=conn.execute("SELECT a.*,v.reg_no,v.make||' '||v.model vehicle,m.name mechanic FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id LEFT JOIN mechanics m ON m.id=a.mechanic_id WHERE a.customer_id=? ORDER BY a.id DESC",(cid,)).fetchall()
    invoices=conn.execute("SELECT i.*,a.service,v.reg_no FROM invoices i JOIN appointments a ON a.id=i.appointment_id JOIN vehicles v ON v.id=a.vehicle_id WHERE a.customer_id=? ORDER BY i.id DESC",(cid,)).fetchall()
    active=next((a for a in appointments if a["status"] in ("Pending","Approved","Repair Started")),None); conn.close()
    return render_template("customer_dashboard.html",vehicles=vehicles,appointments=appointments,invoices=invoices,active=active)


@app.route("/admin/customers")
@login_required
@admin_required
def customers():
    conn=db(); rows=conn.execute("SELECT u.*,COUNT(v.id) vehicle_count FROM users u LEFT JOIN vehicles v ON v.customer_id=u.id WHERE u.role='customer' GROUP BY u.id ORDER BY u.id DESC").fetchall(); conn.close(); return render_template("customers.html",rows=rows)


@app.route("/admin/customers/add",methods=["POST"])
@login_required
@admin_required
def add_customer():
    name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); phone=request.form.get("phone","").strip(); password=request.form.get("password","")
    if not name or not valid_email(email) or not password_ok(password): flash("Enter valid customer details and a strong password.","error"); return redirect(url_for("customers"))
    conn=db()
    try: conn.execute("INSERT INTO users(name,email,password,role,phone) VALUES(?,?,?,?,?)",(name,email,generate_password_hash(password),"customer",phone)); conn.commit(); flash("Customer created successfully.","success")
    except sqlite3.IntegrityError: flash("That email is already registered.","error")
    finally: conn.close()
    return redirect(url_for("customers"))


@app.route("/admin/vehicles")
@login_required
@admin_required
def admin_vehicles():
    conn=db(); rows=conn.execute("SELECT v.*,u.name customer FROM vehicles v JOIN users u ON u.id=v.customer_id ORDER BY v.id DESC").fetchall(); customers_rows=conn.execute("SELECT id,name FROM users WHERE role='customer' ORDER BY name").fetchall(); conn.close(); return render_template("vehicles.html",rows=rows,customers=customers_rows,admin=True)


@app.route("/vehicles")
@login_required
def my_vehicles():
    if session["role"]=="admin": return redirect(url_for("admin_vehicles"))
    conn=db(); rows=conn.execute("SELECT * FROM vehicles WHERE customer_id=? ORDER BY id DESC",(session["user_id"],)).fetchall(); conn.close(); return render_template("vehicles.html",rows=rows,customers=[],admin=False)


def insert_vehicle(form):
    reg=normalize_reg(form.get("reg_no")); make=form.get("make","").strip(); model=form.get("model","").strip()
    if not make or not model: raise ValueError("Vehicle make and model are required.")
    year=safe_int(form.get("year"),minimum=1990,maximum=datetime.now().year+1) if form.get("year") else None
    return reg,make,model,year,form.get("fuel","Petrol"),form.get("color","").strip(),form.get("chassis_number","").strip(),form.get("engine_number","").strip()


@app.route("/admin/vehicles/add",methods=["POST"])
@login_required
@admin_required
def add_vehicle():
    try:
        data=insert_vehicle(request.form); customer_id=int(request.form["customer_id"]); conn=db()
        if not conn.execute("SELECT id FROM users WHERE id=? AND role='customer' AND status='Active'",(customer_id,)).fetchone(): raise ValueError("Invalid customer selected.")
        conn.execute("INSERT INTO vehicles(customer_id,reg_no,make,model,year,fuel,color,chassis_number,engine_number) VALUES(?,?,?,?,?,?,?,?,?)",(customer_id,*data)); conn.commit(); conn.close(); flash("Vehicle added successfully.","success")
    except ValueError as e: flash(str(e),"error")
    except (sqlite3.IntegrityError,KeyError): flash("Registration number already exists or customer is invalid.","error")
    return redirect(url_for("admin_vehicles"))


@app.route("/vehicles/add",methods=["POST"])
@login_required
@customer_required
def customer_add_vehicle():
    try:
        data=insert_vehicle(request.form); conn=db(); conn.execute("INSERT INTO vehicles(customer_id,reg_no,make,model,year,fuel,color,chassis_number,engine_number) VALUES(?,?,?,?,?,?,?,?,?)",(session["user_id"],*data)); conn.commit(); conn.close(); flash("Vehicle registered successfully.","success")
    except ValueError as e: flash(str(e),"error")
    except sqlite3.IntegrityError: flash("Registration number already exists.","error")
    return redirect(url_for("my_vehicles"))


@app.route("/admin/mechanics")
@login_required
@admin_required
def mechanics():
    conn=db(); rows=conn.execute("SELECT * FROM mechanics ORDER BY id DESC").fetchall(); conn.close(); return render_template("mechanics.html",rows=rows)


@app.route("/admin/mechanics/add",methods=["POST"])
@login_required
@admin_required
def add_mechanic():
    name=request.form.get("name","").strip(); phone=request.form.get("phone","").strip(); email=request.form.get("email","").strip(); spec=request.form.get("specialization","").strip(); status=request.form.get("status","Available")
    if not name: flash("Mechanic name is required.","error"); return redirect(url_for("mechanics"))
    conn=db(); conn.execute("INSERT INTO mechanics(name,phone,email,specialization,status) VALUES(?,?,?,?,?)",(name,phone,email,spec,status)); conn.commit(); conn.close(); flash("Mechanic added successfully.","success"); return redirect(url_for("mechanics"))


@app.route("/admin/inventory")
@login_required
@admin_required
def inventory():
    conn=db(); rows=conn.execute("SELECT * FROM inventory ORDER BY CASE WHEN stock<min_stock THEN 0 ELSE 1 END,id DESC").fetchall(); conn.close(); return render_template("inventory.html",rows=rows)


@app.route("/admin/inventory/add",methods=["POST"])
@login_required
@admin_required
def add_inventory():
    name=request.form.get("name","").strip()
    if not name: flash("Part name is required.","error"); return redirect(url_for("inventory"))
    conn=db(); conn.execute("INSERT INTO inventory(name,part_no,category,stock,min_stock,supplier,price) VALUES(?,?,?,?,?,?,?)",(name,request.form.get("part_no","").strip(),request.form.get("category","").strip(),safe_int(request.form.get("stock")),safe_int(request.form.get("min_stock"),5),request.form.get("supplier","").strip(),safe_float(request.form.get("price")))); conn.commit(); conn.close(); flash("Inventory part added successfully.","success"); return redirect(url_for("inventory"))


@app.route("/admin/inventory/<int:item_id>/stock",methods=["POST"])
@login_required
@admin_required
def update_stock(item_id):
    conn=db(); cur=conn.execute("UPDATE inventory SET stock=? WHERE id=?",(safe_int(request.form.get("stock")),item_id)); conn.commit(); conn.close(); flash("Stock updated." if cur.rowcount else "Inventory item not found.","success" if cur.rowcount else "error"); return redirect(url_for("inventory"))


@app.route("/appointments")
@login_required
def appointments():
    status_filter=request.args.get("status", "All")
    service_filter=request.args.get("service", "All")
    date_filter=request.args.get("date", "")
    q=request.args.get("q", "").strip()
    conn=db()
    where=[]; params=[]
    if session["role"]=="admin":
        base="SELECT a.*,u.name customer,v.reg_no,v.make||' '||v.model vehicle,m.name mechanic FROM appointments a JOIN users u ON u.id=a.customer_id JOIN vehicles v ON v.id=a.vehicle_id LEFT JOIN mechanics m ON m.id=a.mechanic_id"
    else:
        base="SELECT a.*,v.reg_no,v.make||' '||v.model vehicle,m.name mechanic FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id LEFT JOIN mechanics m ON m.id=a.mechanic_id"
        where.append("a.customer_id=?"); params.append(session["user_id"])
    if status_filter and status_filter!="All": where.append("a.status=?"); params.append(status_filter)
    if service_filter and service_filter!="All": where.append("a.service=?"); params.append(service_filter)
    if date_filter: where.append("substr(COALESCE(a.actual_service_date,a.appointment_date),1,10)=?"); params.append(date_filter)
    if q:
        where.append("(a.service LIKE ? OR v.reg_no LIKE ? OR v.make||' '||v.model LIKE ? OR u.name LIKE ?)") if session["role"]=="admin" else where.append("(a.service LIKE ? OR v.reg_no LIKE ? OR v.make||' '||v.model LIKE ?)")
        params.extend([f"%{q}%"] * (4 if session["role"]=="admin" else 3))
    sql=base+(" WHERE "+" AND ".join(where) if where else "")+" ORDER BY a.id DESC"
    rows=conn.execute(sql,params).fetchall()
    mechanics_rows=conn.execute("SELECT * FROM mechanics ORDER BY name").fetchall() if session["role"]=="admin" else []
    services=[r["name"] for r in get_service_catalog(conn, active_only=False)]
    conn.close(); return render_template("appointments.html",rows=rows,admin=session["role"]=="admin",mechanics=mechanics_rows,status_filter=status_filter,service_filter=service_filter,date_filter=date_filter,q=q,services=services,statuses=VALID_STATUSES)


@app.route("/admin/appointments/new",methods=["GET","POST"])
@login_required
@admin_required
def admin_add_appointment():
    conn=db(); customers_rows=conn.execute("SELECT id,name FROM users WHERE role='customer' AND status='Active' ORDER BY name").fetchall(); mechanics_rows=conn.execute("SELECT * FROM mechanics WHERE status='Available' ORDER BY name").fetchall(); vehicles_rows=conn.execute("SELECT v.*,u.name customer FROM vehicles v JOIN users u ON u.id=v.customer_id ORDER BY u.name,v.reg_no").fetchall(); service_rows=get_service_catalog(conn,True)
    if request.method=="POST":
        try:
            conn.execute("BEGIN IMMEDIATE")
            customer_id=int(request.form["customer_id"]); vehicle_id=int(request.form["vehicle_id"])
            if not conn.execute("SELECT id FROM users WHERE id=? AND role='customer'",(customer_id,)).fetchone(): raise ValueError("Invalid customer selected.")
            if not conn.execute("SELECT id FROM vehicles WHERE id=? AND customer_id=?",(vehicle_id,customer_id)).fetchone(): raise ValueError("Selected vehicle does not belong to the selected customer.")
            service=request.form.get("service",""); service_row=conn.execute("SELECT * FROM service_catalog WHERE name=? AND active=1",(service,)).fetchone()
            if not service_row: raise ValueError("Please select a valid service.")
            service_date=request.form.get("service_date",""); avail=availability_for_date(conn,service_date)
            if not avail["available"]: raise ValueError(f"{service_date}: {avail['reason']}")
            priority=request.form.get("priority","Medium"); priority=priority if priority in VALID_PRIORITIES else "Medium"
            mechanic_id=request.form.get("mechanic_id") or None; amount=safe_float(request.form.get("amount"),float(service_row["price"]))
            actual=request.form.get("actual_service_date") or service_date; required=request.form.get("required_by") or service_date
            time_value=request.form.get("time") or "09:00"
            slot_result=availability_for_slot(conn, actual, time_value)
            if not slot_result.get("slot_available", False): raise ValueError(slot_result.get("reason", "This service slot is unavailable."))
            appt_dt=service_date+"T"+time_value
            cur=conn.execute("INSERT INTO appointments(customer_id,vehicle_id,service,appointment_date,mechanic_id,priority,status,notes,amount,required_by,actual_service_date,booking_advance,advance_paid) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(customer_id,vehicle_id,service,appt_dt,mechanic_id,priority,"Confirmed",request.form.get("notes","").strip(),amount,required,actual,0,0)); aid=cur.lastrowid; create_invoice(conn,aid,amount); workshop=workshop_name(conn); conn.commit(); user=conn.execute("SELECT * FROM users WHERE id=?",(customer_id,)).fetchone(); conn.close()
            send_customer_notification(user,"booking_created",f"{workshop}: Your service booking for {service} on {actual} has been scheduled. Appointment #{aid}.")
            flash("Appointment created successfully.","success"); return redirect(url_for("appointments"))
        except (ValueError,KeyError,sqlite3.IntegrityError) as e: conn.rollback(); flash(str(e) if isinstance(e,ValueError) else "Unable to create appointment.","error")
    conn.close(); return render_template("admin_add_appointment.html",customers=customers_rows,mechanics=mechanics_rows,vehicles=vehicles_rows,services=[(r["name"],r["description"]) for r in service_rows])


@app.route("/book",methods=["GET","POST"])
@login_required
@customer_required
def book_service():
    conn=db(); vehicles_rows=conn.execute("SELECT * FROM vehicles WHERE customer_id=? ORDER BY reg_no",(session["user_id"],)).fetchall(); mechanics_rows=conn.execute("SELECT * FROM mechanics WHERE status='Available' ORDER BY name").fetchall(); service_rows=get_service_catalog(conn,True); settings=get_workshop_settings(conn)
    if request.method=="POST":
        try:
            conn.execute("BEGIN IMMEDIATE")
            vehicle_id=int(request.form["vehicle_id"])
            if not get_owned_vehicle(conn,vehicle_id,session["user_id"]): raise ValueError("Invalid vehicle selected.")
            service=request.form.get("service",""); service_row=conn.execute("SELECT * FROM service_catalog WHERE name=? AND active=1",(service,)).fetchone()
            if not service_row: raise ValueError("Please select a valid service.")
            service_date=request.form.get("service_date",""); required_by=request.form.get("required_by","") or service_date
            if not service_date: raise ValueError("Please select a preferred service date.")
            if required_by and required_by < service_date: raise ValueError("Required-by date cannot be before the preferred date.")
            if service_date < datetime.now().date().isoformat(): raise ValueError("Preferred service date cannot be in the past.")
            priority=request.form.get("priority","Medium"); priority=priority if priority in VALID_PRIORITIES else "Medium"
            time_value=request.form.get("preferred_time") or "09:00"
            # A requested date may be full/closed. Keep it as a preference and leave the actual date unassigned.
            requested_slot=availability_for_slot(conn, service_date, time_value)
            actual_date=service_date if requested_slot.get("slot_available", False) else ""
            appt_dt=service_date+"T"+time_value
            amount=float(service_row["price"]); advance=min(ADVANCE_AMOUNT,amount)
            cur=conn.execute("INSERT INTO appointments(customer_id,vehicle_id,service,appointment_date,mechanic_id,priority,status,notes,amount,required_by,actual_service_date,booking_advance,advance_paid) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(session["user_id"],vehicle_id,service,appt_dt,request.form.get("mechanic_id") or None,priority,"Payment Pending",request.form.get("notes","").strip(),amount,required_by,actual_date,advance,0)); aid=cur.lastrowid; invoice_id=create_invoice(conn,aid,amount); conn.commit(); conn.close(); return redirect(url_for("pay_invoice",invoice_id=invoice_id,purpose="advance"))
        except (ValueError,KeyError,sqlite3.IntegrityError) as e: conn.rollback(); flash(str(e) if isinstance(e,ValueError) else "Unable to create booking.","error")
    conn.close(); return render_template("book_service.html",vehicles=vehicles_rows,mechanics=mechanics_rows,services=service_rows,settings=settings)


@app.route("/admin/appointments/<int:aid>/status",methods=["POST"])
@login_required
@admin_required
def update_status(aid):
    status=request.form.get("status","Pending")
    if status not in VALID_STATUSES: flash("Invalid appointment status.","error"); return redirect(url_for("appointments"))
    amount=safe_float(request.form.get("amount")); mechanic_id=request.form.get("mechanic_id") or None; actual=request.form.get("actual_service_date","").strip(); required=request.form.get("required_by","").strip(); conn=db(); appointment=conn.execute("SELECT * FROM appointments WHERE id=?",(aid,)).fetchone()
    if not appointment: conn.close(); flash("Appointment not found.","error"); return redirect(url_for("appointments"))
    if mechanic_id and not conn.execute("SELECT id FROM mechanics WHERE id=?",(mechanic_id,)).fetchone(): mechanic_id=None
    current_date=(appointment["actual_service_date"] or "").strip()
    if status in ("Confirmed", "Approved", "Repair Started", "Waiting for Parts", "Completed", "Delivered") and not (actual or current_date):
        conn.close(); flash("Assign an available service date before confirming or starting this appointment.","error"); return redirect(url_for("appointments"))
    needs_slot_validation=bool(actual and (actual != current_date or (appointment["status"] == "Cancelled" and status != "Cancelled")))
    if needs_slot_validation:
        if required and actual > required:
            conn.close(); flash(f"The assigned date {actual} is later than the customer's required-by date {required}. Confirm a new date with the customer first.","error"); return redirect(url_for("appointments"))
        slot_time=(appointment["appointment_date"][11:16] if appointment["appointment_date"] and len(appointment["appointment_date"])>=16 else "09:00")
        slot_result=availability_for_slot(conn,actual,slot_time,exclude_id=aid)
        if not slot_result.get("slot_available",False):
            conn.close(); flash(f"Cannot assign {actual} at {slot_time}: {slot_result['reason']}","error"); return redirect(url_for("appointments"))
    conn.execute("UPDATE appointments SET status=?,amount=CASE WHEN ? > 0 THEN ? ELSE amount END,mechanic_id=?,actual_service_date=COALESCE(NULLIF(?,''),actual_service_date),required_by=COALESCE(NULLIF(?,''),required_by),updated_at=CURRENT_TIMESTAMP WHERE id=?",(status,amount,amount,mechanic_id,actual,required,aid))
    if amount>0: create_invoice(conn,aid,amount)
    user=conn.execute("SELECT u.* FROM users u JOIN appointments a ON a.customer_id=u.id WHERE a.id=?",(aid,)).fetchone(); workshop=workshop_name(conn); conn.commit(); conn.close()
    if user: send_customer_notification(user,"appointment_updated",f"{workshop}: Appointment #{aid} is now {status}. Service date: {actual or appointment['actual_service_date'] or appointment['appointment_date'][:10]}.")
    flash("Appointment updated successfully.","success"); return redirect(url_for("appointments"))


@app.route("/api/availability")
def api_availability():
    date_str=request.args.get("date",""); time_str=request.args.get("time","")
    conn=db(); result=availability_for_slot(conn,date_str,time_str) if time_str else availability_for_date(conn,date_str); conn.close(); return jsonify(result)


@app.route("/api/availability/month")
@login_required
def availability_month():
    month=request.args.get("month",datetime.now().strftime("%Y-%m")); conn=db(); settings=get_workshop_settings(conn); out=[]
    try: first=datetime.strptime(month+"-01","%Y-%m-%d").date()
    except ValueError: return jsonify(error="Invalid month"),400
    for day in range(31):
        try: d=first+timedelta(days=day)
        except Exception: break
        if d.strftime("%Y-%m")!=month: break
        r=availability_for_date(conn,d.isoformat()); out.append({"date":d.isoformat(),**r})
    conn.close(); return jsonify(days=out,settings={"daily_capacity":settings["daily_capacity"],"work_days":settings["work_days"]})


@app.route("/service-history")
@login_required
def service_history(): return redirect(url_for("appointments"))


@app.route("/tracking")
@login_required
@customer_required
def tracking():
    conn=db(); active=conn.execute("SELECT a.*,v.reg_no,v.make||' '||v.model vehicle,m.name mechanic FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id LEFT JOIN mechanics m ON m.id=a.mechanic_id WHERE a.customer_id=? AND a.status IN ('Pending','Approved','Repair Started') ORDER BY a.id DESC LIMIT 1",(session["user_id"],)).fetchone(); conn.close(); return render_template("tracking.html",active=active)


@app.route("/api/tracking/<int:appointment_id>")
@login_required
@customer_required
def tracking_api(appointment_id):
    conn=db()
    row=conn.execute("SELECT a.id,a.status,a.updated_at,a.appointment_date,a.amount,a.service,v.reg_no,v.make||' '||v.model vehicle,m.name mechanic FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id LEFT JOIN mechanics m ON m.id=a.mechanic_id WHERE a.id=? AND a.customer_id=?",(appointment_id,session["user_id"])).fetchone()
    conn.close()
    if not row: return jsonify(error="Appointment not found."),404
    return jsonify(id=row["id"],status=row["status"],updated_at=row["updated_at"],appointment_date=row["appointment_date"],amount=float(row["amount"] or 0),service=row["service"],reg_no=row["reg_no"],vehicle=row["vehicle"],mechanic=row["mechanic"])


def maintenance_recommendation(conn, customer_id):
    rows=conn.execute("SELECT a.service,a.status,a.appointment_date,v.make,v.model,v.year,v.reg_no FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id WHERE a.customer_id=? ORDER BY a.appointment_date DESC",(customer_id,)).fetchall()
    if not rows:
        return {"title":"Start your vehicle health plan","message":"Add a vehicle and complete your first service so VSMS can build a maintenance recommendation.","due":"After your first service","confidence":"Getting started"}
    last=rows[0]
    service=(last["service"] or "Full Service")
    vehicle=f"{last['make']} {last['model']}"
    try:
        last_date=datetime.fromisoformat(str(last["appointment_date"]).replace("Z",""))
    except Exception:
        last_date=datetime.now()
    days=max(0,(datetime.now()-last_date).days)
    intervals={"Oil Change & Filter":90,"Brake Inspection":120,"AC Service & Refill":180,"Battery Service":180,"Tyre Rotation":180,"Full Service":180,"Engine Diagnostics":180,"Suspension Check":180}
    interval=intervals.get(service,180)
    due=max(0,interval-days)
    if due<=7: due_text="Due now / within 7 days"
    elif due<=30: due_text=f"Recommended within {due} days"
    else: due_text=f"Recommended in about {due} days"
    return {"title":f"AI maintenance plan for {vehicle}","message":f"Based on the latest recorded {service.lower()} and your service history, VSMS recommends planning the next preventive check before unexpected repairs.","due":due_text,"confidence":"History-based recommendation"}


@app.route("/api/maintenance-recommendation")
@login_required
@customer_required
def maintenance_api():
    conn=db(); result=maintenance_recommendation(conn,session["user_id"]); conn.close(); return jsonify(result)


@app.route("/api/notifications")
@login_required
def notifications_api():
    conn=db()
    if session["role"]=="customer":
        rows=conn.execute("SELECT a.id,a.status,a.updated_at,a.service,v.reg_no FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id WHERE a.customer_id=? ORDER BY COALESCE(a.updated_at,a.created_at) DESC LIMIT 5",(session["user_id"],)).fetchall()
    else:
        rows=conn.execute("SELECT a.id,a.status,a.updated_at,a.service,v.reg_no,u.name customer FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id JOIN users u ON u.id=a.customer_id ORDER BY COALESCE(a.updated_at,a.created_at) DESC LIMIT 8").fetchall()
    conn.close(); return jsonify(items=[dict(r) for r in rows])


@app.route("/invoices")
@login_required
def invoices():
    conn=db()
    if session["role"]=="admin": rows=conn.execute("SELECT i.*,a.service,u.name customer,v.reg_no FROM invoices i JOIN appointments a ON a.id=i.appointment_id JOIN users u ON u.id=a.customer_id JOIN vehicles v ON v.id=a.vehicle_id ORDER BY i.id DESC").fetchall()
    else: rows=conn.execute("SELECT i.*,a.service,v.reg_no FROM invoices i JOIN appointments a ON a.id=i.appointment_id JOIN vehicles v ON v.id=a.vehicle_id WHERE a.customer_id=? ORDER BY i.id DESC",(session["user_id"],)).fetchall()
    conn.close(); return render_template("invoices.html",rows=rows,admin=session["role"]=="admin")


@app.route("/pay/<int:invoice_id>")
@login_required
@customer_required
def pay_invoice(invoice_id):
    purpose=request.args.get("purpose","balance")
    conn=db(); invoice=conn.execute("SELECT i.*,a.service,a.customer_id,a.amount,a.booking_advance,a.advance_paid,a.status appointment_status,v.reg_no,v.make||' '||v.model vehicle,u.name customer,u.phone customer_phone FROM invoices i JOIN appointments a ON a.id=i.appointment_id JOIN vehicles v ON v.id=a.vehicle_id JOIN users u ON u.id=a.customer_id WHERE i.id=? AND a.customer_id=?",(invoice_id,session["user_id"])).fetchone()
    if not invoice: conn.close(); flash("Invoice not found or access denied.","error"); return redirect(url_for("invoices"))
    workshop=workshop_name(conn); advance_due=max(0.0,min(float(invoice["advance_due"] or ADVANCE_AMOUNT),float(invoice["total"] or 0))-float(invoice["advance_paid"] or 0)); balance=max(0.0,float(invoice["total"] or 0)-float(invoice["advance_paid"] or 0)); amount_due=advance_due if purpose=="advance" else balance
    conn.close()
    return render_template("payment.html",invoice=invoice,gateway_ready=bool(razorpay and RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET),razorpay_key=RAZORPAY_KEY_ID,payee=workshop,purpose=purpose,amount_due=amount_due,advance_due=advance_due,balance_due=balance)


@app.route("/api/payment/order/<int:invoice_id>",methods=["POST"])
@login_required
@customer_required
def create_payment_order(invoice_id):
    if not (razorpay and RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET): return jsonify(error="Payment gateway is not configured. Add Razorpay test/live keys in environment settings."),503
    data=request.get_json(silent=True) or {}; purpose=str(data.get("purpose","balance"))
    conn=db(); invoice=conn.execute("SELECT i.*,a.customer_id,a.booking_advance,a.advance_paid FROM invoices i JOIN appointments a ON a.id=i.appointment_id WHERE i.id=? AND a.customer_id=?",(invoice_id,session["user_id"])).fetchone()
    if not invoice: conn.close(); return jsonify(error="Invoice not found."),404
    advance_due=max(0.0,min(float(invoice["advance_due"] or ADVANCE_AMOUNT),float(invoice["total"]))-float(invoice["advance_paid"] or 0)); balance=max(0.0,float(invoice["total"])-float(invoice["advance_paid"] or 0)); amount=advance_due if purpose=="advance" else balance
    if amount<=0: conn.close(); return jsonify(error="No amount is due."),409
    client=razorpay.Client(auth=(RAZORPAY_KEY_ID,RAZORPAY_KEY_SECRET))
    try:
        receipt=f"{invoice['invoice_no']}-{purpose}"[:40]; order=client.order.create({"amount":int(round(amount*100)),"currency":"INR","receipt":receipt,"notes":{"invoice_id":str(invoice_id),"purpose":purpose}})
        conn.execute("UPDATE invoices SET gateway_order_id=? WHERE id=?",(order["id"],invoice_id)); conn.commit(); conn.close(); return jsonify(order_id=order["id"],amount=order["amount"],currency="INR",key_id=RAZORPAY_KEY_ID,purpose=purpose)
    except Exception as exc:
        conn.close(); return jsonify(error=f"Unable to create payment order: {str(exc)[:180]}"),502


@app.route("/api/payment/verify",methods=["POST"])
@login_required
@customer_required
def verify_payment():
    if not RAZORPAY_KEY_SECRET: return jsonify(error="Payment gateway is not configured."),503
    data=request.get_json(silent=True) or {}; invoice_id=safe_int(data.get("invoice_id")); order_id=str(data.get("razorpay_order_id","")); payment_id=str(data.get("razorpay_payment_id","")); signature=str(data.get("razorpay_signature","")); purpose=str(data.get("purpose","balance"))
    if not all([invoice_id,order_id,payment_id,signature]): return jsonify(error="Incomplete payment verification data."),400
    conn=db(); invoice=conn.execute("SELECT i.*,a.id appointment_id,a.customer_id,a.booking_advance,a.actual_service_date,a.status appointment_status,a.service FROM invoices i JOIN appointments a ON a.id=i.appointment_id WHERE i.id=? AND a.customer_id=?",(invoice_id,session["user_id"])).fetchone()
    if not invoice or invoice["gateway_order_id"]!=order_id: conn.close(); return jsonify(error="Payment order mismatch."),400
    expected=hmac.new(RAZORPAY_KEY_SECRET.encode(),f"{order_id}|{payment_id}".encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,signature): conn.close(); return jsonify(error="Payment signature verification failed."),400
    existing=conn.execute("SELECT transaction_id FROM payments WHERE gateway_payment_id=?",(payment_id,)).fetchone()
    if existing: conn.close(); return jsonify(success=True,transaction_id=existing["transaction_id"],already_recorded=True)
    advance_due=max(0.0,min(float(invoice["advance_due"] or ADVANCE_AMOUNT),float(invoice["total"]))-float(invoice["advance_paid"] or 0)); balance=max(0.0,float(invoice["total"])-float(invoice["advance_paid"] or 0)); expected_amount=advance_due if purpose=="advance" else balance
    # Fetch the gateway payment to verify the amount/currency as well as the checkout signature.
    try:
        client=razorpay.Client(auth=(RAZORPAY_KEY_ID,RAZORPAY_KEY_SECRET)); gateway_payment=client.payment.fetch(payment_id); paid_amount=float(gateway_payment.get("amount",0))/100; currency=gateway_payment.get("currency","INR"); status=gateway_payment.get("status","")
        if status != "captured" or currency!="INR" or abs(paid_amount-expected_amount)>0.01: conn.close(); return jsonify(error="Verified payment amount/status does not match the amount due."),400
    except Exception:
        conn.close(); return jsonify(error="Unable to verify payment with Razorpay."),502
    tx="VSMS-"+uuid.uuid4().hex[:14].upper(); new_paid=round(float(invoice["advance_paid"] or 0)+paid_amount,2); new_status="Paid" if new_paid>=float(invoice["total"])-0.01 else ("Partially Paid" if new_paid>0 else "Pending")
    conn.execute("UPDATE invoices SET payment_status=?,payment_id=?,advance_paid=? WHERE id=?",(new_status,payment_id,new_paid,invoice_id))
    conn.execute("INSERT INTO payments(invoice_id,customer_id,transaction_id,gateway_payment_id,method,amount,status) VALUES(?,?,?,?,?,?,?)",(invoice_id,session["user_id"],tx,payment_id,"Razorpay",paid_amount,"Success"))
    if purpose=="advance":
        assigned=bool((invoice["actual_service_date"] or "").strip()) if "actual_service_date" in invoice.keys() else False
        next_status="Confirmed" if assigned else "Pending"
        conn.execute("UPDATE appointments SET status=?,advance_paid=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(next_status,new_paid,invoice["appointment_id"]))
    conn.commit(); user=conn.execute("SELECT * FROM users WHERE id=?",(session["user_id"],)).fetchone(); workshop=workshop_name(conn); conn.close()
    receipt_path=url_for("receipt",invoice_id=invoice_id)
    receipt_url=(VSMS_PUBLIC_BASE_URL + receipt_path) if VSMS_PUBLIC_BASE_URL else url_for("receipt",invoice_id=invoice_id,_external=True)
    message=f"{workshop}: Payment received. Invoice {invoice['invoice_no']}. Amount INR {paid_amount:.2f}. Status: {new_status}. View/download receipt: {receipt_url}"
    send_customer_notification(user, "payment_success", message, invoice_id=invoice_id)
    return jsonify(success=True,transaction_id=tx,status=new_status,receipt_url=url_for("receipt",invoice_id=invoice_id))


@app.route("/receipt/<int:invoice_id>")
@login_required
def receipt(invoice_id):
    conn=db(); sql="SELECT i.*,a.service,a.customer_id,a.status appointment_status,a.appointment_date,a.actual_service_date,a.required_by,v.reg_no,v.make||' '||v.model vehicle,u.name customer,u.phone customer_phone FROM invoices i JOIN appointments a ON a.id=i.appointment_id JOIN vehicles v ON v.id=a.vehicle_id JOIN users u ON u.id=a.customer_id WHERE i.id=?"; params=[invoice_id]
    row=conn.execute(sql,params).fetchone()
    if not row or (session["role"]=="customer" and row["customer_id"]!=session["user_id"]): conn.close(); abort(404)
    workshop=workshop_name(conn); payments_rows=conn.execute("SELECT * FROM payments WHERE invoice_id=? AND status='Success' ORDER BY id",(invoice_id,)).fetchall(); conn.close(); return render_template("receipt.html",invoice=row,payments=payments_rows,workshop=workshop)


@app.route("/receipt/<int:invoice_id>/pdf")
@login_required
def receipt_pdf(invoice_id):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
    except ImportError:
        flash("PDF receipt support is not installed. Run: pip install reportlab", "error"); return redirect(url_for("receipt",invoice_id=invoice_id))
    conn=db(); row=conn.execute("SELECT i.*,a.service,a.customer_id,a.status appointment_status,a.actual_service_date,v.reg_no,v.make||' '||v.model vehicle,u.name customer,u.phone customer_phone FROM invoices i JOIN appointments a ON a.id=i.appointment_id JOIN vehicles v ON v.id=a.vehicle_id JOIN users u ON u.id=a.customer_id WHERE i.id=?",(invoice_id,)).fetchone()
    if not row or (session["role"]=="customer" and row["customer_id"]!=session["user_id"]): conn.close(); abort(404)
    workshop=workshop_name(conn); payments_rows=conn.execute("SELECT * FROM payments WHERE invoice_id=? AND status='Success' ORDER BY id",(invoice_id,)).fetchall(); conn.close()
    out=io.BytesIO(); doc=SimpleDocTemplate(out,pagesize=A4,rightMargin=16*mm,leftMargin=16*mm,topMargin=16*mm,bottomMargin=16*mm); styles=getSampleStyleSheet(); story=[Paragraph(workshop,styles['Title']),Paragraph('VEHICLE SERVICE PAYMENT RECEIPT',styles['Heading2']),Spacer(1,8)]
    data=[["Receipt No.",row["receipt_no"] or row["invoice_no"],"Invoice No.",row["invoice_no"]],["Customer",row["customer"],"Vehicle",f"{row['reg_no']} - {row['vehicle']}"],["Service",row["service"],"Status",row["payment_status"]],["Total",f"INR {float(row['total']):,.2f}","Advance Paid",f"INR {float(row['advance_paid'] or 0):,.2f}"],["Balance",f"INR {max(0,float(row['total'])-float(row['advance_paid'] or 0)):,.2f}","Service Date",row["actual_service_date"] or "-"]]
    t=Table(data,colWidths=[30*mm,55*mm,30*mm,55*mm]); t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.5,colors.HexColor('#dbe3ef')),('BACKGROUND',(0,0),(0,-1),colors.HexColor('#f4f7fb')),('BACKGROUND',(2,0),(2,-1),colors.HexColor('#f4f7fb')),('FONTNAME',(0,0),(-1,-1),'Helvetica'),('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8)])); story += [t,Spacer(1,12),Paragraph('Payments',styles['Heading3'])]
    pdata=[["Transaction","Gateway Payment","Method","Amount","Date"]]+[[p["transaction_id"],p["gateway_payment_id"],p["method"],f"INR {float(p['amount']):,.2f}",p["paid_at"]] for p in payments_rows]; pt=Table(pdata,colWidths=[35*mm,40*mm,25*mm,25*mm,45*mm]); pt.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.HexColor('#dbe3ef')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#edf3ff')),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6)])); story += [pt,Spacer(1,18),Paragraph('Thank you for choosing '+workshop+'. Keep this receipt for your records.',styles['Normal'])]; doc.build(story); out.seek(0); return send_file(out,mimetype='application/pdf',as_attachment=True,download_name=f"{row['receipt_no'] or row['invoice_no']}.pdf")


@app.route("/invoice/<int:invoice_id>/qr.png")
@login_required
@customer_required
def invoice_qr(invoice_id):
    if not qrcode or not VSMS_UPI_ID: abort(404)
    conn=db(); invoice=conn.execute("SELECT i.total,a.customer_id FROM invoices i JOIN appointments a ON a.id=i.appointment_id WHERE i.id=? AND a.customer_id=?",(invoice_id,session["user_id"])).fetchone(); conn.close()
    if not invoice: abort(404)
    uri=f"upi://pay?pa={quote(VSMS_UPI_ID)}&pn={quote(VSMS_PAYEE_NAME)}&am={float(invoice['total']):.2f}&cu=INR&tn={quote('VSMS Invoice '+str(invoice_id))}"; image=qrcode.make(uri); out=io.BytesIO(); image.save(out,format="PNG"); out.seek(0); return send_file(out,mimetype="image/png",download_name=f"VSMS_Invoice_{invoice_id}_QR.png")


@app.route("/payments")
@login_required
def payments():
    conn=db();
    if session["role"]=="admin": rows=conn.execute("SELECT p.*,i.invoice_no,u.name customer FROM payments p JOIN invoices i ON i.id=p.invoice_id JOIN users u ON u.id=p.customer_id ORDER BY p.id DESC").fetchall()
    else: rows=conn.execute("SELECT p.*,i.invoice_no,u.name customer FROM payments p JOIN invoices i ON i.id=p.invoice_id JOIN users u ON u.id=p.customer_id WHERE p.customer_id=? ORDER BY p.id DESC",(session["user_id"],)).fetchall()
    conn.close(); return render_template("payments.html",rows=rows,admin=session["role"]=="admin")


@app.route("/chatbot")
@login_required
def chatbot_page(): return render_template("chatbot.html")


@app.route("/api/chatbot",methods=["POST"])
@login_required
def chatbot_api():
    data=request.get_json(silent=True) or {}; message=str(data.get("message","")).strip()[:500]
    if not message: return jsonify(reply="Please type a question about VSMS.",confidence=0),400
    from chatbot import chatbot
    intent,reply,confidence=chatbot.predict(message); return jsonify(intent=intent,reply=reply,confidence=round(confidence,3))


@app.route("/feedback",methods=["GET","POST"])
@login_required
def feedback():
    if request.method=="POST":
        if session["role"]!="customer": flash("Only customers can submit feedback.","error"); return redirect(url_for("feedback"))
        rating=safe_int(request.form.get("rating"),5,1,5); appointment_id=request.form.get("appointment_id") or None; conn=db()
        if appointment_id and not conn.execute("SELECT id FROM appointments WHERE id=? AND customer_id=? AND status IN ('Completed','Delivered')",(appointment_id,session["user_id"])).fetchone(): appointment_id=None
        conn.execute("INSERT INTO feedback(customer_id,appointment_id,rating,message) VALUES(?,?,?,?)",(session["user_id"],appointment_id,rating,request.form.get("message","").strip())); conn.commit(); conn.close(); flash("Thank you for your feedback.","success")
    conn=db(); rows=conn.execute("SELECT f.*,u.name customer FROM feedback f JOIN users u ON u.id=f.customer_id ORDER BY f.id DESC").fetchall(); appointments_done=conn.execute("SELECT a.*,v.reg_no FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id WHERE a.customer_id=? AND a.status IN ('Completed','Delivered')",(session["user_id"],)).fetchall() if session["role"]=="customer" else []; conn.close(); return render_template("feedback.html",rows=rows,appointments_done=appointments_done,admin=session["role"]=="admin")



@app.route("/job-cards")
@login_required
@admin_required
def job_cards():
    conn=db()
    rows=conn.execute("""SELECT j.*,a.service,a.status appointment_status,u.name customer,v.reg_no,m.name mechanic
                       FROM job_cards j JOIN appointments a ON a.id=j.appointment_id
                       JOIN users u ON u.id=a.customer_id JOIN vehicles v ON v.id=a.vehicle_id
                       LEFT JOIN mechanics m ON m.id=j.mechanic_id ORDER BY j.id DESC""").fetchall()
    appointments_rows=conn.execute("""SELECT a.id,a.service,u.name customer,v.reg_no FROM appointments a
        JOIN users u ON u.id=a.customer_id JOIN vehicles v ON v.id=a.vehicle_id
        WHERE a.status IN ('Approved','Repair Started','Completed','Delivered')
        AND NOT EXISTS (SELECT 1 FROM job_cards j WHERE j.appointment_id=a.id) ORDER BY a.id DESC""").fetchall()
    mechanics_rows=conn.execute("SELECT * FROM mechanics WHERE status='Available' ORDER BY name").fetchall()
    conn.close(); return render_template("job_cards.html",rows=rows,appointments=appointments_rows,mechanics=mechanics_rows)


@app.route("/job-cards/create",methods=["POST"])
@login_required
@admin_required
def create_job_card():
    appointment_id=safe_int(request.form.get("appointment_id")); mechanic_id=request.form.get("mechanic_id") or None
    if not appointment_id: flash("Select an appointment.","error"); return redirect(url_for("job_cards"))
    conn=db(); appointment=conn.execute("SELECT * FROM appointments WHERE id=?",(appointment_id,)).fetchone()
    if not appointment: conn.close(); flash("Appointment not found.","error"); return redirect(url_for("job_cards"))
    if conn.execute("SELECT id FROM job_cards WHERE appointment_id=?",(appointment_id,)).fetchone(): conn.close(); flash("A job card already exists for this appointment.","error"); return redirect(url_for("job_cards"))
    job_number=f"JC-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
    conn.execute("INSERT INTO job_cards(appointment_id,job_number,mechanic_id,inspection_notes,work_performed,parts_used,labour_hours,estimated_cost,status) VALUES(?,?,?,?,?,?,?,?,?)",(appointment_id,job_number,mechanic_id,request.form.get("inspection_notes","").strip(),request.form.get("work_performed","").strip(),request.form.get("parts_used","").strip(),safe_float(request.form.get("labour_hours")),safe_float(request.form.get("estimated_cost")),request.form.get("status","Assigned"))); conn.commit(); conn.close(); flash("Job card created successfully.","success"); return redirect(url_for("job_cards"))


@app.route("/job-cards/<int:job_id>/update",methods=["POST"])
@login_required
@admin_required
def update_job_card(job_id):
    status=request.form.get("status","Assigned"); allowed=("Assigned","Inspection","Repair","Quality Check","Completed")
    if status not in allowed: status="Assigned"
    conn=db();
    cur=conn.execute("UPDATE job_cards SET inspection_notes=?,work_performed=?,parts_used=?,labour_hours=?,estimated_cost=?,status=?,mechanic_id=? WHERE id=?",(request.form.get("inspection_notes","").strip(),request.form.get("work_performed","").strip(),request.form.get("parts_used","").strip(),safe_float(request.form.get("labour_hours")),safe_float(request.form.get("estimated_cost")),status,request.form.get("mechanic_id") or None,job_id))
    if cur.rowcount:
        job=conn.execute("SELECT appointment_id,mechanic_id FROM job_cards WHERE id=?",(job_id,)).fetchone()
        status_map={"Assigned":"Approved","Inspection":"Approved","Repair":"Repair Started","Quality Check":"Repair Started","Completed":"Completed"}
        conn.execute("UPDATE appointments SET status=?,mechanic_id=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(status_map.get(status,"Approved"),request.form.get("mechanic_id") or (job["mechanic_id"] if job else None),job["appointment_id"]))
    conn.commit(); conn.close(); flash("Job card and customer tracking updated." if cur.rowcount else "Job card not found.","success" if cur.rowcount else "error"); return redirect(url_for("job_cards"))

@app.route("/reports")
@login_required
@admin_required
def reports():
    conn=db(); revenue=conn.execute("SELECT substr(issued_at,1,7) month,ROUND(SUM(total),2) total FROM invoices WHERE payment_status='Paid' GROUP BY substr(issued_at,1,7) ORDER BY month").fetchall(); service_counts=conn.execute("SELECT service,COUNT(*) count FROM appointments GROUP BY service ORDER BY count DESC").fetchall(); status_counts=conn.execute("SELECT status,COUNT(*) count FROM appointments GROUP BY status ORDER BY count DESC").fetchall(); conn.close(); return render_template("reports.html",revenue=revenue,service_counts=service_counts,status_counts=status_counts)


@app.route("/analytics")
@login_required
@admin_required
def analytics():
    conn=db(); data={"daily":conn.execute("SELECT substr(appointment_date,1,10) day,COUNT(*) count FROM appointments GROUP BY day ORDER BY day").fetchall(),"services":conn.execute("SELECT service,COUNT(*) count FROM appointments GROUP BY service ORDER BY count DESC").fetchall()}; conn.close()
    ml=build_analytics(data) if build_analytics else {"model":"Unavailable","prediction":None,"insight":"Install scikit-learn to enable the ML analysis module."}
    return render_template("analytics.html",data=data,ml=ml)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    conn = db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if not user:
        conn.close()
        session.clear()
        return redirect(url_for("login"))

    if request.method == "POST":
        action = request.form.get("action", "profile")

        if action == "password":
            current = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm = request.form.get("confirm_password", "")
            if not check_password_hash(user["password"], current):
                flash("Current password is incorrect.", "error")
            elif not password_ok(new_password):
                flash("New password must be at least 8 characters and contain letters and numbers.", "error")
            elif not compare_digest(new_password, confirm):
                flash("New password and confirmation do not match.", "error")
            elif check_password_hash(user["password"], new_password):
                flash("New password must be different from the current password.", "error")
            else:
                conn.execute("UPDATE users SET password=? WHERE id=?", (generate_password_hash(new_password), session["user_id"]))
                conn.commit()
                flash("Password updated successfully.", "success")

        else:
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            phone_clean = re.sub(r"[\s-]", "", phone)
            if not name:
                flash("Name cannot be empty.", "error")
            elif phone_clean and not re.fullmatch(r"(?:\+91)?[6-9]\d{9}", phone_clean):
                flash("Enter a valid Indian mobile number.", "error")
            else:
                conn.execute("UPDATE users SET name=?, phone=? WHERE id=?", (name, phone, session["user_id"]))
                conn.commit()
                session["name"] = name
                flash("Profile updated successfully.", "success")

        user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()

    conn.close()
    return render_template("profile.html", user=user)


@app.route("/settings", methods=["GET", "POST"])
@login_required
@admin_required
def settings():
    conn=db(); license_row=ensure_installation_license(conn); settings_row=get_workshop_settings(conn); closures=conn.execute("SELECT * FROM workshop_closures ORDER BY closed_date DESC LIMIT 60").fetchall(); services=get_service_catalog(conn,False)
    if not compare_device(license_row["device_fingerprint"]): conn.close(); return license_blocked_response()
    if request.method=="POST":
        action=request.form.get("action","identity")
        try:
            if action=="identity":
                workshop_name=request.form.get("workshop_name","").strip()[:120]
                if workshop_name: conn.execute("UPDATE workshop_license SET workshop_name=?,updated_at=CURRENT_TIMESTAMP WHERE id=1",(workshop_name,))
            elif action=="availability":
                cap=safe_int(request.form.get("daily_capacity"),5,1,100); days=sorted({str(int(x)) for x in request.form.getlist("work_days") if str(x).isdigit() and 0<=int(x)<=6}, key=int); conn.execute("UPDATE workshop_settings SET daily_capacity=?,work_days=? WHERE id=1",(cap,",".join(days)))
            elif action=="close_date":
                date_str=request.form.get("closed_date",""); reason=request.form.get("reason","").strip()[:200]
                datetime.strptime(date_str,"%Y-%m-%d"); conn.execute("INSERT OR REPLACE INTO workshop_closures(closed_date,reason) VALUES(?,?)",(date_str,reason or "Workshop unavailable"))
            elif action=="open_date":
                conn.execute("DELETE FROM workshop_closures WHERE id=?",(safe_int(request.form.get("closure_id")),))
            elif action=="service_add":
                name=request.form.get("name","").strip()[:100]; desc=request.form.get("description","").strip()[:250]; price=safe_float(request.form.get("price"),0,0)
                if not name or price<=0: raise ValueError("Service name and positive price are required.")
                conn.execute("INSERT INTO service_catalog(name,description,price,active) VALUES(?,?,?,1)",(name,desc,price))
            elif action=="service_toggle":
                sid=safe_int(request.form.get("service_id")); conn.execute("UPDATE service_catalog SET active=CASE active WHEN 1 THEN 0 ELSE 1 END WHERE id=?",(sid,))
            conn.commit(); flash("Settings updated successfully.","success")
        except Exception as exc: conn.rollback(); flash(str(exc) if isinstance(exc,ValueError) else "Unable to update settings.","error")
        license_row=conn.execute("SELECT * FROM workshop_license WHERE id=1").fetchone(); settings_row=get_workshop_settings(conn); closures=conn.execute("SELECT * FROM workshop_closures ORDER BY closed_date DESC LIMIT 60").fetchall(); services=get_service_catalog(conn,False)
    conn.close(); return render_template("settings.html",license=license_row,device_ok=True,workshop_settings=settings_row,closures=closures,services=services,twilio_ready=bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_SMS_FROM and TWILIO_WHATSAPP_FROM),languages=LANGUAGES)


@app.route("/language/<code>")
@login_required
def set_language(code):
    if code not in LANGUAGES: code="en"
    session["language"]=code
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/api/stats")
@login_required
@admin_required
def api_stats():
    conn=db(); data={"customers":conn.execute("SELECT COUNT(*) c FROM users WHERE role='customer'").fetchone()["c"],"vehicles":conn.execute("SELECT COUNT(*) c FROM vehicles").fetchone()["c"],"appointments":conn.execute("SELECT COUNT(*) c FROM appointments").fetchone()["c"],"mechanics":conn.execute("SELECT COUNT(*) c FROM mechanics").fetchone()["c"],"revenue":conn.execute("SELECT COALESCE(SUM(total),0) t FROM invoices WHERE payment_status='Paid'").fetchone()["t"]}; conn.close(); return jsonify(data)


@app.get("/health")
def health():
    try:
        conn = db()
        conn.execute("SELECT 1").fetchone()
        conn.close()
        return jsonify(status="ok", service="VSMS")
    except Exception:
        return jsonify(status="error", service="VSMS"), 503


@app.errorhandler(404)
def not_found(_):
    if request.path.startswith("/api/"): return jsonify(error="Resource not found"), 404
    return render_template("error.html", code=404, message="The page you requested was not found."), 404

@app.errorhandler(403)
def forbidden(_):
    if request.path.startswith("/api/"): return jsonify(error="Access denied"), 403
    return render_template("error.html", code=403, message="You do not have permission to access this page."), 403

@app.errorhandler(500)
def server_error(_):
    if request.path.startswith("/api/"): return jsonify(error="Internal server error"), 500
    return render_template("error.html", code=500, message="Something went wrong. Please try again."), 500

init_db()


# ============================================================
# VSMS MOBILE AUTHENTICATION API
# ============================================================
from flask import g, jsonify, request
from functools import wraps as _mobile_wraps
from datetime import datetime as _mobile_datetime, timedelta as _mobile_timedelta
from secrets import token_urlsafe as _mobile_token_urlsafe
from werkzeug.security import check_password_hash as _mobile_check_password_hash
import hashlib as _mobile_hashlib
def _mobile_hash_token(value):
    return _mobile_hashlib.sha256(value.encode("utf-8")).hexdigest()
def init_mobile_auth_db():
    conn = db()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS mobile_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                access_token_hash TEXT NOT NULL UNIQUE,
                refresh_token_hash TEXT NOT NULL UNIQUE,
                access_expires_at TEXT NOT NULL,
                refresh_expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_used_at TEXT,
                revoked_at TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_mobile_sessions_user
            ON mobile_sessions(user_id)
        """)
        conn.commit()
    finally:
        conn.close()
def _mobile_generate_tokens():
    now = _mobile_datetime.now()
    return {
        "access_token": _mobile_token_urlsafe(48),
        "refresh_token": _mobile_token_urlsafe(64),
        "access_expires_at": (now + _mobile_timedelta(minutes=15)).isoformat(),
        "refresh_expires_at": (now + _mobile_timedelta(days=30)).isoformat()
    }
def _mobile_save_session(conn, user_id, tokens):
    conn.execute("""
        INSERT INTO mobile_sessions
        (user_id, access_token_hash, refresh_token_hash,
         access_expires_at, refresh_expires_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        user_id,
        _mobile_hash_token(tokens["access_token"]),
        _mobile_hash_token(tokens["refresh_token"]),
        tokens["access_expires_at"],
        tokens["refresh_expires_at"]
    ))
def _mobile_admin_license_ok(conn):
    license_row = ensure_installation_license(conn)
    return bool(
        license_row
        and license_row["device_fingerprint"]
        and compare_device(license_row["device_fingerprint"])
    )
def mobile_auth_required(fn):
    @_mobile_wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify(error="Authentication token required."), 401
        raw_token = header[7:].strip()
        if not raw_token or len(raw_token) > 512:
            return jsonify(error="Invalid authentication token."), 401
        conn = db()
        try:
            now = _mobile_datetime.now().isoformat()
            row = conn.execute("""
                SELECT s.id AS session_id, s.user_id, u.name, u.email,
                       u.role, u.phone, u.status
                FROM mobile_sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.access_token_hash = ?
                  AND s.revoked_at IS NULL
                  AND s.access_expires_at > ?
                  AND u.status = 'Active'
            """, (_mobile_hash_token(raw_token), now)).fetchone()
            if not row:
                return jsonify(error="Session expired or invalid. Please sign in again."), 401
            if row["role"] == "admin" and not _mobile_admin_license_ok(conn):
                conn.execute(
                    "UPDATE mobile_sessions SET revoked_at=CURRENT_TIMESTAMP WHERE id=?",
                    (row["session_id"],)
                )
                conn.commit()
                return jsonify(error="Workshop administrator license verification failed."), 403
            conn.execute(
                "UPDATE mobile_sessions SET last_used_at=CURRENT_TIMESTAMP WHERE id=?",
                (row["session_id"],)
            )
            conn.commit()
            g.mobile_user = dict(row)
            g.mobile_session_id = row["session_id"]
        finally:
            conn.close()
        return fn(*args, **kwargs)
    return wrapper
@app.route("/api/mobile/login", methods=["POST"])
def mobile_login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    if not isinstance(password, str) or not email or not password:
        return jsonify(error="Email and password are required."), 400
    if len(email) > 254 or len(password) > 256:
        return jsonify(error="Invalid login details."), 400
    conn = db()
    try:
        user = conn.execute("""
            SELECT id, name, email, password, role, phone, status
            FROM users
            WHERE lower(email)=? AND status='Active'
        """, (email,)).fetchone()
        if not user or not _mobile_check_password_hash(user["password"], password):
            return jsonify(error="Invalid email or password."), 401
        if user["role"] == "admin" and not _mobile_admin_license_ok(conn):
            return jsonify(error="Workshop administrator license verification failed."), 403
        tokens = _mobile_generate_tokens()
        _mobile_save_session(conn, user["id"], tokens)
        conn.commit()
        return jsonify(
            success=True,
            token_type="Bearer",
            access_token=tokens["access_token"],
            refresh_token=tokens["refresh_token"],
            access_expires_at=tokens["access_expires_at"],
            refresh_expires_at=tokens["refresh_expires_at"],
            user={
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "role": user["role"],
                "phone": user["phone"] or ""
            }
        ), 200
    finally:
        conn.close()
@app.route("/api/mobile/refresh", methods=["POST"])
def mobile_refresh():
    data = request.get_json(silent=True) or {}
    old_refresh = data.get("refresh_token", "")
    if not isinstance(old_refresh, str) or not old_refresh or len(old_refresh) > 512:
        return jsonify(error="Refresh token is required."), 400
    conn = db()
    try:
        now = _mobile_datetime.now().isoformat()
        old_hash = _mobile_hash_token(old_refresh)
        row = conn.execute("""
            SELECT s.id, s.user_id, u.role
            FROM mobile_sessions s
            JOIN users u ON u.id=s.user_id
            WHERE s.refresh_token_hash=?
              AND s.revoked_at IS NULL
              AND s.refresh_expires_at > ?
              AND u.status='Active'
        """, (old_hash, now)).fetchone()
        if not row:
            return jsonify(error="Refresh token expired or invalid. Please sign in again."), 401
        if row["role"] == "admin" and not _mobile_admin_license_ok(conn):
            conn.execute(
                "UPDATE mobile_sessions SET revoked_at=CURRENT_TIMESTAMP WHERE id=?",
                (row["id"],)
            )
            conn.commit()
            return jsonify(error="Workshop administrator license verification failed."), 403
        tokens = _mobile_generate_tokens()
        cursor = conn.execute("""
            UPDATE mobile_sessions
            SET access_token_hash=?,
                refresh_token_hash=?,
                access_expires_at=?,
                refresh_expires_at=?,
                last_used_at=CURRENT_TIMESTAMP
            WHERE id=? AND refresh_token_hash=? AND revoked_at IS NULL
        """, (
            _mobile_hash_token(tokens["access_token"]),
            _mobile_hash_token(tokens["refresh_token"]),
            tokens["access_expires_at"],
            tokens["refresh_expires_at"],
            row["id"],
            old_hash
        ))
        if cursor.rowcount != 1:
            conn.rollback()
            return jsonify(error="Refresh token was already used. Please sign in again."), 401
        conn.commit()
        return jsonify(
            success=True,
            token_type="Bearer",
            access_token=tokens["access_token"],
            refresh_token=tokens["refresh_token"],
            access_expires_at=tokens["access_expires_at"],
            refresh_expires_at=tokens["refresh_expires_at"]
        ), 200
    finally:
        conn.close()
@app.route("/api/mobile/logout", methods=["POST"])
@mobile_auth_required
def mobile_logout():
    conn = db()
    try:
        conn.execute(
            "UPDATE mobile_sessions SET revoked_at=CURRENT_TIMESTAMP WHERE id=?",
            (g.mobile_session_id,)
        )
        conn.commit()
        return jsonify(success=True, message="Mobile session signed out."), 200
    finally:
        conn.close()
@app.route("/api/mobile/me", methods=["GET"])
@mobile_auth_required
def mobile_me():
    user = g.mobile_user
    return jsonify(
        success=True,
        user={
            "id": user["user_id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
            "phone": user["phone"] or ""
        }
    ), 200

@app.route("/api/mobile/stats", methods=["GET"])
@mobile_auth_required
def mobile_stats():
    if g.mobile_user.get("role") != "admin":
        return jsonify(error="Administrator access required."), 403
    conn = db()
    try:
        data = {
            "customers": conn.execute(
                "SELECT COUNT(*) c FROM users WHERE role='customer'"
            ).fetchone()["c"],
            "vehicles": conn.execute(
                "SELECT COUNT(*) c FROM vehicles"
            ).fetchone()["c"],
            "appointments": conn.execute(
                "SELECT COUNT(*) c FROM appointments"
            ).fetchone()["c"],
            "mechanics": conn.execute(
                "SELECT COUNT(*) c FROM mechanics"
            ).fetchone()["c"],
            "revenue": conn.execute(
                "SELECT COALESCE(SUM(total),0) t FROM invoices WHERE payment_status='Paid'"
            ).fetchone()["t"]
        }
        return jsonify(success=True, stats=data), 200
    finally:
        conn.close()
init_mobile_auth_db()

if __name__ == "__main__":
    app.run(host=os.environ.get("VSMS_HOST","127.0.0.1"),port=int(os.environ.get("PORT","5000")),debug=False)
