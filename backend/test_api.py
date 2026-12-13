from fastapi.testclient import TestClient
import main

def test_cycle(tmp_path,monkeypatch):
    monkeypatch.setattr(main,'DB',str(tmp_path/'test.db'))
    main.init_db()
    c=TestClient(main.app)
    def account(name,role):
        data={'name':name,'email':name+'@example.com','password':'Test-pass-2026','role':role}
        assert c.post('/api/register',json=data).status_code==201
        r=c.post('/api/login',json={'email':data['email'],'password':data['password']})
        assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']}
    producer=account('producer','producer'); other=account('other','producer'); consumer=account('consumer','consumer')
    p={'name':'Tomate','category':'Verduras','price':3000,'unit':'kg','stock':10,'active':True}
    assert c.post('/api/products',json=p,headers=consumer).status_code==403
    r=c.post('/api/products',json=p,headers=producer); assert r.status_code==201
    pid=r.json()['id']; assert c.get('/api/products?q=Tom&category=Verduras').json()[0]['id']==pid
    assert c.get(f'/api/products/{pid}').status_code==200
    assert c.put(f'/api/products/{pid}',json=p,headers=other).status_code==404
    assert c.post('/api/requests',json={'product_id':pid,'quantity':11},headers=consumer).status_code==422
    r=c.post('/api/requests',json={'product_id':pid,'quantity':3},headers=consumer); assert r.status_code==201 and r.json()['status']=='Pendiente'
    rid=r.json()['id']; assert c.get('/api/requests',headers=other).json()==[]
    assert c.patch(f'/api/requests/{rid}',json={'status':'Aceptada'},headers=other).status_code==404
    assert c.patch(f'/api/requests/{rid}',json={'status':'Aceptada'},headers=producer).status_code==200
    assert c.patch(f'/api/requests/{rid}',json={'status':'Rechazada'},headers=producer).status_code==409
    assert c.get('/api/requests',headers=consumer).json()[0]['status']=='Aceptada'
    assert c.put(f'/api/products/{pid}',json={**p,'active':False},headers=producer).status_code==200
    assert c.get('/api/products').json()==[]
    assert c.get(f'/api/products/{pid}').status_code==404
    assert c.post('/api/logout',headers=consumer).status_code==200
    assert c.get('/api/requests',headers=consumer).status_code==401
    assert '/api/products' in c.get('/openapi.json').json()['paths']

import sqlite3
import pytest

@pytest.fixture(autouse=True)
def sqlite_only(monkeypatch):
    monkeypatch.setattr(main, 'DATABASE_URL', '')

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DB', str(tmp_path/'test.db'))
    with TestClient(main.app) as c:
        yield c

def login_as(c, name, role):
    credentials = {'email': name.lower().replace(' ','.')+'@example.com', 'password':'Test-pass-2026'}
    assert c.post('/api/register', json={**credentials, 'name':name, 'role':role}).status_code == 201
    r = c.post('/api/login', json=credentials)
    assert r.status_code == 200
    return {'Authorization':'Bearer '+r.json()['token']}

def offer(**overrides):
    return {'name':'Limón Tahití','category':'Frutas','price':3500,'unit':'kg','stock':10,'active':True,**overrides}

def test_search_and_validation(client):
    p = login_as(client, 'Finca El Rosal', 'producer')
    assert client.post('/api/products', json=offer(), headers=p).status_code == 201
    assert len(client.get('/api/products', params={'q':'LIMON'}).json()) == 1
    assert len(client.get('/api/products', params={'q':'rosal'}).json()) == 1
    assert client.get('/api/products', params={'q':'%'}).json() == []
    assert client.get('/api/products', params={'category':'Otra'}).status_code == 422
    assert client.get('/api/products', params={'q':'a'*101}).status_code == 422
    assert client.post('/api/products', json=offer(name='   '), headers=p).status_code == 422
    assert client.post('/api/products', json=offer(stock=-1), headers=p).status_code == 422
    assert client.post('/api/products', json=offer(price=True), headers=p).status_code == 422
    assert client.get('/api/health').json() == {'status':'ok'}
    assert client.get('/api/products').json()[0]['active'] is True
    assert client.post('/api/register', json={'name':'  ','email':'bad@example.com','password':'Test-pass-2026','role':'consumer'}).status_code == 422

def test_request_history_and_ownership(client):
    p = login_as(client, 'Productor Uno', 'producer')
    c = login_as(client, 'Consumidor Uno', 'consumer')
    other = login_as(client, 'Consumidor Dos', 'consumer')
    pid = client.post('/api/products', json=offer(), headers=p).json()['id']
    assert client.post('/api/requests', json={'product_id':pid,'quantity':True}, headers=c).status_code == 422
    rid = client.post('/api/requests', json={'product_id':pid,'quantity':3}, headers=c).json()['id']
    assert client.put(f'/api/products/{pid}', json=offer(name='Limón verde',unit='unidad'), headers=p).status_code == 200
    received = client.get('/api/requests', headers=p).json()[0]
    sent = client.get('/api/requests', headers=c).json()[0]
    assert received['product'] == sent['product'] == 'Limón Tahití'
    assert received['unit'] == sent['unit'] == 'kg'
    assert received['counterpart'] == 'Consumidor Uno' and sent['counterpart'] == 'Productor Uno'
    assert 'email' not in received and client.get('/api/requests', headers=other).json() == []
    assert client.patch(f'/api/requests/{rid}', json={'status':'Rechazada'}, headers=c).status_code == 403
    assert client.patch(f'/api/requests/{rid}', json={'status':'Rechazada'}, headers=p).status_code == 200
    assert client.get('/api/requests', headers=c).json()[0]['status'] == 'Rechazada'
    assert client.get(f'/api/products/{pid}').json()['stock'] == 10

def test_migration_preserves_existing_requests(tmp_path, monkeypatch):
    db = str(tmp_path/'legacy.db')
    monkeypatch.setattr(main, 'DB', db)
    with sqlite3.connect(db) as con:
        con.executescript('''CREATE TABLE products(id INTEGER PRIMARY KEY, producer_id INTEGER,
            name TEXT, category TEXT, price INTEGER, unit TEXT, stock INTEGER, active INTEGER);
            CREATE TABLE requests(id INTEGER PRIMARY KEY, product_id INTEGER, consumer_id INTEGER,
            quantity INTEGER, note TEXT, status TEXT);
            INSERT INTO products VALUES(1,1,'Tomate','Verduras',3000,'kg',10,1);
            INSERT INTO requests VALUES(1,1,2,3,'','Pendiente');''')
    main.init_db(); main.init_db()
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT product_name,product_unit,quantity,status FROM requests').fetchone() == ('Tomate','kg',3,'Pendiente')
        con.execute("UPDATE products SET unit='unidad' WHERE id=1")
    main.init_db()
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT product_unit FROM requests').fetchone()[0] == 'kg'
