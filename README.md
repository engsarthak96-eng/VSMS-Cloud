# Vehicle Service Management System (VSMS) — Python Backend

Professional Flask + SQLite workshop management application with role-based access, vehicle/service workflow, job cards, billing, secure Razorpay checkout, AI chatbot and ML analytics.

## Run locally

```powershell
python -m pip install -r requirements.txt
copy .env.example .env
python app.py
```

Open `http://127.0.0.1:5000/`.

## Accounts


## Real payments

The project does **not** simulate successful payments. It uses Razorpay server-created orders and server-side HMAC signature verification. To accept real money, configure verified Razorpay LIVE credentials in the environment and complete the merchant/KYC/onboarding requirements with Razorpay. Never commit the secret key.

## Security included

- Werkzeug password hashing
- Secure session cookies
- CSRF protection for state-changing requests
- Login rate limiting
- Role-based authorization
- Customer ownership checks
- Parameterized SQLite queries
- Server-side payment signature verification
- No storage of card number, CVV or banking passwords
- No fake payment success

## AI / ML

`ai/analytics.py` uses scikit-learn Linear Regression on historical appointment counts to estimate next-day demand and provide a workshop trend insight. `chatbot.py` provides an offline Naive Bayes intent classifier for VSMS help queries.

## Reset local database

Stop Flask and delete `vsms.db` if you want a completely fresh installation. The app recreates the schema automatically on the next start.
