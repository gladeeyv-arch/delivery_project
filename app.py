from flask import Flask, render_template, request, redirect, url_for, send_file, jsonify
import psycopg2
import json
import csv
import yaml
from datetime import datetime
import time
import os
import io

app = Flask(__name__)

# Подключение к базе данных
def get_db_connection():
    try:
        conn = psycopg2.connect(
            host='postgres_db',
            database='gladey',
            user='gladey',
            password='qzswxdecf',
            port=5432,
            connect_timeout=10
        )
        return conn
    except psycopg2.OperationalError as e:
        print(f"❌ Ошибка подключения к БД gladey: {e}")
        
        # Пробуем подключиться к базе postgres для создания нужной БД
        try:
            conn = psycopg2.connect(
                host='postgres_db',
                database='postgres',  # База по умолчанию
                user='gladey',
                password='qzswxdecf',
                port=5432,
                connect_timeout=10
            )
            return conn
        except Exception as e2:
            print(f"❌ Не удалось подключиться даже к postgres: {e2}")
            return None

def recreate_database():
    """Пересоздание базы данных с правильной структурой"""
    print("🔄 Пересоздание структуры базы данных...")
    
    conn = get_db_connection()
    if not conn:
        print("❌ Не удалось подключиться к PostgreSQL")
        return False
    
    try:
        cur = conn.cursor()
        
        # Проверяем существование базы данных gladey
        conn.autocommit = True  # Включаем autocommit для создания БД
        cur.execute("SELECT 1 FROM pg_database WHERE datname = 'gladey'")
        exists = cur.fetchone()
        
        if not exists:
            print("📝 Создаем базу данных 'gladey'...")
            try:
                cur.execute('CREATE DATABASE gladey')
                print("✅ База данных 'gladey' создана")
            except Exception as e:
                print(f"⚠️ Ошибка при создании БД (возможно уже существует): {e}")
        
        conn.autocommit = False  # Возвращаем обычный режим
        
        # Если мы подключены к postgres, переподключаемся к gladey
        cur.execute("SELECT current_database()")
        current_db = cur.fetchone()[0]
        
        if current_db != 'gladey':
            print(f"📦 Переключаемся с базы '{current_db}' на 'gladey'...")
            cur.close()
            conn.close()
            
            # Подключаемся к gladey
            conn = psycopg2.connect(
                host='postgres_db',
                database='gladey',
                user='gladey',
                password='qzswxdecf',
                port=5432
            )
            cur = conn.cursor()
        
        # Удаляем существующие таблицы (в правильном порядке из-за внешних ключей)
        print("🗑️ Удаляем старые таблицы...")
        cur.execute('DROP TABLE IF EXISTS order_items CASCADE')
        cur.execute('DROP TABLE IF EXISTS orders CASCADE') 
        cur.execute('DROP TABLE IF EXISTS products CASCADE')
        cur.execute('DROP TABLE IF EXISTS customers CASCADE')
        
        # 1. Таблица клиентов
        print("📊 Создаем таблицу customers...")
        cur.execute('''
            CREATE TABLE customers (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                phone VARCHAR(20) NOT NULL UNIQUE,
                email VARCHAR(100),
                address TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 2. Таблица товаров
        print("📊 Создаем таблицу products...")
        cur.execute('''
            CREATE TABLE products (
                id SERIAL PRIMARY KEY,
                name VARCHAR(200) NOT NULL,
                description TEXT,
                price DECIMAL(10,2) NOT NULL,
                stock_quantity INTEGER DEFAULT 0,
                category VARCHAR(100),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 3. Таблица заказов - ИСПРАВЛЕН КОММЕНТАРИЙ (заменил # на --)
        print("📊 Создаем таблицу orders...")
        cur.execute('''
            CREATE TABLE orders (
                id SERIAL PRIMARY KEY,
                customer_id INTEGER REFERENCES customers(id),
                order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status VARCHAR(50) DEFAULT 'new',
                delivery_address TEXT NOT NULL,
                product_name VARCHAR(200),  -- Добавили поле для названия товара
                quantity INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 4. Таблица позиций заказа
        print("📊 Создаем таблицу order_items...")
        cur.execute('''
            CREATE TABLE order_items (
                id SERIAL PRIMARY KEY,
                order_id INTEGER REFERENCES orders(id) ON DELETE CASCADE,
                product_id INTEGER REFERENCES products(id),
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                unit_price DECIMAL(10,2) NOT NULL
            )
        ''')
        
        conn.commit()
        cur.close()
        conn.close()
        print("✅ База данных пересоздана с правильной структурой!")
        return True
        
    except Exception as e:
        print(f"❌ Ошибка при пересоздании БД: {e}")
        import traceback
        traceback.print_exc()
        return False

# МОДЕЛИ ДАННЫХ (Data Layer)
class Customer:
    def __init__(self, id, name, phone, email, address, created_at):
        self.id = id
        self.name = name
        self.phone = phone
        self.email = email
        self.address = address
        self.created_at = created_at
    
    @staticmethod
    def get_all():
        """Получить всех клиентов - CRUD: Read"""
        conn = get_db_connection()
        if not conn: return []
        
        cur = conn.cursor()
        cur.execute('SELECT * FROM customers ORDER BY created_at DESC')
        customers = cur.fetchall()
        cur.close()
        conn.close()
        
        return [Customer(*c) for c in customers]
    
    @staticmethod
    def create(name, phone, email, address):
        """Создать нового клиента - CRUD: Create"""
        conn = get_db_connection()
        if not conn: return None
        
        try:
            cur = conn.cursor()
            cur.execute(
                'INSERT INTO customers (name, phone, email, address) VALUES (%s, %s, %s, %s) RETURNING id',
                (name, phone, email, address)
            )
            customer_id = cur.fetchone()[0]
            conn.commit()
            cur.close()
            conn.close()
            return customer_id
        except Exception as e:
            print(f"Ошибка создания клиента: {e}")
            return None

class Product:
    def __init__(self, id, name, description, price, stock_quantity, category, created_at):
        self.id = id
        self.name = name
        self.description = description
        self.price = price
        self.stock_quantity = stock_quantity
        self.category = category
        self.created_at = created_at
    
    @staticmethod
    def get_all():
        """Получить все товары - CRUD: Read"""
        conn = get_db_connection()
        if not conn: return []
        
        cur = conn.cursor()
        cur.execute('SELECT * FROM products ORDER BY name')
        products = cur.fetchall()
        cur.close()
        conn.close()
        
        return [Product(*p) for p in products]
    
    @staticmethod
    def create(name, description, price, stock_quantity, category):
        """Создать новый товар - CRUD: Create"""
        conn = get_db_connection()
        if not conn: return None
        
        try:
            cur = conn.cursor()
            cur.execute(
                'INSERT INTO products (name, description, price, stock_quantity, category) VALUES (%s, %s, %s, %s, %s) RETURNING id',
                (name, description, float(price), int(stock_quantity), category)
            )
            product_id = cur.fetchone()[0]
            conn.commit()
            cur.close()
            conn.close()
            return product_id
        except Exception as e:
            print(f"Ошибка создания товара: {e}")
            return None

# СЛОЙ ДОСТУПА К ДАННЫМ (Data Access Layer)
def get_customer_orders(customer_id):
    """Получить все заказы клиента"""
    conn = get_db_connection()
    if not conn: return []
    
    cur = conn.cursor()
    cur.execute('''
        SELECT o.*, COUNT(oi.id) as items_count 
        FROM orders o 
        LEFT JOIN order_items oi ON o.id = oi.order_id 
        WHERE o.customer_id = %s 
        GROUP BY o.id 
        ORDER BY o.order_date DESC
    ''', (customer_id,))
    orders = cur.fetchall()
    cur.close()
    conn.close()
    
    return orders

def get_order_details(order_id):
    """Получить детали заказа с товарами"""
    conn = get_db_connection()
    if not conn: return None, []
    
    cur = conn.cursor()
    
    # Информация о заказе
    cur.execute('''
        SELECT o.*, c.name, c.phone, c.email 
        FROM orders o 
        JOIN customers c ON o.customer_id = c.id 
        WHERE o.id = %s
    ''', (order_id,))
    order_info = cur.fetchone()
    
    # Товары в заказе
    cur.execute('''
        SELECT oi.*, p.name, p.description 
        FROM order_items oi 
        JOIN products p ON oi.product_id = p.id 
        WHERE oi.order_id = %s
    ''', (order_id,))
    order_items = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return order_info, order_items

# МАРШРУТЫ ДЛЯ РАБОТЫ С ДАННЫМИ
@app.route('/')
def home():
    return render_template('index.html')

# Страница документации
@app.route('/documentation')
def documentation():
    return render_template('documentation.html')

# КЛИЕНТЫ - CRUD операции
@app.route('/customers')
def customers():
    customers_list = Customer.get_all()
    return render_template('customers.html', customers=customers_list)

@app.route('/create-customer', methods=['GET', 'POST'])
def create_customer():
    if request.method == 'POST':
        name = request.form['name']
        phone = request.form['phone']
        email = request.form.get('email', '')
        address = request.form['address']
        
        customer_id = Customer.create(name, phone, email, address)
        if customer_id:
            return redirect('/customers')
        else:
            return "Ошибка при создании клиента"
    
    return render_template('create_customer.html')

# ТОВАРЫ - CRUD операции  
@app.route('/products')
def products():
    products_list = Product.get_all()
    return render_template('products.html', products=products_list)

@app.route('/create-product', methods=['GET', 'POST'])
def create_product():
    if request.method == 'POST':
        name = request.form['name']
        description = request.form.get('description', '')
        price = request.form['price']
        stock_quantity = request.form.get('stock_quantity', 0)
        category = request.form.get('category', '')
        
        product_id = Product.create(name, description, price, stock_quantity, category)
        if product_id:
            return redirect('/products')
        else:
            return "Ошибка при создании товара"
    
    return render_template('create_product.html')

# ЗАКАЗЫ - CRUD операции
@app.route('/orders')
def orders():
    conn = get_db_connection()
    if not conn: 
        return "Ошибка подключения к базе данных", 500
    
    try:
        cur = conn.cursor()
        cur.execute('''
            SELECT 
                o.id,
                o.customer_id,
                o.product_name,
                o.quantity,
                o.delivery_address,
                o.status,
                o.created_at,
                c.name as customer_name,
                c.phone
            FROM orders o 
            JOIN customers c ON o.customer_id = c.id 
            ORDER BY o.created_at DESC
        ''')
        orders_list = cur.fetchall()
        cur.close()
        conn.close()
        
        # Преобразуем кортежи в словари для удобства
        orders_dicts = []
        for order in orders_list:
            orders_dicts.append({
                'id': order[0],
                'customer_id': order[1],
                'product_name': order[2],
                'quantity': order[3],
                'delivery_address': order[4],
                'status': order[5],
                'created_at': order[6],
                'customer_name': order[7] if order[7] else 'Не указано',
                'phone': order[8] if order[8] else 'Не указано'
            })
        
        return render_template('orders.html', orders=orders_dicts)
    except Exception as e:
        print(f"Ошибка при получении заказов: {e}")
        return f"Ошибка при получении данных: {e}", 500

@app.route('/create-order', methods=['GET', 'POST'])
def create_order():
    if request.method == 'POST':
        # Получаем данные из формы
        customer_name = request.form['customer_name']
        phone = request.form['phone']
        address = request.form['address']
        product_name = request.form['product_name']
        quantity = request.form.get('quantity', 1)
        description = request.form.get('description', '')
        
        conn = get_db_connection()
        if not conn: 
            return "Ошибка подключения к базе данных", 500
        
        try:
            cur = conn.cursor()
            
            # Проверяем, есть ли уже клиент с таким телефоном
            cur.execute('SELECT id FROM customers WHERE phone = %s', (phone,))
            existing_customer = cur.fetchone()
            
            if existing_customer:
                customer_id = existing_customer[0]
                # Обновляем данные клиента, если нужно
                cur.execute(
                    'UPDATE customers SET name = %s, address = %s WHERE id = %s',
                    (customer_name, address, customer_id)
                )
            else:
                # Создаем нового клиента
                cur.execute(
                    'INSERT INTO customers (name, phone, address) VALUES (%s, %s, %s) RETURNING id',
                    (customer_name, phone, address)
                )
                customer_id = cur.fetchone()[0]
            
            # Создаем заказ
            cur.execute(
                '''INSERT INTO orders (customer_id, delivery_address, product_name, quantity) 
                   VALUES (%s, %s, %s, %s) RETURNING id''',
                (customer_id, address, product_name, quantity)
            )
            order_id = cur.fetchone()[0]
            
            conn.commit()
            cur.close()
            conn.close()
            
            return redirect('/orders')
            
        except Exception as e:
            print(f"Ошибка при создании заказа: {e}")
            return f"Ошибка при создании заказа: {e}", 500
    
    return render_template('create_order.html')

@app.route('/order/<int:order_id>')
def order_detail(order_id):
    order_info, order_items = get_order_details(order_id)
    if not order_info:
        return "Заказ не найден", 404
    
    return render_template('order_detail.html', order=order_info, items=order_items)

# ЭКСПОРТ ДАННЫХ
@app.route('/export/json')
def export_json():
    """Экспорт данных в JSON"""
    conn = get_db_connection()
    if not conn: return "Ошибка подключения к БД"
    
    try:
        cur = conn.cursor()
        
        # Получаем данные
        cur.execute('SELECT * FROM customers')
        customers_data = cur.fetchall()
        
        cur.execute('SELECT * FROM products')
        products_data = cur.fetchall()
        
        cur.execute('''
            SELECT o.*, c.name as customer_name, c.phone 
            FROM orders o 
            JOIN customers c ON o.customer_id = c.id
        ''')
        orders_data = cur.fetchall()
        
        export_data = {
            "export_info": {
                "format": "JSON",
                "exported_at": datetime.now().isoformat(),
                "system": "DeliverySystem"
            },
            "customers": [
                {
                    "id": c[0], 
                    "name": c[1], 
                    "phone": c[2], 
                    "email": c[3], 
                    "address": c[4], 
                    "created_at": c[5].isoformat() if c[5] else None
                }
                for c in customers_data
            ],
            "products": [
                {
                    "id": p[0], 
                    "name": p[1], 
                    "description": p[2], 
                    "price": float(p[3]), 
                    "stock_quantity": p[4], 
                    "category": p[5], 
                    "created_at": p[6].isoformat() if p[6] else None
                }
                for p in products_data
            ],
            "orders": [
                {
                    "id": o[0], 
                    "customer_id": o[1], 
                    "order_date": o[2].isoformat() if o[2] else None, 
                    "status": o[3], 
                    "delivery_address": o[4], 
                    "product_name": o[5], 
                    "quantity": o[6],
                    "created_at": o[7].isoformat() if o[7] else None,
                    "customer_name": o[8] if len(o) > 8 else "",
                    "customer_phone": o[9] if len(o) > 9 else ""
                }
                for o in orders_data
            ]
        }
        
        cur.close()
        conn.close()
        
        json_output = json.dumps(export_data, ensure_ascii=False, indent=2)
        mem = io.BytesIO()
        mem.write(json_output.encode('utf-8'))
        mem.seek(0)
        
        return send_file(
            mem,
            as_attachment=True,
            download_name=f'delivery_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json',
            mimetype='application/json'
        )
    
    except Exception as e:
        return f'❌ Ошибка при экспорте JSON: {e}'

@app.route('/export/csv')
def export_csv():
    """Экспорт данных в CSV"""
    conn = get_db_connection()
    if not conn: return "Ошибка подключения к БД"
    
    try:
        cur = conn.cursor()
        
        # Получаем данные
        cur.execute('''
            SELECT 
                o.id, 
                c.name, 
                c.phone, 
                o.delivery_address, 
                o.product_name, 
                o.quantity, 
                o.status, 
                o.created_at
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            ORDER BY o.id
        ''')
        orders_data = cur.fetchall()
        
        cur.close()
        conn.close()
        
        # Создаем CSV
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Заголовки
        writer.writerow(['ID', 'Клиент', 'Телефон', 'Адрес доставки', 'Товар', 'Количество', 'Статус', 'Дата создания'])
        
        # Данные
        for order in orders_data:
            writer.writerow([
                order[0],
                order[1] if order[1] else '',
                order[2] if order[2] else '',
                order[3] if order[3] else '',
                order[4] if order[4] else '',
                order[5] if order[5] else 0,
                order[6] if order[6] else '',
                order[7].strftime('%Y-%m-%d %H:%M:%S') if order[7] else ''
            ])
        
        mem = io.BytesIO()
        mem.write(output.getvalue().encode('utf-8-sig'))
        mem.seek(0)
        
        return send_file(
            mem,
            as_attachment=True,
            download_name=f'delivery_orders_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv',
            mimetype='text/csv'
        )
    
    except Exception as e:
        return f'❌ Ошибка при экспорте CSV: {e}'

@app.route('/export/yaml')
def export_yaml():
    """Экспорт данных в YAML"""
    conn = get_db_connection()
    if not conn: return "Ошибка подключения к БД"
    
    try:
        cur = conn.cursor()
        
        # Получаем данные
        cur.execute('''
            SELECT 
                o.id, 
                c.name, 
                c.phone, 
                o.delivery_address, 
                o.product_name, 
                o.quantity, 
                o.status, 
                o.created_at
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            ORDER BY o.id
        ''')
        orders_data = cur.fetchall()
        
        export_data = {
            "export_info": {
                "format": "YAML",
                "exported_at": datetime.now().isoformat(),
                "records_count": len(orders_data)
            },
            "orders": [
                {
                    "id": o[0],
                    "customer": o[1] if o[1] else "",
                    "phone": o[2] if o[2] else "",
                    "delivery_address": o[3] if o[3] else "",
                    "product": o[4] if o[4] else "",
                    "quantity": o[5] if o[5] else 0,
                    "status": o[6] if o[6] else "",
                    "created_at": o[7].isoformat() if o[7] else ""
                }
                for o in orders_data
            ]
        }
        
        cur.close()
        conn.close()
        
        yaml_output = yaml.dump(export_data, allow_unicode=True, default_flow_style=False)
        mem = io.BytesIO()
        mem.write(yaml_output.encode('utf-8'))
        mem.seek(0)
        
        return send_file(
            mem,
            as_attachment=True,
            download_name=f'delivery_orders_{datetime.now().strftime("%Y%m%d_%H%M%S")}.yaml',
            mimetype='text/yaml'
        )
    
    except Exception as e:
        return f'❌ Ошибка при экспорте YAML: {e}'

# ЭКСПОРТ ER-ДИАГРАММЫ
@app.route('/export/er-diagram')
def export_er_diagram():
    """Экспорт ER-диаграммы в JSON"""
    er_diagram = {
        "project": "Delivery System",
        "database": "PostgreSQL",
        "entities": {
            "customers": {
                "description": "Таблица клиентов",
                "attributes": [
                    {"name": "id", "type": "SERIAL", "pk": True},
                    {"name": "name", "type": "VARCHAR(100)", "nullable": False},
                    {"name": "phone", "type": "VARCHAR(20)", "nullable": False, "unique": True},
                    {"name": "email", "type": "VARCHAR(100)", "nullable": True},
                    {"name": "address", "type": "TEXT", "nullable": False},
                    {"name": "created_at", "type": "TIMESTAMP", "default": "CURRENT_TIMESTAMP"}
                ]
            },
            "products": {
                "description": "Таблица товаров",
                "attributes": [
                    {"name": "id", "type": "SERIAL", "pk": True},
                    {"name": "name", "type": "VARCHAR(200)", "nullable": False},
                    {"name": "description", "type": "TEXT", "nullable": True},
                    {"name": "price", "type": "DECIMAL(10,2)", "nullable": False},
                    {"name": "stock_quantity", "type": "INTEGER", "default": 0},
                    {"name": "category", "type": "VARCHAR(100)", "nullable": True},
                    {"name": "created_at", "type": "TIMESTAMP", "default": "CURRENT_TIMESTAMP"}
                ]
            },
            "orders": {
                "description": "Таблица заказов", 
                "attributes": [
                    {"name": "id", "type": "SERIAL", "pk": True},
                    {"name": "customer_id", "type": "INTEGER", "fk": "customers.id"},
                    {"name": "order_date", "type": "TIMESTAMP", "default": "CURRENT_TIMESTAMP"},
                    {"name": "status", "type": "VARCHAR(50)", "default": "'new'"},
                    {"name": "delivery_address", "type": "TEXT", "nullable": False},
                    {"name": "product_name", "type": "VARCHAR(200)", "nullable": True},
                    {"name": "quantity", "type": "INTEGER", "default": 1},
                    {"name": "created_at", "type": "TIMESTAMP", "default": "CURRENT_TIMESTAMP"}
                ]
            },
            "order_items": {
                "description": "Таблица позиций заказа",
                "attributes": [
                    {"name": "id", "type": "SERIAL", "pk": True},
                    {"name": "order_id", "type": "INTEGER", "fk": "orders.id"},
                    {"name": "product_id", "type": "INTEGER", "fk": "products.id"},
                    {"name": "quantity", "type": "INTEGER", "nullable": False, "check": "quantity > 0"},
                    {"name": "unit_price", "type": "DECIMAL(10,2)", "nullable": False}
                ]
            }
        },
        "relationships": [
            "CUSTOMERS (1) ─── (N) ORDERS (клиент делает заказы)",
            "ORDERS (1) ─── (N) ORDER_ITEMS (заказ содержит позиции)", 
            "PRODUCTS (1) ─── (N) ORDER_ITEMS (товар входит в позиции)"
        ]
    }
    
    return jsonify(er_diagram)

# Отладочный маршрут для проверки структуры БД
@app.route('/debug-db')
def debug_db():
    """Временный маршрут для отладки структуры БД"""
    conn = get_db_connection()
    if not conn: return "Ошибка подключения"
    
    cur = conn.cursor()
    
    # Проверяем все таблицы
    cur.execute("""
        SELECT table_name, column_name, data_type 
        FROM information_schema.columns 
        WHERE table_schema = 'public' 
        ORDER BY table_name, ordinal_position
    """)
    structure = cur.fetchall()
    
    result = "<h3>Структура базы данных:</h3>"
    for table, column, dtype in structure:
        result += f"<p>{table}.{column} - {dtype}</p>"
    
    cur.close()
    conn.close()
    return result

if __name__ == '__main__':
    print("🚀 Запуск системы доставки...")
    
    # Используем recreate_database вместо init_database
    if recreate_database():
        print("✅ База данных готова!")
        print("📊 Теперь вы можете сами добавлять данные через сайт:")
        print("   http://localhost:5000/ - Главная")
        print("   http://localhost:5000/create-customer - Добавить клиента")
        print("   http://localhost:5000/create-product - Добавить товар") 
        print("   http://localhost:5000/create-order - Создать заказ")
        print("   http://localhost:5000/export/er-diagram - ER-диаграмма")
        app.run(host='0.0.0.0', port=5000, debug=True)
    else:
        print("❌ Ошибка инициализации базы данных!")