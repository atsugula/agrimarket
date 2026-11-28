import React, {createContext,useContext,useEffect,useReducer,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route,Link,useParams,useNavigate,Navigate} from 'react-router-dom';
import axios from 'axios';
import './style.css';

const api=axios.create({baseURL:'/api',timeout:10000});
const Session=createContext(null);
const auth=session=>({headers:{Authorization:`Bearer ${session.token}`}});
const message=e=>typeof e.response?.data?.detail==='string'?e.response.data.detail:'No fue posible completar la operación. Verifica los datos o la conexión.';
function Provider({children}){
  const [session,setSession]=useState(null);
  return <Session.Provider value={{session,setSession}}>{children}</Session.Provider>;
}
const useSession=()=>useContext(Session);
function reducer(state,action){
  if(action.type==='loading')return {loading:true,data:[],error:''};
  if(action.type==='success')return {loading:false,data:action.data,error:''};
  if(action.type==='error')return {loading:false,data:[],error:action.error};
  return state;
}
function useLoad(path,token,revision=0){
  const [state,dispatch]=useReducer(reducer,{loading:true,data:[],error:''});
  useEffect(()=>{
    const controller=new AbortController();
    dispatch({type:'loading'});
    api.get(path,{signal:controller.signal,headers:token?{Authorization:`Bearer ${token}`}:{}})
      .then(r=>dispatch({type:'success',data:r.data}))
      .catch(e=>{if(!controller.signal.aborted)dispatch({type:'error',error:message(e)});});
    return ()=>controller.abort();
  },[path,token,revision]);
  return state;
}
function Status({state}){return <>{state.loading&&<p role="status">Cargando…</p>}{state.error&&<p role="alert">{state.error}</p>}</>;}
const money=n=>new Intl.NumberFormat('es-CO',{style:'currency',currency:'COP',maximumFractionDigits:0}).format(n);
const categories=['Frutas','Verduras','Granos'];
function Card({product:p}){return <article className="card"><small>{p.category}</small><h2>{p.name}</h2><p>{p.producer}</p><strong>{money(p.price)} / {p.unit}</strong><p>{p.stock} disponibles</p><Link to={`/productos/${p.id}`}>Ver producto</Link></article>;}
function Catalog(){
  const [q,setQ]=useState(''),[category,setCategory]=useState('');
  const state=useLoad('/products?'+new URLSearchParams({q,category}));
  return <><section className="hero"><h1>Lo local sabe mejor.</h1><p>Encuentra productos de tu región y consulta su disponibilidad.</p></section><h2>Explorar productos</h2><div className="filters"><label>Buscar<input type="search" value={q} onChange={e=>setQ(e.target.value)}/></label><label>Categoría<select value={category} onChange={e=>setCategory(e.target.value)}><option value="">Todas</option>{categories.map(c=><option key={c}>{c}</option>)}</select></label></div><Status state={state}/>{!state.loading&&!state.error&&!state.data.length&&<p>No hay productos con estos filtros.</p>}<div className="grid">{state.data.map(p=><Card key={p.id} product={p}/>)}</div></>;
}
function Detail(){
  const {id}=useParams(),{session}=useSession(),navigate=useNavigate();
  const state=useLoad(`/products/${id}`),[quantity,setQuantity]=useState(1),[note,setNote]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setBusy(true);setError('');try{await api.post('/requests',{product_id:Number(id),quantity:Number(quantity),note},auth(session));navigate('/solicitudes');}catch(e){setError(message(e));}finally{setBusy(false);}}
  const p=state.data;
  return <><Link to="/">Volver al catálogo</Link><Status state={state}/>{p.id&&<><h1>{p.name}</h1><p>{p.producer} · {p.category}</p><p>{money(p.price)} / {p.unit} · {p.stock} disponibles</p>{session?.user.role==='consumer'&&p.stock>0?<form onSubmit={submit}><label>Cantidad ({p.unit})<input type="number" min="1" max={p.stock} required value={quantity} onChange={e=>setQuantity(e.target.value)}/></label><label>Nota opcional<textarea value={note} maxLength={500} onChange={e=>setNote(e.target.value)}/></label><p>Esta es una solicitud, no un pago.</p><button disabled={busy}>Enviar solicitud</button></form>:!session&&<Link to="/login">Ingresa para solicitar</Link>}{error&&<p role="alert">{error}</p>}</>}</>;
}
function Account({register=false}){
  const {setSession}=useSession(),navigate=useNavigate(),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setBusy(true);setError('');const values=Object.fromEntries(new FormData(e.currentTarget));try{if(register){await api.post('/register',values);navigate('/login');}else{const {data}=await api.post('/login',values);setSession(data);navigate(data.user.role==='producer'?'/productor':'/');}}catch(e){setError(message(e));}finally{setBusy(false);}}
  return <><h1>{register?'Crea tu cuenta':'Ingresa a tu cuenta'}</h1><form onSubmit={submit}>{register&&<><label>Nombre<input name="name" required maxLength={100}/></label><label>Perfil<select name="role"><option value="consumer">Consumidor</option><option value="producer">Productor</option></select></label></>}<label>Correo<input name="email" type="email" required/></label><label>Contraseña<input name="password" type="password" required minLength={8} maxLength={128}/></label><button disabled={busy}>{register?'Registrar':'Ingresar'}</button>{error&&<p role="alert">{error}</p>}</form><Link to={register?'/login':'/registro'}>{register?'Ya tengo una cuenta':'Crear cuenta'}</Link></>;
}
const blank={name:'',category:'Frutas',price:1000,unit:'kg',stock:0,active:true};
function Producer(){
  const {session}=useSession(),[revision,refresh]=useState(0),[editing,setEditing]=useState(null),[form,setForm]=useState(blank),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const state=useLoad('/my-products',session.token,revision);
  function change(e){const {name,value,type,checked}=e.target;setForm(f=>({...f,[name]:type==='checkbox'?checked:type==='number'?Number(value):value}));}
  async function save(e){e.preventDefault();setBusy(true);setError('');try{if(editing)await api.put(`/products/${editing}`,form,auth(session));else await api.post('/products',form,auth(session));setEditing(null);setForm(blank);refresh(n=>n+1);}catch(e){setError(message(e));}finally{setBusy(false);}}
  function edit(p){setEditing(p.id);setForm({name:p.name,category:p.category,price:p.price,unit:p.unit,stock:p.stock,active:Boolean(p.active)});}
  return <><h1>Mi espacio de productor</h1><Link to="/solicitudes">Solicitudes recibidas</Link><h2>{editing?'Editar producto':'Publicar producto'}</h2><form onSubmit={save}><label>Nombre<input name="name" value={form.name} onChange={change} required/></label><label>Categoría<select name="category" value={form.category} onChange={change}>{categories.map(c=><option key={c}>{c}</option>)}</select></label><label>Precio (COP)<input name="price" type="number" min="1" required value={form.price} onChange={change}/></label><label>Unidad<select name="unit" value={form.unit} onChange={change}>{['kg','docena','unidad','atado'].map(u=><option key={u}>{u}</option>)}</select></label><label>Disponibilidad<input name="stock" type="number" min="0" required value={form.stock} onChange={change}/></label><label><input name="active" type="checkbox" checked={form.active} onChange={change}/> Producto activo</label><button disabled={busy}>Guardar</button>{editing&&<button type="button" onClick={()=>{setEditing(null);setForm(blank);}}>Cancelar</button>}</form>{error&&<p role="alert">{error}</p>}<h2>Mis productos</h2><Status state={state}/><div className="grid">{state.data.map(p=><article className="card" key={p.id}><h3>{p.name}</h3><p>{p.active?'Activo':'Inactivo'} · {p.stock} {p.unit}</p><button onClick={()=>edit(p)}>Editar</button></article>)}</div></>;
}
function Requests(){
  const {session}=useSession(),[revision,refresh]=useState(0),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const state=useLoad('/requests',session.token,revision);
  async function decide(id,status){setBusy(true);setError('');try{await api.patch(`/requests/${id}`,{status},auth(session));refresh(n=>n+1);}catch(e){setError(message(e));}finally{setBusy(false);}}
  return <><h1>{session.user.role==='producer'?'Solicitudes recibidas':'Mis solicitudes'}</h1><button onClick={()=>refresh(n=>n+1)}>Actualizar</button><Status state={state}/>{error&&<p role="alert">{error}</p>}{!state.loading&&!state.error&&!state.data.length&&<p>No hay solicitudes.</p>}{state.data.map(r=><article className="card" key={r.id}><h2>{r.product}</h2><p>{r.quantity} {r.unit} · {r.status}</p><p>{r.note}</p>{session.user.role==='producer'&&r.status==='Pendiente'&&<><button disabled={busy} onClick={()=>decide(r.id,'Aceptada')}>Aceptar</button> <button disabled={busy} onClick={()=>decide(r.id,'Rechazada')}>Rechazar</button></>}</article>)}</>;
}
function Guard({role,children}){const {session}=useSession();return !session?<Navigate to="/login" replace/>:role&&session.user.role!==role?<Navigate to="/" replace/>:children;}
function App(){const {session,setSession}=useSession();async function logout(){try{await api.post('/logout',{},auth(session));}catch{alert('No se pudo revocar la sesión en el servidor.');}finally{setSession(null);}}
  return <><a className="skip" href="#main">Saltar al contenido</a><header><Link className="brand" to="/">AgriMarket</Link><nav aria-label="Navegación principal"><Link to="/">Explorar</Link>{session?<>{session.user.role==='producer'&&<Link to="/productor">Mi espacio</Link>}<Link to="/solicitudes">Solicitudes</Link><button onClick={logout}>Salir</button></>:<Link to="/login">Ingresar</Link>}</nav></header><main id="main"><Routes><Route path="/" element={<Catalog/>}/><Route path="/productos/:id" element={<Detail/>}/><Route path="/login" element={<Account key="login"/>}/><Route path="/registro" element={<Account key="register" register/>}/><Route path="/productor" element={<Guard role="producer"><Producer/></Guard>}/><Route path="/solicitudes" element={<Guard><Requests/></Guard>}/><Route path="*" element={<p>Página no encontrada. <Link to="/">Volver</Link></p>}/></Routes></main><footer>AgriMarket · Del campo a tu mesa</footer></>;
}
createRoot(document.getElementById('root')).render(<BrowserRouter><Provider><App/></Provider></BrowserRouter>);
