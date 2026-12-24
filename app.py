import os, secrets, uuid
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from flask_sqlalchemy import SQLAlchemy
from authlib.integrations.flask_client import OAuth
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
app.config["ADMIN_EMAIL"] = os.environ.get("ADMIN_EMAIL", "")
db_url = os.environ.get("DATABASE_URL", "sqlite:///ae_top_up.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

oauth = OAuth(app)
google = oauth.register(
    name="google", client_id=os.environ.get("GOOGLE_CLIENT_ID"),
    client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"}
)

DIAMONDS = [("25 Diamond",23),("50 Diamond",39),("115 Diamond",79),("240 Diamond",158),
("355 Diamond",237),("505 Diamond",339),("610 Diamond",400),("850 Diamond",558),
("1090 Diamond",716),("1240 Diamond",800),("1720 Diamond",1116),("2090 Diamond",1358),
("2530 Diamond",1600),("4010 Diamond",2560),("5060 Diamond",3200)]
PACKAGES = {
"UID Diamond": DIAMONDS,
"Weekly & Monthly": [("Weekly",158),("Monthly",790)],
"Level Up Pass": [("Level-6",42),("Level-10",75),("Level-15",75),("Level-20",75),("Level-25",75),("Level-30",105)],
"FF Like": [("200 Like - 1 Day",5),("440 Like - 2 Day",10),("660 Like - 3 Day",15),
("1540 Like - 7 Day",35),("3300 Like - 15 Day",75),("6600 Like - 30 Day",150),("13200 Like - 60 Day",300)]
}

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(180), unique=True, nullable=False)
    name = db.Column(db.String(120), default="Player")
    wallet = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Deposit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    method = db.Column(db.String(20), nullable=False)
    trxid = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), default="Pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_at = db.Column(db.DateTime)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_code = db.Column(db.String(30), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    package = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    player_uid = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(20), default="Processing")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(24)
    return session["_csrf"]
app.jinja_env.globals["csrf_token"] = csrf_token

@app.before_request
def protect_post():
    if request.method == "POST":
        token = request.form.get("_csrf")
        if not token or token != session.get("_csrf"):
            abort(400, "নিরাপত্তা যাচাই ব্যর্থ হয়েছে। পেজ রিফ্রেশ করে আবার চেষ্টা করুন।")

