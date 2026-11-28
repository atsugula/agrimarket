from fastapi.testclient import TestClient
import main

def test_cycle(tmp_path,monkeypatch):
    monkeypatch.setattr(main,'DB',str(tmp_path/'test.db'))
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
