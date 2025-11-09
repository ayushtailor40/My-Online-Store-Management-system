from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector
from decimal import Decimal

app = Flask(__name__)
app.secret_key = 'replace-with-a-random-secret'

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',        # change to your mysql user
    'password': '@Ayush#2005', # change to your mysql password
    'database': 'online_store'
}

def get_db_connection():
    conn = mysql.connector.connect(**DB_CONFIG)
    return conn

@app.route('/')
def index():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM products")
    products = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('products.html', products=products)

@app.route('/product/<int:pid>')
def product_detail(pid):
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM products WHERE product_id=%s", (pid,))
    product = cur.fetchone()
    cur.close()
    conn.close()
    if not product:
        flash('Product not found')
        return redirect(url_for('index'))
    return render_template('product.html', product=product)

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'GET':
        pid = request.args.get('product_id', type=int)
        qty = request.args.get('qty', default=1, type=int)
        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM products WHERE product_id=%s", (pid,))
        product = cur.fetchone()
        cur.close()
        conn.close()
        return render_template('checkout.html', product=product, qty=qty)

    # POST: place order
    name = request.form.get('name')
    email = request.form.get('email')
    city = request.form.get('city')
    product_id = int(request.form.get('product_id'))
    qty = int(request.form.get('qty'))

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        conn.start_transaction()

        # ensure user exists (or create)
        cur.execute("SELECT user_id FROM users WHERE email=%s", (email,))
        row = cur.fetchone()
        if row:
            user_id = row[0]
        else:
            cur.execute("INSERT INTO users (name, email, city) VALUES (%s,%s,%s)",
                        (name, email, city))
            user_id = cur.lastrowid

        # get product price & stock
        cur.execute("SELECT price, stock FROM products WHERE product_id=%s FOR UPDATE", (product_id,))
        product_row = cur.fetchone()
        if not product_row:
            raise Exception("Product not found")
        price, stock = product_row
        if stock < qty:
            raise Exception("Not enough stock")

        total = Decimal(price) * qty

        # insert order
        cur.execute("INSERT INTO orders (user_id, total_amount, status) VALUES (%s,%s,%s)",
                    (user_id, str(total), 'pending'))
        order_id = cur.lastrowid

        # insert order item
        cur.execute("INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)",
                    (order_id, product_id, qty, str(price)))

        # reduce stock
        cur.execute("UPDATE products SET stock = stock - %s WHERE product_id=%s", (qty, product_id))

        conn.commit()
        flash(f'Order placed successfully (Order ID {order_id})')
        return redirect(url_for('index'))

    except Exception as e:
        conn.rollback()
        flash('Error placing order: ' + str(e))
        return redirect(url_for('index'))
    finally:
        cur.close()
        conn.close()

# ✅ Orders list
@app.route('/orders')
def orders_list():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT o.order_id, u.name AS customer_name, u.email, u.city,
               p.name AS product_name, oi.quantity, oi.unit_price,
               o.total_amount, o.status
        FROM orders o
        JOIN users u ON o.user_id = u.user_id
        JOIN order_items oi ON o.order_id = oi.order_id
        JOIN products p ON oi.product_id = p.product_id
        ORDER BY o.order_id DESC
    """)
    orders = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('orders.html', orders=orders)

# ✅ Mark order as delivered
@app.route('/orders/deliver/<int:order_id>')
def mark_delivered(order_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE orders SET status='delivered' WHERE order_id=%s", (order_id,))
    conn.commit()
    cur.close()
    conn.close()
    flash(f'Order {order_id} marked as delivered ✅')
    return redirect(url_for('orders_list'))

# ✅ Delete order
@app.route('/orders/delete/<int:order_id>')
def delete_order(order_id):
    conn = get_db_connection()
    cur = conn.cursor()
    # First delete order items, then main order
    cur.execute("DELETE FROM order_items WHERE order_id=%s", (order_id,))
    cur.execute("DELETE FROM orders WHERE order_id=%s", (order_id,))
    conn.commit()
    cur.close()
    conn.close()
    flash(f'Order {order_id} deleted ❌')
    return redirect(url_for('orders_list'))

if __name__ == '__main__':
    app.run(debug=True)