def current_user():
    email = session.get("email")
    return User.query.filter_by(email=email).first() if email else None

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("আগে Google দিয়ে লগইন করুন।", "error")
            return redirect(url_for("home"))
        return fn(*args, **kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        u = current_user()
        if not u or not os.environ.get("ADMIN_EMAIL") or u.email.lower() != os.environ["ADMIN_EMAIL"].lower():
            abort(403)
        return fn(*args, **kwargs)
    return wrapped

@app.route("/")
def home():
    u = current_user()
    return render_template("index.html", user=u, packages=PACKAGES,
        bkash=os.environ.get("BKASH_NUMBER","01952130375"),
        nagad=os.environ.get("NAGAD_NUMBER","01909666245"))

@app.route("/login")
def login():
    if not google.client_id or not google.client_secret:
        flash("Google Login চালু করতে GOOGLE_CLIENT_ID এবং GOOGLE_CLIENT_SECRET সেট করুন।", "error")
        return redirect(url_for("home"))
    return google.authorize_redirect(url_for("auth_callback", _external=True))

@app.route("/auth/callback")
def auth_callback():
    token = google.authorize_access_token()
    info = token.get("userinfo") or google.get("https://openidconnect.googleapis.com/v1/userinfo").json()
    email = info.get("email")
    if not email:
        abort(400)
    u = User.query.filter_by(email=email).first()
    if not u:
        u = User(email=email, name=info.get("name") or "Player")
        db.session.add(u)
    u.name = info.get("name") or u.name
    db.session.commit()
    session["email"] = email
    return redirect(url_for("home"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/deposit", methods=["POST"])
@login_required
def deposit():
    amount = request.form.get("amount", type=int)
    method = request.form.get("method","")
    trxid = request.form.get("trxid","").strip()
    if not amount or amount < 10 or amount > 50000 or method not in ("bKash","Nagad") or len(trxid) < 5:
        flash("সঠিক Amount, Payment Method এবং TrxID দিন।", "error")
    else:
        db.session.add(Deposit(user_id=current_user().id, amount=amount, method=method, trxid=trxid))
        db.session.commit()
        flash("ডিপোজিট রিকোয়েস্ট জমা হয়েছে। Admin যাচাই না করা পর্যন্ত Wallet-এ টাকা যোগ হবে না।", "success")
    return redirect(url_for("home")+"#wallet")

@app.route("/order", methods=["POST"])
@login_required
def order():
    category = request.form.get("category","")
    package = request.form.get("package","")
    uid = request.form.get("uid","").strip()
    price = next((p for n,p in PACKAGES.get(category,[]) if n == package), None)
    u = current_user()
    if price is None or not uid or len(uid) > 40:
        flash("প্যাকেজ নির্বাচন করুন এবং সঠিক Player UID দিন।", "error")
    elif u.wallet < price:
        flash("আপনার Wallet Balance পর্যাপ্ত নয়। আগে Add Money করুন।", "error")
    else:
        u.wallet -= price
        code = "AET" + uuid.uuid4().hex[:9].upper()
        db.session.add(Order(order_code=code,user_id=u.id,category=category,package=package,price=price,player_uid=uid))
        db.session.commit()
        flash("অর্ডার তৈরি হয়েছে। Order ID: " + code, "success")
    return redirect(url_for("home")+"#packages")

@app.route("/uid-check", methods=["POST"])
def uid_check():
    uid = request.form.get("uid","").strip()
    if not uid:
        flash("UID লিখুন।", "error")
    else:
        flash("UID জমা হয়েছে: " + uid + "। আসল In-game Name দেখাতে অনুমোদিত UID Lookup API সংযুক্ত করতে হবে।", "info")
    return redirect(url_for("home")+"#uid-checker")

@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html", user=current_user(),
        deposits=Deposit.query.order_by(Deposit.created_at.desc()).all(),
        orders=Order.query.order_by(Order.created_at.desc()).all(),
        users=User.query.order_by(User.created_at.desc()).all())

@app.route("/admin/deposit/<int:deposit_id>/<action>", methods=["POST"])
@admin_required
def deposit_action(deposit_id, action):
    d = Deposit.query.get_or_404(deposit_id)
    if d.status == "Pending" and action in ("approve","reject"):
        if action == "approve":
            u = db.session.get(User, d.user_id)
            u.wallet += d.amount
            d.status = "Approved"
            d.approved_at = datetime.utcnow()
        else:
            d.status = "Rejected"
        db.session.commit()
    return redirect(url_for("admin"))

@app.route("/admin/order/<int:order_id>", methods=["POST"])
@admin_required
def order_action(order_id):
    o = Order.query.get_or_404(order_id)
    status = request.form.get("status")
    if status in ("Processing","Completed","Rejected"):
        o.status = status
        db.session.commit()
    return redirect(url_for("admin"))

@app.route("/admin/wallet/<int:user_id>", methods=["POST"])
@admin_required
def wallet_action(user_id):
    u = db.session.get(User, user_id) or abort(404)
    amount = request.form.get("amount", type=int)
    if amount is not None and -50000 <= amount <= 50000 and u.wallet + amount >= 0:
        u.wallet += amount
        db.session.commit()
    return redirect(url_for("admin"))

@app.route("/my-orders")
@login_required
def my_orders():
    orders = Order.query.filter_by(user_id=current_user().id).order_by(Order.created_at.desc()).all()
    return render_template("orders.html", user=current_user(), orders=orders)

@app.errorhandler(403)
def forbidden(e):
    return "Admin access denied. ADMIN_EMAIL ঠিক আছে কি না যাচাই করুন।", 403

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
