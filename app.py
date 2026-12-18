import os, uuid
from decimal import Decimal, InvalidOperation
from functools import wraps
from urllib.parse import quote
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-secret-before-deployment")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///shop.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "customer_login"
login_manager.login_message = "Please log in to continue."
SHOP_NAME = "Sri Ganapathy Pottery"
PHONE = os.getenv("SHOP_PHONE", "09843848787")
WHATSAPP = os.getenv("WHATSAPP_NUMBER", "919843848787")
SHOP_ADDRESS = "Auroville Rd, near Pichandikulam Bridge, Auroville, Kuilapalayam, Bommayapalayam, Tamil Nadu 605101"
UPI_ID = os.getenv("UPI_ID", "")
UPI_NAME = os.getenv("UPI_NAME", "Sri Ganapathy Pottery")

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    phone = db.Column(db.String(20), default="")
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(80), default="Pottery")
    description = db.Column(db.Text, default="")
    price = db.Column(db.Numeric(10, 2), nullable=False)
    stock = db.Column(db.Integer, default=0)
    image = db.Column(db.String(255), default="")
    active = db.Column(db.Boolean, default=True)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=False)
    items_json = db.Column(db.Text, nullable=False)
    total = db.Column(db.Numeric(10, 2), nullable=False)
    payment_method = db.Column(db.String(30), nullable=False)
    payment_status = db.Column(db.String(30), default="Pending")
    status = db.Column(db.String(30), default="Received")
    created_at = db.Column(db.DateTime, server_default=db.func.now())

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@app.context_processor
def inject_globals():
    return dict(shop_name=SHOP_NAME, shop_phone=PHONE, whatsapp=WHATSAPP,
                shop_address=SHOP_ADDRESS, cart_count=sum(session.get("cart", {}).values()),
                upi_id=UPI_ID)

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

def allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in {"png", "jpg", "jpeg", "webp"}

@app.route("/")
def home():
    products = Product.query.filter_by(active=True).order_by(Product.id.desc()).limit(8).all()
    return render_template("index.html", products=products)

@app.route("/shop")
def shop():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    query = Product.query.filter_by(active=True)
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%"))
    if category:
        query = query.filter_by(category=category)
    products = query.order_by(Product.id.desc()).all()
    categories = [r[0] for r in db.session.query(Product.category).filter_by(active=True).distinct().all()]
    return render_template("shop.html", products=products, categories=categories, q=q, selected_category=category)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = Product.query.filter_by(id=product_id, active=True).first_or_404()
    return render_template("product.html", product=product)

@app.route("/cart")
def cart():
    cart_data = session.get("cart", {})
    products, total = [], Decimal("0.00")
    for pid, qty in cart_data.items():
        product = db.session.get(Product, int(pid))
        if product and product.active:
            line = product.price * qty
            products.append({"product": product, "qty": qty, "line": line})
            total += line
    return render_template("cart.html", items=products, total=total)

@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
    product = Product.query.filter_by(id=product_id, active=True).first_or_404()
    qty = max(1, min(int(request.form.get("quantity", 1)), 20))
    if product.stock < qty:
        flash("Requested quantity is not available.", "error")
        return redirect(url_for("product_detail", product_id=product.id))
    cart_data = session.get("cart", {})
    key = str(product.id)
    cart_data[key] = min(cart_data.get(key, 0) + qty, product.stock)
    session["cart"] = cart_data
    flash("Added to cart.", "success")
    return redirect(request.referrer or url_for("shop"))

@app.post("/cart/update")
def update_cart():
    cart_data = session.get("cart", {})
    for key, value in request.form.items():
        if key.startswith("qty_"):
            pid = key[4:]
            try:
                qty = int(value)
                product = db.session.get(Product, int(pid))
                if product and qty > 0:
                    cart_data[pid] = min(qty, product.stock)
                else:
                    cart_data.pop(pid, None)
            except ValueError:
                pass
    session["cart"] = cart_data
    return redirect(url_for("cart"))

