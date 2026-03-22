from flask import Flask, render_template, request, redirect, session
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'supersecret'

# ---------------- Database Setup ----------------
conn = sqlite3.connect('database.db')
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    stock INTEGER,
    cost REAL,
    price REAL
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT,
    quantity INTEGER,
    total_cost REAL,
    total_price REAL,
    profit REAL,
    date TEXT
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    password TEXT
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS stock_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT,
    added_qty INTEGER,
    date TEXT
)
''')

# Default user
cursor.execute("INSERT OR IGNORE INTO users (id, username, password) VALUES (1, 'wasantha', 'wasantha12344321')")
conn.commit()
conn.close()

# ---------------- Routes ----------------
@app.route('/shop_cart', methods=['GET','POST'])
def shop_cart():
    customer_name = request.form.get('customer_name') if request.method=='POST' else 'Guest'
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE stock>0")
    products = cursor.fetchall()
    conn.close()

    if request.method == 'POST' and 'customer_name' not in request.form:
        # Process checkout
        cart_items = []
        total_price = 0
        for p in products:
            qty = request.form.get(f'qty_{p[0]}')
            if qty and int(qty)>0:
                qty = int(qty)
                if qty > p[2]:
                    return f"Not enough stock for {p[1]}! <a href='/shop_cart'>⬅ Back</a>"
                cart_items.append((p[1], qty, p[3], p[4]))
                total_price += qty*p[4]

                # Update stock and sales
                conn = sqlite3.connect('database.db')
                cursor = conn.cursor()
                cursor.execute("UPDATE products SET stock=? WHERE id=?", (p[2]-qty,p[0]))
                cursor.execute("INSERT INTO sales (product_name, quantity, total_cost, total_price, profit, date, customer_name) VALUES (?,?,?,?,?,?,?)",
                               (p[1], qty, p[3]*qty, p[4]*qty, (p[4]-p[3])*qty, datetime.now().strftime("%Y-%m-%d %H:%M"), customer_name))
                conn.commit()
                conn.close()

        return render_template('invoice.html', items=cart_items, total_price=total_price, total_profit=sum((item[3]-item[2])*item[1] for item in cart_items), date=datetime.now().strftime("%Y-%m-%d %H:%M"), customer_name=customer_name)

    return render_template('customer_shop_cart.html', products=products, customer_name=customer_name)

@app.route('/manage_users', methods=['GET','POST'])
def manage_users():
    if 'user' not in session:
        return redirect('/login')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # Add new user
    if request.method == 'POST':
        new_user = request.form['new_username']
        new_pass = request.form['new_password']
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (new_user, new_pass))
        conn.commit()

    # List all users
    cursor.execute("SELECT id, username FROM users")
    users = cursor.fetchall()
    conn.close()
    return render_template('manage_users.html', users=users)

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = cursor.fetchone()
        conn.close()

        if user:
            session['user'] = username
            if user[0] == 1:  # Admin
                return redirect('/dashboard')
            else:
                return redirect('/pos')  # Other users (cashiers)
        else:
            return "Invalid credentials! <a href='/login'>⬅ Back</a>"

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/login')

@app.route('/')
def index():
    if 'user' not in session:
        return redirect('/login')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    conn.close()
    return render_template('index.html', products=products)

@app.route('/add', methods=['GET','POST'])
def add_product():
    if 'user' not in session:
        return redirect('/login')
    if request.method=='POST':
        name = request.form['name']
        qty = int(request.form['quantity'])
        cost = float(request.form['cost'])
        price = float(request.form['price'])
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO products (name, stock, cost, price) VALUES (?,?,?,?)",(name,qty,cost,price))
        conn.commit()
        conn.close()
        return redirect('/')
    return render_template('add_product.html')

@app.route('/update_stock/<int:id>', methods=['GET','POST'])
def update_stock(id):
    if 'user' not in session:
        return redirect('/login')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE id=?",(id,))
    product = cursor.fetchone()
    if request.method=='POST':
        added_qty = int(request.form['quantity'])
        new_stock = product[2]+added_qty
        cursor.execute("UPDATE products SET stock=? WHERE id=?",(new_stock,id))
        cursor.execute("INSERT INTO stock_updates (product_name, added_qty, date) VALUES (?,?,?)",
                       (product[1], added_qty, datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit()
        conn.close()
        return redirect('/')
    conn.close()
    return f"""
        <div class='container'>
            <h1>Update Stock: {product[1]}</h1>
            <form method='POST'>
                <input type='number' name='quantity' placeholder='Quantity to Add'>
                <button>Add Stock</button>
            </form>
            <a href='/'>⬅ Back</a>
        </div>
    """

@app.route('/delete/<int:id>')
def delete_product(id):
    if 'user' not in session:
        return redirect('/login')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM products WHERE id=?",(id,))
    conn.commit()
    conn.close()
    return redirect('/')

@app.route('/pos', methods=['GET','POST'])
def pos_sale():
    if 'user' not in session:
        return redirect('/login')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    if request.method=='POST':
        sale_items = []
        total_price = 0
        total_cost = 0
        total_profit = 0
        for p in products:
            qty = request.form.get(f'qty_{p[0]}')
            if qty and int(qty)>0:
                qty = int(qty)
                if qty>p[2]:
                    return f"Not enough stock for {p[1]}! <a href='/pos'>⬅ Back</a>"
                sale_items.append((p[1], qty, p[3], p[4]))
                total_price += qty*p[4]
                total_cost += qty*p[3]
                total_profit += qty*(p[4]-p[3])
                cursor.execute("UPDATE products SET stock=? WHERE id=?",(p[2]-qty,p[0]))
        for item in sale_items:
            cursor.execute("INSERT INTO sales (product_name, quantity, total_cost, total_price, profit, date) VALUES (?,?,?,?,?,?)",
                           (item[0], item[1], item[2]*item[1], item[3]*item[1], (item[3]-item[2])*item[1], datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit()
        conn.close()
        return render_template('invoice.html', items=sale_items, total_price=total_price, total_profit=total_profit, date=datetime.now().strftime("%Y-%m-%d %H:%M"))
    conn.close()
    return render_template('pos_sale.html', products=products)
    

@app.route('/sales')
def sales():
    if 'user' not in session:
        return redirect('/login')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sales ORDER BY date DESC")
    sales = cursor.fetchall()
    conn.close()
    return render_template('sales.html', sales=sales)

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT SUM(total_price) FROM sales")
    total_sales = cursor.fetchone()[0] or 0
    cursor.execute("SELECT SUM(profit) FROM sales")
    total_profit = cursor.fetchone()[0] or 0
    cursor.execute("SELECT COUNT(*) FROM sales")
    total_orders = cursor.fetchone()[0] or 0
    conn.close()
    return render_template('dashboard.html', total_sales=total_sales, total_profit=total_profit, total_orders=total_orders)

@app.route('/change_user', methods=['GET','POST'])
def change_user():
    if 'user' not in session:
        return redirect('/login')
    if request.method=='POST':
        new_username = request.form['username']
        new_password = request.form['password']
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET username=?, password=? WHERE id=1",(new_username,new_password))
        conn.commit()
        conn.close()
        return "User updated successfully! <a href='/'>⬅ Back</a>"
    return render_template('change_user.html')


if __name__ == "__main__":
    app.run()