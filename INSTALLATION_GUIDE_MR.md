# VSMS – Installation Guide (Windows / Linux / Mac)

## 1. आवश्यक गोष्टी
- Python 3.10 किंवा नवीन (python.org वरून; install करताना "Add Python to PATH" tick करा)

## 2. ZIP extract करा
`VSMS_Luxury_Final.zip` -> Right click -> Extract All. नंतर `VSMS_Appp` folder उघडा.

## 3. चालवा (Windows – सर्वात सोपे)
`run.bat` वर double-click करा. पहिल्यांदा dependencies आपोआप install होतील.
मग browser मध्ये उघडा: http://127.0.0.1:5000

## 3b. Manual (सर्व OS)
```
cd VSMS_Appp
python -m venv venv
venv\Scripts\activate        (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
python app.py
```

## 4. Theme / Dark mode
वरच्या bar मधील palette icon दाबा -> Light/Dark + 5 themes निवडा.

## 5. Razorpay / Email / SMS
`.env.example` copy करून `.env` बनवा आणि keys भरा (GMAIL_EMAIL_SETUP.md पहा).

## 6. Test (optional)
```
python test_backend.py
python test_all_pages.py
```

## 7. जुना data
जुनी `vsms.db` file याच folder मध्ये ठेवल्यास सर्व data तसाच राहतो. Update करण्यापूर्वी तिची copy ठेवा.

## समस्या?
- Page जुना दिसतो: Ctrl+F5 दाबा.
- Port busy: दुसरा app बंद करा किंवा `PORT` बदला.
