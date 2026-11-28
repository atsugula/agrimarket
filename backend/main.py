import hashlib, os, secrets, sqlite3, time, unicodedata
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, field_validator

DB = os.getenv('AGRIMARKET_DB', str(Path(__file__).with_name('agrimarket.db')))
bearer = HTTPBearer(auto_error=False)

def search_key(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(c))

@contextmanager
def connection():
    con = sqlite3.connect(DB, timeout=10)
    try:
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        con.create_function('search_key', 1, search_key, deterministic=True)
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()

def init_db():
    # Additive, idempotent migration. Never delete existing data.
    with connection() as con:
        con.execute('BEGIN IMMEDIATE')
        for sql in (
            '''CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL, role TEXT NOT NULL)''',
            '''CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,
                user_id INTEGER REFERENCES users(id), expires INTEGER)''',
            '''CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,
                producer_id INTEGER REFERENCES users(id), name TEXT, category TEXT,
                price INTEGER, unit TEXT, stock INTEGER, active INTEGER)''',
            '''CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY,
                product_id INTEGER REFERENCES products(id), consumer_id INTEGER REFERENCES users(id),
                quantity INTEGER, note TEXT, status TEXT, product_name TEXT, product_unit TEXT)''',
        ):
            con.execute(sql)
        columns = {row['name'] for row in con.execute('PRAGMA table_info(requests)')}
        for column in ('product_name', 'product_unit'):
            if column not in columns:
                con.execute(f'ALTER TABLE requests ADD COLUMN {column} TEXT')
        # Older requests had no snapshot; backfill the only data available.
        con.execute("""UPDATE requests SET
            product_name=COALESCE(product_name,(SELECT name FROM products WHERE id=product_id)),
            product_unit=COALESCE(product_unit,(SELECT unit FROM products WHERE id=product_id))
            WHERE product_name IS NULL OR product_unit IS NULL""")
        con.execute('CREATE INDEX IF NOT EXISTS idx_products_owner ON products(producer_id)')
        con.execute('CREATE INDEX IF NOT EXISTS idx_requests_consumer ON requests(consumer_id)')
        con.execute('CREATE INDEX IF NOT EXISTS idx_requests_product ON requests(product_id)')
        con.execute('CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires)')

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield

app = FastAPI(title='AgriMarket API', version='1.0.0', lifespan=lifespan,
              description='Catálogo agrícola local y solicitudes de compra. No procesa pagos.')

class NamedInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator('name', mode='before')
    @classmethod
    def strip_name(cls, value):
        return value.strip() if isinstance(value, str) else value

class Registration(NamedInput):
    email: str = Field(pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$', max_length=254)
    password: str = Field(min_length=8, max_length=128)
    role: Literal['producer', 'consumer']

class Login(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)

class Product(NamedInput):
    category: Literal['Frutas', 'Verduras', 'Granos']
    price: int = Field(gt=0, le=100000000, strict=True)
    unit: Literal['kg', 'docena', 'unidad', 'atado']
    stock: int = Field(ge=0, le=100000000, strict=True)
    active: bool = True

class Request(BaseModel):
    product_id: int = Field(gt=0, strict=True)
    quantity: int = Field(gt=0, le=100000000, strict=True)
    note: str = Field(default='', max_length=500)

class Decision(BaseModel):
    status: Literal['Aceptada', 'Rechazada']

class ProductView(Product):
    id: int
    producer_id: int
    producer: str

class RequestView(BaseModel):
    id: int
    product_id: int
    consumer_id: int
    quantity: int
    note: str
    status: Literal['Pendiente', 'Aceptada', 'Rechazada']
    product: str
    unit: str
    counterpart: str

class UserView(BaseModel):
    id: int
    name: str
    role: Literal['producer', 'consumer']

class SessionView(BaseModel):
    token: str
    user: UserView

class RequestResult(BaseModel):
    id: int
    status: Literal['Pendiente', 'Aceptada', 'Rechazada']

@app.get('/api/health', tags=['Sistema'])
def health():
    with connection() as con:
        con.execute('SELECT id FROM users LIMIT 1').fetchone()
    return {'status': 'ok'}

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

@app.post('/api/register', status_code=201, tags=['Autenticación'])
def register(data: Registration):
    try:
        with connection() as con:
            con.execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)', (data.name, data.email.lower(), password_hash(data.password), data.role))
    except sqlite3.IntegrityError:
        raise HTTPException(409, 'El correo ya existe')
    return {'message': 'Cuenta creada'}

@app.post('/api/login', response_model=SessionView, tags=['Autenticación'])
def login(data: Login):
    with connection() as con:
        user = con.execute('SELECT * FROM users WHERE email=?', (data.email.lower(),)).fetchone()
        if not user or not secrets.compare_digest(user['password'], password_hash(data.password, user['password'].split(':')[0])):
            raise HTTPException(401, 'Credenciales inválidas')
        token = secrets.token_urlsafe(32)
        con.execute('DELETE FROM sessions WHERE expires<=?', (int(time.time()),))
        con.execute('INSERT INTO sessions VALUES(?,?,?)', (digest(token), user['id'], int(time.time())+28800))
        return {'token': token, 'user': {k:user[k] for k in ('id','name','role')}}

