# VSMS Upgrade V2 — Safe upgrade notes

This package is a code/template upgrade for the existing VSMS Flask project. It intentionally does **not** include `vsms.db`, `.env`, `.venv`, or any live credentials. Do not replace a workshop database with a sample database.

## Changes in this upgrade
- Prevents duplicate active bookings at the same date/time, in addition to workshop day closures and daily capacity.
- Excludes abandoned `Payment Pending` bookings older than 30 minutes from availability/capacity checks. They remain in the database for audit/history.
- Validates availability again on the server when a customer books or the owner assigns a date; the customer-side availability check is only a convenience, not the security boundary.
- Makes the owner assignment check exclude the appointment being edited.
- Keeps the existing status/service/date/search filters, workshop closure controls, service catalogue, ₹1,000 advance flow, and PDF receipt.
- Includes the absolute receipt URL in the payment-success notification message.
- Requires a valid Indian mobile number during new registration; it normalizes 10-digit numbers to +91 for provider delivery. This validates format only; it does not claim that the number is OTP-verified.
- Notification logs now distinguish `Sent`, `Failed`, and `Not configured` rather than labelling every error as skipped.
- Adds language preferences for English, Marathi, Hindi, Gujarati, Bengali, Tamil, Telugu and Kannada. Shared navigation and key booking/receipt labels have local translations; some detailed pages and service-specific text may still be English. Full translation coverage is not yet complete.
- Loads `.env` before resolving `VSMS_DB_PATH` so a configured DB path in `.env` is honored.
- Requires Razorpay payments to be `captured` before marking them successful.

## Safe install on Windows
1. Stop the running Flask server with `Ctrl+C`.
2. Make a separate copy of the entire current project folder before changing code.
3. Verify the database you intend to keep. Do not delete/overwrite the original `vsms.db`. If the current database reports `file is not a database`, stop and recover/restore a known-good database first; this package cannot reconstruct missing/corrupted records by itself.
4. Extract this ZIP into a **new folder**. Copy the upgraded `app.py`, `templates` and `static` into a working copy only after the backup step. Keep the working `.env`, `.vsms_secret_key`, uploads, and database files in place.
5. Activate the project's virtual environment and install dependencies with `python -m pip install -r requirements.txt`.
6. Run `python -m py_compile app.py`, then `python test_backend.py` with `VSMS_DB_PATH` pointed at a disposable test DB. Do not run smoke tests against the workshop's live DB because tests create accounts.
7. Configure the correct `VSMS_DB_PATH` in `.env` if the DB lives outside the code folder.

## Real SMS + WhatsApp setup
Set these values in `.env` on the server (never commit them):
- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_SMS_FROM` (the Twilio SMS-capable sender)
- `TWILIO_WHATSAPP_FROM` (the WhatsApp-enabled sender, formatted as `whatsapp:+...`)
- `TWILIO_WHATSAPP_CONTENT_SID` (recommended for production-initiated WhatsApp messages; the approved template must have variables matching the configured template integration)
- `VSMS_PUBLIC_BASE_URL` (public HTTPS website origin, used to create receipt links that customers can open on their phones)

Real delivery also requires a Twilio account, approved/eligible sender, and for WhatsApp production business-initiated messages, the applicable approved WhatsApp templates and customer consent. A successful API submission means accepted by the provider, not necessarily delivered to the handset. For the optional template code path, configure an approved template whose placeholders match the VSMS template variables; review the exact variable layout in Twilio before enabling it. Check the provider delivery status/logs. Twilio trial accounts may only message verified recipient numbers.

## Payment setup
- Use Razorpay test keys and test checkout for test transactions; do not use real customer cards/UPI during testing.
- Real payment requires live account activation, live keys, HTTPS and a public deployed URL.
- Keep `RAZORPAY_KEY_SECRET` private. Never put secrets in source code, screenshots, or GitHub.

## Important language note
The language selector is user/session-specific. The first upgrade translates shared navigation and key booking/receipt labels into eight Indian languages. It does not claim every paragraph, status, notification or service description is translated yet; extend the translation dictionary and template labels before marketing complete multilingual coverage.


## Reliability update (October 2026)
- Appointment date filters remain available; customer can now submit a preferred date even when the slot/day is full or closed, with a required-by date for the workshop to schedule within.
- Unassigned requests do not consume a workshop slot. Recently created payment-pending appointments with a reserved date continue to reserve the slot for 30 minutes.
- Workshop cannot confirm/start an appointment without an assigned service date; assigned dates are checked against availability and required-by limits.
- Fixed cumulative payment accounting so the ₹1,000 advance and later balance payment both contribute to the invoice paid total and final Paid status.
- Added Punjabi, Malayalam, Odia, Assamese and Urdu to the language picker (in addition to existing languages; untranslated page copy falls back to English).
- Startup checks the SQLite header and integrity before running schema initialization. Invalid database files are left unchanged and an actionable error is raised.
- `run.bat` creates/uses a project-local `.venv`; `setuptools<81` is pinned for compatibility with the Razorpay SDK dependency on `pkg_resources`.
- See `SAFE_DATABASE_RECOVERY.md` before pointing the project at an existing database.


## Legacy payment safety migration

During startup, invoices with `advance_paid = 0` are reconciled from successful `payments` rows. If an invoice was already marked `Paid` but has no successful payment row, its total is recorded as paid to prevent the upgrade from asking the customer to pay it again. Existing non-zero `advance_paid` values are preserved. Review a database backup before upgrading production data.
