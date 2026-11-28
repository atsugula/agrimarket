import test from 'node:test';
import assert from 'node:assert/strict';
import {initialLoad,reducer,destination,message} from '../src/logic.js';

test('carga, éxito y error mantienen el estado coherente',()=>{
  const loading=reducer(initialLoad,{type:'loading'});
  const success=reducer(loading,{type:'success',data:[{id:1}]});
  assert.deepEqual(success,{loading:false,data:[{id:1}],error:''});
  assert.deepEqual(reducer(success,{type:'error',error:'Sin conexión'}),{loading:false,data:[],error:'Sin conexión'});
  assert.equal(reducer(success,{type:'unknown'}),success);
});
test('regreso tras autenticación conserva destinos permitidos',()=>{
  assert.equal(destination('consumer','/productos/12'),'/productos/12');
  assert.equal(destination('producer','/productor'),'/productor');
  assert.equal(destination('consumer','/productor'),'/');
  assert.equal(destination('producer','/solicitudes'),'/solicitudes');
});
test('rechaza destinos externos o inválidos',()=>{
  for(const from of ['//external.example','https://external.example','/productos/abc','/productos/1/extra',undefined])assert.equal(destination('consumer',from),'/');
  assert.equal(destination('producer',null),'/productor');
});
test('errores de API y red reciben mensajes entendibles',()=>{
  assert.match(message({response:{status:401}}),/Ingresa/);
  assert.equal(message({response:{data:{detail:'Producto no disponible'}}}),'Producto no disponible');
  assert.match(message({response:{data:{detail:[{loc:['body','quantity']}]}}}),/cantidad/);
  assert.match(message({}),/conexión/);
});
