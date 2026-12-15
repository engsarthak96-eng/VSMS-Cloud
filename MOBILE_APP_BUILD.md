# VSMS Mobile App Build

The current package is mobile-first and PWA-installable with the VSMS branded icon.

For a native Android/iOS app, keep the Flask backend as the central API and create a Flutter client. Required production inputs are:
- HTTPS public API base URL
- Firebase project for Android/iOS push notifications
- Android applicationId and SHA-1/SHA-256 signing configuration
- iOS bundle identifier and APNs capability
- release signing keys

Do not put Razorpay secret keys or Flask secret keys inside a mobile app.
