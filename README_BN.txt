AE TOP UP — নতুন সম্পূর্ণ Flask প্রজেক্ট

চালানোর নিয়ম (লোকাল):
1) Python 3.10+ ইনস্টল করুন
2) টার্মিনালে: pip install -r requirements.txt
3) SECRET_KEY, ADMIN_EMAIL, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET environment variable সেট করুন
4) python app.py চালান; অথবা gunicorn app:app

Render:
Build Command: pip install -r requirements.txt
Start Command: gunicorn app:app
Environment Variables:
SECRET_KEY = শক্তিশালী random secret
ADMIN_EMAIL = আপনার Google account email
GOOGLE_CLIENT_ID = Google OAuth client ID
GOOGLE_CLIENT_SECRET = Google OAuth client secret
DATABASE_URL = Render PostgreSQL connection string
BKASH_NUMBER = 01952130375 (ঐচ্ছিক)
NAGAD_NUMBER = 01909666245 (ঐচ্ছিক)

Google OAuth:
Google Cloud Console-এ OAuth Web Client তৈরি করুন এবং Authorized redirect URI-তে
https://YOUR-RENDER-SERVICE.onrender.com/auth/callback যোগ করুন।

যা কাজ করে:
- Google OAuth login (credentials বসালে)
- Wallet balance, bKash/Nagad deposit request
- Admin manual deposit approve/reject; approve একবারই wallet credit করে
- সব ক্যাটাগরির package order, wallet balance check ও deduction
- Unique Order ID, customer order history/status
- Admin order status, customer wallet adjustment

যা বাইরের অনুমোদিত সেবা ছাড়া স্বয়ংক্রিয় নয়:
- bKash/Nagad auto verification: official merchant API credentials প্রয়োজন।
- UID থেকে আসল in-game name: authorized UID lookup API প্রয়োজন।
- Diamond/Like delivery: authorized top-up provider API প্রয়োজন; আপাতত Admin order status ম্যানুয়ালি আপডেট করবেন।

নিরাপত্তা:
- সব POST form-এ session CSRF token যাচাই হয়।
- Admin route শুধু ADMIN_EMAIL-এর জন্য।
- Production-এ অবশ্যই SECRET_KEY পরিবর্তন করুন।
- এই starter project-এর আগে বাস্তব লেনদেনের জন্য merchant/provider integration ও পরীক্ষা সম্পন্ন করুন।
