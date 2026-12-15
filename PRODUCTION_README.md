# VSMS Production / Presentation Launch

## Important
This package contains no simulated payment success and no hard-coded demo credentials.

## Presentation on the same Wi-Fi
Run `run_production.bat`. Find the PC IPv4 address with `ipconfig`, then open:
`http://PC_IP:8000/` on another phone/PC on the same network.
Windows Firewall must allow inbound TCP 8000 for a private network.

## Public India-wide deployment
A public website requires a server/cloud host, HTTPS domain, and persistent database/storage. Do NOT expose the Windows development machine directly to the Internet.

For a real multi-user deployment, move the database from SQLite to a managed PostgreSQL database before production. SQLite is kept here for the presentation/local build and single-server small deployments.

## Payments
Configure real Razorpay credentials in an uncommitted `.env`. Never put the secret in HTML/JavaScript, Git, screenshots, or chat.
The application creates the Razorpay order server-side and verifies the payment signature server-side. It does not mark an invoice Paid from frontend-only input.

## Health check
`GET /health` returns JSON `status=ok` only when the application and database connection are healthy.

## Security baseline
- Password hashing with Werkzeug
- CSRF checks on state-changing requests
- Role-based access
- Customer ownership checks
- Parameterized SQL
- Login throttling
- Secure/HttpOnly/SameSite session cookies
- Server-side Razorpay signature verification
- No card/CVV/banking-password storage

## Before calling it production
Run automated tests, load tests, backup/restore tests, payment webhook/reconciliation tests, HTTPS checks, dependency vulnerability scanning, and PostgreSQL migration tests.


## Mobile-first customer experience
The customer portal now includes an Android/iOS-oriented responsive shell: a clickable customer avatar opens the full Profile page, a five-item bottom navigation is used on small screens, touch targets are enlarged, and profile/password forms are optimized for mobile keyboards. The manifest and service-worker shell are included as optional PWA groundwork. This does not by itself mean a native Android/iOS application has been published.


## Premium 2026 UX update
- Admin profile avatar is clickable and opens an account menu with email, profile, edit/save path, settings and secure logout.
- Admin sidebar is scroll-safe so account links no longer overlap the navigation.
- Customer live tracking polls the server every 2 seconds and job-card status changes automatically propagate to the customer appointment status.
- Browser/PWA notifications can surface service updates when notification permission is granted.
- Customer dashboard includes an AI-assisted, history-based next-service recommendation. It is deliberately labelled history-based; it does not invent mileage or vehicle telemetry.
- VSMS now includes a professional app icon, PWA manifest icons and installable mobile-web groundwork.
- Razorpay checkout remains server-order + server-signature verified; no simulated payment success is used.

## Android / iOS note
This package is installable as a PWA today on supported mobile browsers. A true native Android/iOS release with FCM/APNs push notifications requires a native Flutter/React Native build plus the workshop's Firebase/push credentials and an HTTPS API endpoint. Those credentials are not embedded in this package.
