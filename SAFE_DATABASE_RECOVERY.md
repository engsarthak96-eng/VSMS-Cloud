# Safe database recovery (read before replacing any database)

VSMS uses SQLite and keeps the database at `vsms.db` by default. This source ZIP intentionally does not contain or overwrite your database.

1. Stop the VSMS server.
2. Copy the current `vsms.db` to a separate backup location. Never edit the only copy.
3. Check the database header. A valid SQLite header is exactly `SQLite format 3` followed by a NUL byte (`00`). Do not globally replace bytes in the file; that can destroy legitimate stored data.
4. Check candidate databases with `python -c "import sqlite3; c=sqlite3.connect(r'E:\VSMS_Appp(use)\vsms.db'); print(c.execute('PRAGMA integrity_check').fetchone()); c.close()"`. Only a result of `('ok',)` indicates the integrity check passed.
5. If another known VSMS folder has a valid database, back it up first and test it before pointing VSMS at it. You can set `VSMS_DB_PATH` in `.env` to an absolute path. Do not point the app at an unverified file.
6. If no valid copy exists, preserve the original and use a SQLite recovery specialist/tool on a copy. This app will refuse to initialize a file with an invalid SQLite header rather than attempting to mutate it.

Never paste `RAZORPAY_KEY_SECRET` or `TWILIO_AUTH_TOKEN` into chat or commit them to Git.
