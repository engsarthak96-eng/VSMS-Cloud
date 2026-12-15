VSMS PROJECT HANDOFF — 21 OCT 2026

This bundle is based on the uploaded VSMS_Apppp.zip. The existing project already contains:
- Appointment search and filters (status, service, date, text search)
- Workshop calendar availability / closure handling and assigned service dates
- ₹1,000 advance booking flow and Razorpay payment verification
- Workshop name on the receipt and downloadable PDF receipt
- Twilio SMS + WhatsApp notification attempts after successful payment
- Language dictionaries and responsive web/PWA assets

IMPORTANT LIMITS / REAL-WORLD SETUP
1. An email address cannot receive SMS or WhatsApp. Customers need a real, verified phone number in their profile. Login email can receive an email only if SMTP/email delivery is separately configured; the email-enabled build can send notification email via SMTP when VSMS_EMAIL_ENABLED=1 and Gmail SMTP credentials are configured.
2. Real SMS/WhatsApp delivery requires valid Twilio credentials, an enabled sender, customer consent, and (for WhatsApp business-initiated messages) an approved template. Delivery can fail; check the Notifications table/logs and Twilio console.
3. Real Razorpay payments require the correct live keys and account approval. Use test keys for rehearsals; never put live keys in a shared ZIP.
4. The uploaded .env was intentionally not copied into this shareable bundle because it contains credential values. Copy .env.example to .env and enter your own credentials. Keep your original .env securely outside this ZIP if you need to preserve the existing configured account.
5. Existing SQLite database and its backup are included unchanged. The main vsms.db passed SQLite PRAGMA integrity_check at bundle preparation. Still make a separate backup before running migrations or live transactions.

RUN ON WINDOWS
  py -m venv .venv
  .venv\Scripts\activate
  python -m pip install --upgrade pip
  pip install -r requirements.txt
  copy .env.example .env
  python app.py

Open the local URL printed by Flask. Configure a public HTTPS URL in VSMS_PUBLIC_BASE_URL before sending receipt links to customers; localhost links will not work on their phones.

PRE-DEMO ACCEPTANCE TESTS
- Admin: filter appointments by each status, service, date and text; reset filters.
- Admin: close a date with a reason; verify customers see it unavailable; reopen/adjust date.
- Customer: book a Mon–Sat date, try a full/closed date, and verify the owner can assign another date.
- Customer: pay ₹1,000 using Razorpay TEST keys; confirm payment record and booking state.
- Receipt: verify workshop name, transaction details and PDF download.
- Email: configure Gmail SMTP and verify a test email arrives in the registered customer inbox; check Notifications logs for email status.
- Notification: use a consenting test phone and verify Twilio delivery logs for SMS and WhatsApp; do not assume success just because the app says payment succeeded.
- Check a desktop and a phone browser, and test each language selector.
- Verify login/register, customer/admin access separation, logout and invalid form submissions.

No software ZIP can honestly guarantee zero errors on every computer or guarantee third-party delivery. Run the acceptance tests on the target laptop and actual phone before the 24 Oct demonstration.
