VSMS Gmail SMTP setup (email notifications)
==========================================

1. Sign into the Gmail account you want VSMS to send from.
2. Enable Google Account 2-Step Verification.
3. Visit https://myaccount.google.com/apppasswords and create an App Password named VSMS. Google may not offer this option on some managed/advanced-protection accounts.
4. Copy the 16-character App Password once. Do not share it or paste it into chat.
5. In the VSMS project folder, copy .env.example to .env (if .env already exists, edit it rather than overwriting it).
6. Set these values in .env:
   VSMS_EMAIL_ENABLED=1
   VSMS_EMAIL_HOST=smtp.gmail.com
   VSMS_EMAIL_PORT=587
   VSMS_EMAIL_FROM=your-full-gmail-address@gmail.com
   VSMS_EMAIL_PASSWORD=your-16-character-app-password
7. Save .env and restart the Flask server.
8. Register/use a test customer account with an inbox you control. Trigger registration or a test booking notification, then verify inbox and spam folder. Check the Notifications table/logs if delivery fails.

Security: never use your normal Gmail password. Never upload/share .env or commit it to Git. Email delivery is attempted when VSMS sends customer notifications; it is logged separately from SMS/WhatsApp. SMTP acceptance does not guarantee inbox delivery.