@app.post("/cart/remove/<int:product_id>")
def remove_from_cart(product_id):
    cart_data = session.get("cart", {})
    cart_data.pop(str(product_id), None)
    session["cart"] = cart_data
    return redirect(url_for("cart"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    if request.method == "POST":
        name, email = request.form.get("name", "").strip(), request.form.get("email", "").strip().lower()
        phone, password = request.form.get("phone", "").strip(), request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, valid email and a password with at least 8 characters.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
        else:
            user = User(name=name, email=email, phone=phone)
            user.set_password(password)
            db.session.add(user); db.session.commit()
            login_user(user)
            flash("Account created successfully.", "success")
            return redirect(url_for("home"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def customer_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user)
            return redirect(request.args.get("next") or url_for("home"))
        flash("Email or password is incorrect.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
@login_required
def customer_logout():
    logout_user()
    return redirect(url_for("home"))

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart_data = session.get("cart", {})
    lines, total = [], Decimal("0.00")
    for pid, qty in cart_data.items():
        product = db.session.get(Product, int(pid))
        if product and product.active and qty <= product.stock:
            line = product.price * qty
            lines.append((product, qty, line))
            total += line
    if not lines:
        flash("Your cart is empty or an item is unavailable.", "error")
        return redirect(url_for("cart"))
    if request.method == "POST":
        address = request.form.get("address", "").strip()
        phone = request.form.get("phone", "").strip()
        method = request.form.get("payment_method", "COD")
        if not address or not phone or method not in {"COD", "UPI", "WHATSAPP"}:
            flash("Please complete your delivery details.", "error")
            return redirect(url_for("checkout"))
        for product, qty, _ in lines:
            if product.stock < qty:
                flash(f"Only {product.stock} left for {product.name}.", "error")
                return redirect(url_for("cart"))
        summary = []
        for product, qty, line in lines:
            summary.append({"name": product.name, "qty": qty, "unit_price": str(product.price), "line_total": str(line)})
            product.stock -= qty
        order = Order(customer_id=current_user.id, customer_name=current_user.name, phone=phone,
                      address=address, items_json=json.dumps(summary), total=total,
                      payment_method=method, payment_status="Pending",
                      status="Awaiting payment" if method == "UPI" else "Received")
        db.session.add(order); db.session.commit()
        session["cart"] = {}
        if method == "WHATSAPP":
            msg = f"Hello {SHOP_NAME}, I placed order #{order.id}. Total: INR {total}. Please confirm my order."
            return redirect(f"https://wa.me/{WHATSAPP}?text={quote(msg)}")
        if method == "UPI" and UPI_ID:
            upi = f"upi://pay?pa={quote(UPI_ID)}&pn={quote(UPI_NAME)}&am={total}&cu=INR&tn={quote('Order '+str(order.id))}"
            return render_template("payment.html", order=order, upi_link=upi)
        if method == "UPI":
            flash("UPI is not configured yet. Please contact the shop or use COD.", "error")
            return redirect(url_for("orders"))
        flash(f"Order #{order.id} placed. Payment is due on delivery.", "success")
        return redirect(url_for("orders"))
    return render_template("checkout.html", lines=lines, total=total)

@app.route("/orders")
@login_required
def orders():
    user_orders = Order.query.filter_by(customer_id=current_user.id).order_by(Order.id.desc()).all()
    return render_template("orders.html", orders=user_orders)

# Hidden admin URL: set ADMIN_PATH in .env. Do not publish it in customer navigation.
ADMIN_PATH = os.getenv("ADMIN_PATH", "sgp-private-control")
@app.route("/" + ADMIN_PATH, methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        username = os.getenv("ADMIN_USERNAME", "owner")
        password_hash = os.getenv("ADMIN_PASSWORD_HASH", "")
        password_plain = os.getenv("ADMIN_PASSWORD", "")
        entered_user = request.form.get("username", "")
        entered_pass = request.form.get("password", "")
        valid_password = check_password_hash(password_hash, entered_pass) if password_hash else (password_plain and entered_pass == password_plain)
        if entered_user == username and valid_password:
            session.clear()
            session["is_admin"] = True
            flash("Welcome to the owner dashboard.", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin credentials.", "error")
    return render_template("admin/login.html")

@app.route("/owner/dashboard")
@admin_required
def admin_dashboard():
    return render_template("admin/dashboard.html",
        products=Product.query.order_by(Product.id.desc()).all(),
        orders=Order.query.order_by(Order.id.desc()).limit(30).all(),
        customer_count=User.query.count(), order_count=Order.query.count())

@app.route("/owner/products", methods=["GET", "POST"])
@admin_required
def admin_products():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        try:
            price = Decimal(request.form.get("price", "0"))
            stock = max(0, int(request.form.get("stock", "0")))
        except (InvalidOperation, ValueError):
            flash("Enter a valid price and stock quantity.", "error")
            return redirect(url_for("admin_products"))
        if not name or price <= 0:
            flash("Product name and a price greater than zero are required.", "error")
            return redirect(url_for("admin_products"))
        image_name = ""
        file = request.files.get("image")
        if file and file.filename:
            if not allowed_image(file.filename):
                flash("Upload JPG, PNG or WEBP images only.", "error")
                return redirect(url_for("admin_products"))
            ext = secure_filename(file.filename).rsplit(".", 1)[1].lower()
            image_name = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], image_name))
        product = Product(name=name, category=request.form.get("category", "Pottery").strip(),
                          description=request.form.get("description", "").strip(),
                          price=price, stock=stock, image=image_name)
        db.session.add(product); db.session.commit()
        flash("Product added successfully.", "success")
        return redirect(url_for("admin_products"))
    return render_template("admin/products.html", products=Product.query.order_by(Product.id.desc()).all())

@app.post("/owner/products/<int:product_id>/delete")
@admin_required
def delete_product(product_id):
    product = db.session.get(Product, product_id) or abort(404)
    product.active = False
    db.session.commit()
    flash("Product hidden from the shop.", "success")
    return redirect(url_for("admin_products"))

@app.post("/owner/orders/<int:order_id>")
@admin_required
def update_order(order_id):
    order = db.session.get(Order, order_id) or abort(404)
    status = request.form.get("status")
    if status in {"Received", "Processing", "Shipped", "Delivered", "Cancelled", "Awaiting payment"}:
        order.status = status
        db.session.commit()
        flash("Order status updated.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/owner/logout")
@admin_required
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("home"))

@app.errorhandler(413)
def too_large(_):
    flash("Image is too large. Maximum upload size is 5 MB.", "error")
    return redirect(request.referrer or url_for("admin_products"))

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "False").lower() == "true")
