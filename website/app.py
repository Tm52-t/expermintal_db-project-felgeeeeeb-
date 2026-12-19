import os
from decimal import Decimal
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for, abort
from werkzeug.security import check_password_hash, generate_password_hash
from db import close_db, db_error_msg, get_db, transaction

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "zanussi-lite-secret")
app.teardown_appcontext(close_db)

PAYMENT_METHODS = ["Credit Card", "Cash on Delivery", "InstaPay", "Vodafone Cash"]


def login_required(fn):
    @wraps(fn)
    def wrap(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrap


def customer_required(fn):
    @wraps(fn)
    def wrap(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in as a customer.", "warning")
            return redirect(url_for("login"))
        if session.get("role") != "customer":
            flash("Cart and checkout are for customer accounts only.", "info")
            return redirect(url_for("admin_products"))
        return fn(*args, **kwargs)
    return wrap


def admin_required(fn):
    @wraps(fn)
    def wrap(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrap


def product_img(pid):
    for ext in ("jpg", "png", "webp"):
        rel = f"images/products/product_{pid}.{ext}"
        full = os.path.join(app.static_folder, rel)
        if os.path.exists(full):
            return url_for("static", filename=rel)
    return None


@app.context_processor
def inject_counts():
    cart_qty = 0
    if session.get("role") == "customer":
        with get_db().cursor() as cur:
            cur.execute("SELECT COALESCE(SUM(quantity), 0) AS q FROM cart_items WHERE user_id=%s", (session["user_id"],))
            cart_qty = int(cur.fetchone()["q"])
    return {"nav_cart_qty": cart_qty, "product_img": product_img}


# --- C2: Catalog & Product Search (Customers + Admins + Visitors) ------------
@app.route("/")
@app.route("/products")
def catalog():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", "").strip()
    avail = request.args.get("availability", "all").strip()
    clauses, params = [], []
    if session.get("role") != "admin":
        clauses.append("p.is_active = 1")
    if q:
        clauses.append("(p.name LIKE %s OR p.description LIKE %s)")
        params.extend([f"%{q}%", f"%{q}%"])
    if cat:
        clauses.append("p.category = %s")
        params.append(cat)
    if avail == "in_stock":
        clauses.append("p.stock > 0")
    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_db().cursor() as cur:
        cur.execute("SELECT DISTINCT category FROM products ORDER BY category")
        categories = [r["category"] for r in cur.fetchall()]
        cur.execute(
            f"SELECT p.*, s.name AS supplier_name FROM products p JOIN suppliers s ON s.supplier_id=p.supplier_id {where_sql} ORDER BY p.product_id",
            tuple(params),
        )
        products = cur.fetchall()
    return render_template("catalog.html", products=products, categories=categories, q=q, cat=cat, avail=avail)


@app.route("/products/<int:pid>")
def product_detail(pid):
    with get_db().cursor() as cur:
        cur.execute("SELECT p.*, s.name AS supplier_name FROM products p JOIN suppliers s ON s.supplier_id=p.supplier_id WHERE p.product_id=%s", (pid,))
        p = cur.fetchone()
    if not p or (not p["is_active"] and session.get("role") != "admin"):
        abort(404)
    return render_template("product.html", p=p)


# --- C1: Account (Signup, Login, Logout, Profile) ----------------------------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        f = request.form
        if not all([f.get("full_name"), f.get("email"), f.get("password"), f.get("phone"), f.get("address")]):
            flash("All fields are required.", "danger")
            return render_template("signup.html")
        try:
            with transaction() as cur:
                cur.execute(
                    "INSERT INTO users (full_name, email, password_hash, phone, address, role) VALUES (%s,%s,%s,%s,%s,'customer')",
                    (f["full_name"].strip(), f["email"].strip().lower(), generate_password_hash(f["password"], method="pbkdf2:sha256"), f["phone"].strip(), f["address"].strip()),
                )
                uid = cur.lastrowid
            session.update({"user_id": uid, "full_name": f["full_name"].strip(), "role": "customer"})
            flash("Account created successfully!", "success")
            return redirect(url_for("catalog"))
        except Exception as exc:
            flash(db_error_msg(exc), "danger")
    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        with get_db().cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email=%s", (email,))
            u = cur.fetchone()
        if not u or not check_password_hash(u["password_hash"], pw):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")
        session.clear()
        session.update({"user_id": u["user_id"], "full_name": u["full_name"], "role": u["role"]})
        flash(f"Welcome, {u['full_name']}!", "success")
        return redirect(url_for("admin_products" if u["role"] == "admin" else "catalog"))
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("catalog"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    uid = session["user_id"]
    if request.method == "POST":
        f = request.form
        try:
            with transaction() as cur:
                cur.execute(
                    "UPDATE users SET full_name=%s, email=%s, phone=%s, address=%s WHERE user_id=%s",
                    (f["full_name"].strip(), f["email"].strip().lower(), f["phone"].strip(), f["address"].strip(), uid),
                )
                if f.get("new_password"):
                    cur.execute("UPDATE users SET password_hash=%s WHERE user_id=%s", (generate_password_hash(f["new_password"], method="pbkdf2:sha256"), uid))
            session["full_name"] = f["full_name"].strip()
            flash("Profile updated.", "success")
        except Exception as exc:
            flash(db_error_msg(exc), "danger")
    with get_db().cursor() as cur:
        cur.execute("SELECT full_name, email, phone, address, role FROM users WHERE user_id=%s", (uid,))
        user = cur.fetchone()
    return render_template("profile.html", user=user)


# --- C3, C4, C5: Cart, Atomic Checkout & Past Orders -------------------------
def eval_promo(cur, code, subtotal):
    code = (code or "").strip().upper()
    if not code:
        return None, Decimal("0.00"), None
    cur.execute("SELECT * FROM promo_codes WHERE UPPER(code)=%s FOR UPDATE", (code,))
    p = cur.fetchone()
    if not p:
        return None, Decimal("0.00"), f"Promo code '{code}' not found."
    if not p["is_active"]:
        return None, Decimal("0.00"), "Promo code is inactive."
    cur.execute("SELECT NOW() > %s AS exp", (p["expires_at"],))
    if cur.fetchone()["exp"]:
        return None, Decimal("0.00"), "Promo code has expired."
    if p["max_uses"] is not None:
        cur.execute("SELECT COUNT(*) AS c FROM orders WHERE promo_id=%s AND status<>'cancelled'", (p["promo_id"],))
        if cur.fetchone()["c"] >= p["max_uses"]:
            return None, Decimal("0.00"), "Promo code usage limit reached."
    if subtotal < Decimal(str(p["min_order"])):
        return None, Decimal("0.00"), f"Minimum order for '{code}' is {p['min_order']} EGP."
    val = Decimal(str(p["discount_value"]))
    disc = (subtotal * val / Decimal("100")).quantize(Decimal("0.01")) if p["discount_type"] == "percent" else val
    return p, min(disc, subtotal), None


@app.route("/cart")
@customer_required
def cart():
    with get_db().cursor() as cur:
        cur.execute(
            """SELECT c.product_id, c.quantity, p.name, p.price, p.stock, (c.quantity * p.price) AS line_total
                 FROM cart_items c JOIN products p ON p.product_id=c.product_id WHERE c.user_id=%s""",
            (session["user_id"],),
        )
        items = cur.fetchall()
    total = sum((Decimal(str(i["line_total"])) for i in items), Decimal("0.00"))
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/add", methods=["POST"])
@customer_required
def cart_add():
    pid = request.form.get("product_id", type=int)
    qty = request.form.get("quantity", default=1, type=int)
    try:
        with transaction() as cur:
            cur.execute("SELECT quantity FROM cart_items WHERE user_id=%s AND product_id=%s FOR UPDATE", (session["user_id"], pid))
            row = cur.fetchone()
            if row:
                cur.execute("UPDATE cart_items SET quantity=%s WHERE user_id=%s AND product_id=%s", (row["quantity"] + qty, session["user_id"], pid))
            else:
                cur.execute("INSERT INTO cart_items (user_id, product_id, quantity) VALUES (%s,%s,%s)", (session["user_id"], pid, qty))
        flash("Added to cart.", "success")
    except Exception as exc:
        flash(db_error_msg(exc), "danger")
    return redirect(request.referrer or url_for("cart"))


@app.route("/cart/update", methods=["POST"])
@customer_required
def cart_update():
    pid = request.form.get("product_id", type=int)
    qty = request.form.get("quantity", type=int)
    try:
        with transaction() as cur:
            if qty <= 0:
                cur.execute("DELETE FROM cart_items WHERE user_id=%s AND product_id=%s", (session["user_id"], pid))
            else:
                cur.execute("UPDATE cart_items SET quantity=%s WHERE user_id=%s AND product_id=%s", (qty, session["user_id"], pid))
        flash("Cart updated.", "success")
    except Exception as exc:
        flash(db_error_msg(exc), "danger")
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["GET", "POST"])
@customer_required
def checkout():
    uid = session["user_id"]
    with get_db().cursor() as cur:
        cur.execute("SELECT address FROM users WHERE user_id=%s", (uid,))
        user_addr = cur.fetchone()["address"]
        cur.execute(
            "SELECT c.product_id, c.quantity, p.name, p.price, (c.quantity*p.price) AS line_total FROM cart_items c JOIN products p ON p.product_id=c.product_id WHERE c.user_id=%s",
            (uid,),
        )
        items = cur.fetchall()
    if not items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("catalog"))

    subtotal = sum((Decimal(str(i["line_total"])) for i in items), Decimal("0.00"))
    promo_code = request.values.get("promo_code", "").strip().upper()
    discount = Decimal("0.00")

    if request.method == "POST":
        action = request.form.get("action", "place")
        addr = request.form.get("shipping_address", user_addr).strip()
        pm = request.form.get("payment_method", "Credit Card")
        if action == "apply_promo":
            with get_db().cursor() as cur:
                _, discount, err = eval_promo(cur, promo_code, subtotal)
            flash(err or f"Promo '{promo_code}' applied (-{discount:.2f} EGP).", "warning" if err else "success")
            return render_template("checkout.html", items=items, subtotal=subtotal, discount=discount, final=subtotal - discount, promo_code=promo_code, addr=addr, methods=PAYMENT_METHODS, selected_pm=pm)
        try:
            with transaction() as cur:
                cur.execute(
                    "SELECT c.product_id, c.quantity, p.price FROM cart_items c JOIN products p ON p.product_id=c.product_id WHERE c.user_id=%s FOR UPDATE",
                    (uid,),
                )
                locked = cur.fetchall()
                if not locked:
                    raise ValueError("Cart is empty.")
                tx_sub = sum((Decimal(str(x["price"])) * x["quantity"] for x in locked), Decimal("0.00"))
                promo, disc, err = eval_promo(cur, promo_code, tx_sub)
                if err:
                    raise ValueError(err)
                cur.execute(
                    "INSERT INTO orders (user_id, promo_id, shipping_address, payment_method, discount_amount) VALUES (%s,%s,%s,%s,%s)",
                    (uid, promo["promo_id"] if promo else None, addr, pm, disc),
                )
                oid = cur.lastrowid
                for x in locked:
                    cur.execute("INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)", (oid, x["product_id"], x["quantity"], x["price"]))
                cur.execute("DELETE FROM cart_items WHERE user_id=%s", (uid,))
            flash(f"Order #{oid} confirmed!", "success")
            return redirect(url_for("orders"))
        except Exception as exc:
            flash(db_error_msg(exc), "danger")
            return redirect(url_for("checkout"))

    return render_template("checkout.html", items=items, subtotal=subtotal, discount=discount, final=subtotal, promo_code=promo_code, addr=user_addr, methods=PAYMENT_METHODS, selected_pm="Credit Card")


@app.route("/orders")
@customer_required
def orders():
    with get_db().cursor() as cur:
        cur.execute(
            """SELECT o.*, pc.code AS promo_code, SUM(oi.quantity*oi.unit_price) AS subtotal,
                      GREATEST(SUM(oi.quantity*oi.unit_price)-o.discount_amount, 0) AS final_total
                 FROM orders o
                 LEFT JOIN promo_codes pc ON pc.promo_id=o.promo_id
                 JOIN order_items oi ON oi.order_id=o.order_id
                WHERE o.user_id=%s
                GROUP BY o.order_id ORDER BY o.order_id DESC""",
            (session["user_id"],),
        )
        order_list = cur.fetchall()
        items_map = {}
        if order_list:
            ids = [o["order_id"] for o in order_list]
            ph = ",".join(["%s"] * len(ids))
            cur.execute(f"SELECT oi.*, p.name FROM order_items oi JOIN products p ON p.product_id=oi.product_id WHERE oi.order_id IN ({ph})", tuple(ids))
            for r in cur.fetchall():
                items_map.setdefault(r["order_id"], []).append(r)
    return render_template("orders.html", orders=order_list, items_map=items_map)


# --- A1: Admin Products ------------------------------------------------------
@app.route("/admin/products", methods=["GET", "POST"])
@admin_required
def admin_products():
    if request.method == "POST":
        f = request.form
        pid = f.get("product_id", type=int)
        vals = (f["name"].strip(), f["category"].strip(), int(f["supplier_id"]), Decimal(f["price"]), int(f["stock"]), int(f["reorder_level"]), f["description"].strip(), 1 if f.get("is_active") else 0)
        try:
            with transaction() as cur:
                if pid:
                    cur.execute("UPDATE products SET name=%s, category=%s, supplier_id=%s, price=%s, stock=%s, reorder_level=%s, description=%s, is_active=%s WHERE product_id=%s", vals + (pid,))
                    flash("Product updated.", "success")
                else:
                    cur.execute("INSERT INTO products (name, category, supplier_id, price, stock, reorder_level, description, is_active) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", vals)
                    flash("Product added.", "success")
        except Exception as exc:
            flash(db_error_msg(exc), "danger")
        return redirect(url_for("admin_products"))

    edit_id = request.args.get("edit", type=int)
    with get_db().cursor() as cur:
        cur.execute("SELECT p.*, s.name AS supplier_name FROM products p JOIN suppliers s ON s.supplier_id=p.supplier_id ORDER BY p.product_id DESC")
        prods = cur.fetchall()
        cur.execute("SELECT * FROM suppliers ORDER BY name")
        sups = cur.fetchall()
        edit_prod = next((x for x in prods if x["product_id"] == edit_id), None) if edit_id else None
    return render_template("admin_products.html", products=prods, suppliers=sups, edit_prod=edit_prod)


# --- A2 & A3: Stock Tracking, Supplier Reorder & Arrival Confirmation --------
@app.route("/admin/stock")
@admin_required
def admin_stock():
    with get_db().cursor() as cur:
        cur.execute(
            """SELECT p.*, s.name AS supplier_name,
                      COALESCE((SELECT SUM(so.quantity) FROM supplier_orders so WHERE so.product_id=p.product_id AND so.status='pending'), 0) AS pending_qty
                 FROM products p JOIN suppliers s ON s.supplier_id=p.supplier_id
                ORDER BY (p.stock <= p.reorder_level) DESC, p.stock ASC"""
        )
        items = cur.fetchall()
    return render_template("admin_stock.html", items=items)


@app.route("/admin/stock/reorder", methods=["POST"])
@admin_required
def admin_reorder():
    pid = request.form.get("product_id", type=int)
    qty = request.form.get("quantity", type=int)
    try:
        with transaction() as cur:
            cur.execute("SELECT supplier_id, name FROM products WHERE product_id=%s FOR UPDATE", (pid,))
            p = cur.fetchone()
            cur.execute("INSERT INTO supplier_orders (supplier_id, product_id, quantity) VALUES (%s,%s,%s)", (p["supplier_id"], pid, qty))
        flash(f"Ordered {qty}x {p['name']} from supplier.", "success")
    except Exception as exc:
        flash(db_error_msg(exc), "danger")
    return redirect(url_for("admin_supplier_orders"))


@app.route("/admin/supplier-orders")
@admin_required
def admin_supplier_orders():
    with get_db().cursor() as cur:
        cur.execute(
            """SELECT so.*, s.name AS supplier_name, p.name AS product_name, p.stock AS current_stock
                 FROM supplier_orders so
                 JOIN suppliers s ON s.supplier_id=so.supplier_id
                 JOIN products p ON p.product_id=so.product_id
                ORDER BY (so.status='pending') DESC, so.supplier_order_id DESC"""
        )
        orders_list = cur.fetchall()
    return render_template("admin_supplier_orders.html", orders=orders_list)


@app.route("/admin/supplier-orders/<int:soid>/confirm", methods=["POST"])
@admin_required
def admin_confirm_supplier(soid):
    try:
        with transaction() as cur:
            cur.execute("UPDATE supplier_orders SET status='received', received_at=NOW() WHERE supplier_order_id=%s", (soid,))
        flash(f"Supplier Order #{soid} received — stock incremented by DB trigger.", "success")
    except Exception as exc:
        flash(db_error_msg(exc), "danger")
    return redirect(url_for("admin_supplier_orders"))


# --- A4: Promo Codes ---------------------------------------------------------
@app.route("/admin/promos", methods=["GET", "POST"])
@admin_required
def admin_promos():
    if request.method == "POST":
        f = request.form
        try:
            with transaction() as cur:
                cur.execute(
                    "INSERT INTO promo_codes (code, discount_type, discount_value, min_order, max_uses, expires_at, is_active) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (f["code"].strip().upper(), f["discount_type"], Decimal(f["discount_value"]), Decimal(f.get("min_order") or 0), int(f["max_uses"]) if f.get("max_uses") else None, f["expires_at"].replace("T", " "), 1 if f.get("is_active") else 0),
                )
            flash("Promo code created.", "success")
        except Exception as exc:
            flash(db_error_msg(exc), "danger")
        return redirect(url_for("admin_promos"))
    with get_db().cursor() as cur:
        cur.execute(
            """SELECT pc.*, COUNT(o.order_id) AS times_used, COALESCE(SUM(o.discount_amount), 0) AS total_saved
                 FROM promo_codes pc LEFT JOIN orders o ON o.promo_id=pc.promo_id AND o.status<>'cancelled'
                GROUP BY pc.promo_id ORDER BY pc.promo_id DESC"""
        )
        promos = cur.fetchall()
    return render_template("admin_promos.html", promos=promos)


@app.route("/admin/promos/<int:pid>/toggle", methods=["POST"])
@admin_required
def admin_toggle_promo(pid):
    with transaction() as cur:
        cur.execute("UPDATE promo_codes SET is_active = 1 - is_active WHERE promo_id=%s", (pid,))
    flash("Promo status updated.", "success")
    return redirect(url_for("admin_promos"))


# --- A5: All 5 Analytical Reports --------------------------------------------
@app.route("/admin/reports")
@admin_required
def admin_reports():
    with get_db().cursor() as cur:
        cur.execute(
            """SELECT COUNT(DISTINCT o.order_id) AS total_orders,
                      COALESCE(SUM(oi.quantity*oi.unit_price), 0) AS gross_sales,
                      COALESCE((SELECT SUM(discount_amount) FROM orders WHERE status<>'cancelled'), 0) AS total_discounts
                 FROM orders o JOIN order_items oi ON oi.order_id=o.order_id WHERE o.status<>'cancelled'"""
        )
        sales = cur.fetchone()
        sales["net_revenue"] = Decimal(str(sales["gross_sales"])) - Decimal(str(sales["total_discounts"]))

        cur.execute(
            """SELECT DATE_FORMAT(o.created_at, '%Y-%m') AS month, COUNT(DISTINCT o.order_id) AS orders,
                      SUM(oi.quantity*oi.unit_price) AS gross
                 FROM orders o JOIN order_items oi ON oi.order_id=o.order_id
                WHERE o.status<>'cancelled' GROUP BY month ORDER BY month DESC"""
        )
        monthly = cur.fetchall()

        cur.execute(
            """SELECT u.full_name, u.email, COUNT(DISTINCT o.order_id) AS orders,
                      SUM(oi.quantity*oi.unit_price) - COALESCE((SELECT SUM(o2.discount_amount) FROM orders o2 WHERE o2.user_id=u.user_id AND o2.status<>'cancelled'), 0) AS net_spent
                 FROM users u JOIN orders o ON o.user_id=u.user_id JOIN order_items oi ON oi.order_id=o.order_id
                WHERE o.status<>'cancelled' GROUP BY u.user_id ORDER BY net_spent DESC"""
        )
        top_customers = cur.fetchall()

        cur.execute(
            """SELECT p.name, p.category, SUM(oi.quantity) AS units_sold, SUM(oi.quantity*oi.unit_price) AS revenue
                 FROM products p JOIN order_items oi ON oi.product_id=p.product_id JOIN orders o ON o.order_id=oi.order_id
                WHERE o.status<>'cancelled' GROUP BY p.product_id ORDER BY units_sold DESC, revenue DESC"""
        )
        best_sellers = cur.fetchall()

        cur.execute(
            """SELECT so.*, s.name AS supplier_name, p.name AS product_name
                 FROM supplier_orders so JOIN suppliers s ON s.supplier_id=so.supplier_id JOIN products p ON p.product_id=so.product_id
                WHERE so.status='pending' ORDER BY so.ordered_at ASC"""
        )
        pending_so = cur.fetchall()

        cur.execute(
            """SELECT pc.code, pc.discount_type, pc.discount_value, COUNT(o.order_id) AS times_used,
                      COALESCE(SUM(o.discount_amount), 0) AS total_discount
                 FROM promo_codes pc LEFT JOIN orders o ON o.promo_id=pc.promo_id AND o.status<>'cancelled'
                GROUP BY pc.promo_id ORDER BY times_used DESC"""
        )
        promo_usage = cur.fetchall()

    return render_template("admin_reports.html", sales=sales, monthly=monthly, top_customers=top_customers, best_sellers=best_sellers, pending_so=pending_so, promo_usage=promo_usage)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5001")), debug=False)
