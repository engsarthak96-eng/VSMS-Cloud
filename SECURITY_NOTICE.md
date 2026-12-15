# Security notice

The supplied source archive contained local environment/secret files and a production example file with credential-like values. Those files were deliberately excluded or sanitized in this release.

1. Do not upload `.env` or `.vsms_secret_key` to GitHub, chat, or public storage.
2. Revoke/rotate any real Razorpay or Twilio credentials that were present in the uploaded archive's configuration example.
3. Create your own local `.env` from `.env.example` and use fresh provider credentials.
4. Keep database backups private because they may contain customer and transaction information.