@app.post('/api/logout', tags=['Autenticación'])
def logout(user=Depends(current_user), credentials=Depends(bearer)):
    with connection() as con:
        con.execute('DELETE FROM sessions WHERE token=?', (digest(credentials.credentials),))
    return {'message': 'Sesión cerrada'}

CATALOG = 'SELECT p.*,u.name AS producer FROM products p JOIN users u ON u.id=p.producer_id'

@app.get('/api/products', response_model=list[ProductView], tags=['Productos'])
def products(q: str = Query('', max_length=100), category: Literal['', 'Frutas', 'Verduras', 'Granos'] = ''):
    with connection() as con:
        return [dict(r) for r in con.execute(CATALOG + """ WHERE active=1
            AND (instr(search_key(p.name), search_key(?))>0 OR instr(search_key(u.name), search_key(?))>0)
            AND (?='' OR category=?) ORDER BY p.id DESC""", (q.strip(), q.strip(), category, category))]

@app.get('/api/products/{product_id}', response_model=ProductView, tags=['Productos'])
def detail(product_id: int):
    with connection() as con:
        row = con.execute(CATALOG+' WHERE p.id=? AND active=1', (product_id,)).fetchone()
        if not row: raise HTTPException(404, 'Producto no disponible')
        return dict(row)

@app.get('/api/my-products', response_model=list[ProductView], tags=['Productos'])
def my_products(user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        return [dict(r) for r in con.execute(CATALOG+' WHERE producer_id=?', (user['id'],))]

@app.post('/api/products', status_code=201, tags=['Productos'])
def create_product(data: Product, user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        cur = con.execute('INSERT INTO products(producer_id,name,category,price,unit,stock,active) VALUES(?,?,?,?,?,?,?)', (user['id'], data.name,data.category,data.price,data.unit,data.stock,data.active))
        return {'id':cur.lastrowid}

@app.put('/api/products/{product_id}', tags=['Productos'])
def update_product(product_id: int, data: Product, user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        cur = con.execute('UPDATE products SET name=?,category=?,price=?,unit=?,stock=?,active=? WHERE id=? AND producer_id=?', (data.name,data.category,data.price,data.unit,data.stock,data.active,product_id,user['id']))
        if not cur.rowcount: raise HTTPException(404, 'Producto no encontrado')
    return {'message':'Producto actualizado'}

@app.post('/api/requests', status_code=201, response_model=RequestResult, tags=['Solicitudes'])
def create_request(data: Request, user=Depends(current_user)):
    require(user,'consumer')
    with connection() as con:
        con.execute('BEGIN IMMEDIATE')
        p = con.execute('SELECT * FROM products WHERE id=? AND active=1', (data.product_id,)).fetchone()
        if not p: raise HTTPException(404,'Producto no disponible')
        if data.quantity > p['stock']: raise HTTPException(422,'Cantidad superior a disponibilidad')
        cur = con.execute('INSERT INTO requests(product_id,consumer_id,quantity,note,status,product_name,product_unit) VALUES(?,?,?,?,?,?,?)', (data.product_id,user['id'],data.quantity,data.note,'Pendiente',p['name'],p['unit']))
        return {'id':cur.lastrowid,'status':'Pendiente'}

@app.get('/api/requests', response_model=list[RequestView], tags=['Solicitudes'])
def requests(user=Depends(current_user)):
    is_producer = user['role'] == 'producer'
    key = 'p.producer_id' if is_producer else 'r.consumer_id'
    counterpart = 'consumer.name' if is_producer else 'producer.name'
    with connection() as con:
        return [dict(r) for r in con.execute(f"""SELECT r.id,r.product_id,r.consumer_id,
            r.quantity,r.note,r.status,r.product_name AS product,r.product_unit AS unit,
            {counterpart} AS counterpart FROM requests r
            JOIN products p ON p.id=r.product_id
            JOIN users consumer ON consumer.id=r.consumer_id
            JOIN users producer ON producer.id=p.producer_id
            WHERE {key}=? ORDER BY r.id DESC""", (user['id'],))]

@app.patch('/api/requests/{request_id}', response_model=RequestResult, tags=['Solicitudes'])
def decide(request_id: int, data: Decision, user=Depends(current_user)):
    require(user,'producer')
    with connection() as con:
        con.execute('BEGIN IMMEDIATE')
        row=con.execute('SELECT r.*,p.producer_id FROM requests r JOIN products p ON p.id=r.product_id WHERE r.id=? AND p.producer_id=?', (request_id,user['id'])).fetchone()
        if not row: raise HTTPException(404,'Solicitud no encontrada')
        if row['status']!='Pendiente': raise HTTPException(409,'Solicitud ya respondida')
        con.execute('UPDATE requests SET status=? WHERE id=?', (data.status,request_id))
    return {'id':request_id,'status':data.status}
