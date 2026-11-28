import hashlib, os, secrets, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

DB = os.getenv('AGRIMARKET_DB', str(Path(__file__).with_name('agrimarket.db')))
app = FastAPI(title='AgriMarket API', version='1.0.0')
bearer = HTTPBearer(auto_error=False)

@contextmanager
def connection():
    con = sqlite3.connect(DB)
    try:
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        con.executescript('''CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL, role TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER REFERENCES users(id), expires INTEGER);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, producer_id INTEGER REFERENCES users(id),
            name TEXT, category TEXT, price INTEGER, unit TEXT, stock INTEGER, active INTEGER);
        CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, product_id INTEGER REFERENCES products(id),
            consumer_id INTEGER REFERENCES users(id), quantity INTEGER, note TEXT, status TEXT);''')
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()

class Registration(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$', max_length=254)
    password: str = Field(min_length=8, max_length=128)
    role: Literal['producer', 'consumer']

class Login(BaseModel):
    email: str
    password: str = Field(max_length=128)

class Product(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: Literal['Frutas', 'Verduras', 'Granos']
    price: int = Field(gt=0, le=100000000)
    unit: Literal['kg', 'docena', 'unidad', 'atado']
    stock: int = Field(ge=0)
    active: bool = True

class Request(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    note: str = Field(default='', max_length=500)

class Decision(BaseModel):
    status: Literal['Aceptada', 'Rechazada']

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return f'{salt}:{key}'

def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not credentials:
        raise HTTPException(401, 'Inicia sesión')
    with connection() as con:
        user = con.execute('SELECT u.id,u.name,u.role FROM users u JOIN sessions s ON s.user_id=u.id WHERE s.token=? AND s.expires>?', (digest(credentials.credentials), int(time.time()))).fetchone()
    if not user:
        raise HTTPException(401, 'Sesión inválida o vencida')
    return dict(user)

def require(user, role):
    if user['role'] != role:
        raise HTTPException(403, 'Perfil no autorizado')

@app.post('/api/register', status_code=201)
def register(data: Registration):
    try:
        with connection() as con:
            con.execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)', (data.name, data.email.lower(), password_hash(data.password), data.role))
    except sqlite3.IntegrityError:
        raise HTTPException(409, 'El correo ya existe')
    return {'message': 'Cuenta creada'}

@app.post('/api/login')
def login(data: Login):
    with connection() as con:
        user = con.execute('SELECT * FROM users WHERE email=?', (data.email.lower(),)).fetchone()
        if not user or not secrets.compare_digest(user['password'], password_hash(data.password, user['password'].split(':')[0])):
            raise HTTPException(401, 'Credenciales inválidas')
        token = secrets.token_urlsafe(32)
        con.execute('INSERT INTO sessions VALUES(?,?,?)', (digest(token), user['id'], int(time.time())+28800))
        return {'token': token, 'user': {k:user[k] for k in ('id','name','role')}}

@app.post('/api/logout')
def logout(user=Depends(current_user), credentials=Depends(bearer)):
    with connection() as con:
        con.execute('DELETE FROM sessions WHERE token=?', (digest(credentials.credentials),))
    return {'message': 'Sesión cerrada'}

CATALOG = 'SELECT p.*,u.name AS producer FROM products p JOIN users u ON u.id=p.producer_id'

@app.get('/api/products')
def products(q: str = '', category: str = ''):
    with connection() as con:
        return [dict(r) for r in con.execute(CATALOG+' WHERE active=1 AND p.name LIKE ? AND (?=\'\' OR category=?) ORDER BY p.id DESC', ('%'+q+'%', category, category))]

@app.get('/api/products/{product_id}')
def detail(product_id: int):
    with connection() as con:
        row = con.execute(CATALOG+' WHERE p.id=? AND active=1', (product_id,)).fetchone()
        if not row: raise HTTPException(404, 'Producto no disponible')
        return dict(row)

@app.get('/api/my-products')
def my_products(user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        return [dict(r) for r in con.execute(CATALOG+' WHERE producer_id=?', (user['id'],))]

@app.post('/api/products', status_code=201)
def create_product(data: Product, user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        cur = con.execute('INSERT INTO products(producer_id,name,category,price,unit,stock,active) VALUES(?,?,?,?,?,?,?)', (user['id'], data.name,data.category,data.price,data.unit,data.stock,data.active))
        return {'id':cur.lastrowid}

@app.put('/api/products/{product_id}')
def update_product(product_id: int, data: Product, user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        cur = con.execute('UPDATE products SET name=?,category=?,price=?,unit=?,stock=?,active=? WHERE id=? AND producer_id=?', (data.name,data.category,data.price,data.unit,data.stock,data.active,product_id,user['id']))
        if not cur.rowcount: raise HTTPException(404, 'Producto no encontrado')
    return {'message':'Producto actualizado'}

@app.post('/api/requests', status_code=201)
def create_request(data: Request, user=Depends(current_user)):
    require(user,'consumer')
    with connection() as con:
        con.execute('BEGIN IMMEDIATE')
        p = con.execute('SELECT * FROM products WHERE id=? AND active=1', (data.product_id,)).fetchone()
        if not p: raise HTTPException(404,'Producto no disponible')
        if data.quantity > p['stock']: raise HTTPException(422,'Cantidad superior a disponibilidad')
        cur = con.execute('INSERT INTO requests(product_id,consumer_id,quantity,note,status) VALUES(?,?,?,?,?)', (data.product_id,user['id'],data.quantity,data.note,'Pendiente'))
        return {'id':cur.lastrowid,'status':'Pendiente'}

@app.get('/api/requests')
def requests(user=Depends(current_user)):
    key = 'p.producer_id' if user['role']=='producer' else 'r.consumer_id'
    with connection() as con:
        return [dict(r) for r in con.execute('SELECT r.*,p.name AS product,p.unit FROM requests r JOIN products p ON p.id=r.product_id WHERE '+key+'=? ORDER BY r.id DESC', (user['id'],))]

@app.patch('/api/requests/{request_id}')
def decide(request_id: int, data: Decision, user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        con.execute('BEGIN IMMEDIATE')
        row=con.execute('SELECT r.*,p.producer_id FROM requests r JOIN products p ON p.id=r.product_id WHERE r.id=? AND p.producer_id=?', (request_id,user['id'])).fetchone()
        if not row: raise HTTPException(404,'Solicitud no encontrada')
        if row['status']!='Pendiente': raise HTTPException(409,'Solicitud ya respondida')
        con.execute('UPDATE requests SET status=? WHERE id=?', (data.status,request_id))
    return {'id':request_id,'status':data.status}
