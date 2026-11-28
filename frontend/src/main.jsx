import React, {createContext,useContext,useEffect,useReducer,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route,Link,NavLink,useParams,useNavigate,Navigate} from 'react-router-dom';
import axios from 'axios';
import './style.css';
import './integration.css';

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
const visuals={Frutas:['🍎','#eadf9e'],Verduras:['🥬','#bed3a2'],Granos:['🫘','#d7bd9d']};
function Brand(){return <Link className="brand" to="/" aria-label="AgriMarket, ir al catálogo"><span className="brand-mark" aria-hidden="true">A</span><span>Agri<span className="brand-light">Market</span></span></Link>;}
function Card({product:p}){
  const [symbol,color]=visuals[p.category]||['🌱','#dce7bf'];
  return <article className="product-card"><Link to={`/productos/${p.id}`} className="product-visual" style={{'--visual':color}} aria-label={`Ver ${p.name}`}><span className="product-tag">{p.category}</span><span className="produce-art" aria-hidden="true">{symbol}</span></Link><div className="product-content"><h3>{p.name}</h3><p className="muted">{p.producer}</p><p className="offer-price">{money(p.price)} / {p.unit}</p><p className="muted">{p.stock} {p.unit} disponibles</p><Link className="button button-outline full" to={`/productos/${p.id}`}>Ver producto</Link></div></article>;
}
function Catalog(){
  const [q,setQ]=useState(''),[category,setCategory]=useState('');
  const state=useLoad('/products?'+new URLSearchParams({q,category}));
  return <><section className="hero"><div className="hero-copy"><p className="eyebrow"><span className="live-dot"/> Del campo a tu mesa</p><h1>Lo local sabe<br/><em>mejor.</em></h1><p className="hero-text">Encuentra productos de productores de tu región. Conoce quién los cultiva y consulta su disponibilidad.</p><a className="button button-light" href="#productos">Explorar productos <span aria-hidden="true">↘</span></a></div><div className="hero-art" aria-hidden="true"><div className="sun"/><div className="hero-leaf leaf-one">✦</div><div className="hero-leaf leaf-two">✿</div><div className="hero-circle"><span>FRESCO<br/>Y LOCAL</span></div><div className="hero-squiggle"/></div></section><section className="content-section" id="productos"><div className="section-heading"><div><p className="eyebrow green">Selección local</p><h2>Encuentra lo que buscas</h2><p className="muted">Oferta publicada directamente por productores.</p></div><Link className="text-button" to="/productor">¿Eres productor? Publica tu oferta →</Link></div><div className="toolbar"><label className="searchbox"><span aria-hidden="true">⌕</span><span className="sr-only">Buscar productos</span><input type="search" placeholder="Busca frutas, verduras…" value={q} onChange={e=>setQ(e.target.value)}/></label><label className="select-wrap"><span className="sr-only">Categoría</span><select value={category} onChange={e=>setCategory(e.target.value)}><option value="">Todas las categorías</option>{categories.map(c=><option key={c}>{c}</option>)}</select></label><button className="filter-clear" onClick={()=>{setQ('');setCategory('');}}>Limpiar</button></div><Status state={state}/>{!state.loading&&!state.error&&!state.data.length&&<p className="empty-state">No hay productos con estos filtros.</p>}<div className="product-grid grid" aria-live="polite">{state.data.map(p=><Card key={p.id} product={p}/>)}</div></section><section className="trust-strip">{[['01','Directo del productor','Conoce quién cultiva lo que compras.'],['02','Oferta clara','Precio y disponibilidad a la vista.'],['03','Compra sencilla','Envía una solicitud en pocos pasos.']].map(([n,title,copy])=><div key={n}><span className="trust-icon">{n}</span><div><strong>{title}</strong><p>{copy}</p></div></div>)}</section></>;
}
function Detail(){
  const {id}=useParams(),{session}=useSession(),navigate=useNavigate();
  const state=useLoad(`/products/${id}`),[quantity,setQuantity]=useState(1),[note,setNote]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setBusy(true);setError('');try{await api.post('/requests',{product_id:Number(id),quantity:Number(quantity),note},auth(session));navigate('/solicitudes');}catch(e){setError(message(e));}finally{setBusy(false);}}
  const p=state.data;
  return <section className="content-screen"><Link className="back-link" to="/">← Volver al catálogo</Link><Status state={state}/>{p.id&&<div className="detail-layout"><div className="detail-image" aria-hidden="true"><span className="detail-emoji">{(visuals[p.category]||["🌱"])[0]}</span></div><div className="detail-copy"><p className="eyebrow green">{p.category}</p><h1>{p.name}</h1><p className="producer-line">Cultivado por <strong>{p.producer}</strong></p><p className="detail-price">{money(p.price)} / {p.unit}</p><p>{p.stock} {p.unit} disponibles</p>{session?.user.role==='consumer'&&p.stock>0?<form className="stack-form" onSubmit={submit}><label>Cantidad ({p.unit})<input type="number" min="1" max={p.stock} required value={quantity} onChange={e=>setQuantity(e.target.value)}/></label><label>Nota opcional<textarea value={note} maxLength={500} onChange={e=>setNote(e.target.value)}/></label><p>Esta es una solicitud, no un pago.</p><button className="button button-primary" disabled={busy}>Enviar solicitud</button></form>:!session&&<Link className="button button-primary" to="/login">Ingresa para solicitar</Link>}{error&&<p role="alert">{error}</p>}</div></div>}</section>;
}
function Account({register=false}){
  const {setSession}=useSession(),navigate=useNavigate(),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setBusy(true);setError('');const values=Object.fromEntries(new FormData(e.currentTarget));try{if(register){await api.post('/register',values);navigate('/login');}else{const {data}=await api.post('/login',values);setSession(data);navigate(data.user.role==='producer'?'/productor':'/');}}catch(e){setError(message(e));}finally{setBusy(false);}}
  return <section className="content-screen"><div className="auth-layout"><div className="auth-aside"><p className="eyebrow">AgriMarket</p><h2>La cosecha local, más cerca.</h2><p>Un espacio sencillo para conectar productores y consumidores de la región.</p><div className="auth-decoration" aria-hidden="true">✿</div></div><div className="auth-card"><Link className="back-link" to="/">← Volver</Link><p className="eyebrow green">{register?'Empecemos':'Bienvenido de vuelta'}</p><h1>{register?'Crea tu cuenta':'Ingresa a tu cuenta'}</h1><form className="stack-form" onSubmit={submit}>{register&&<><label>Nombre<input name="name" required maxLength={100}/></label><label>Perfil<select name="role"><option value="consumer">Consumidor</option><option value="producer">Productor</option></select></label></>}<label>Correo<input name="email" type="email" required/></label><label>Contraseña<input name="password" type="password" required minLength={8} maxLength={128}/></label><button className="button button-primary" disabled={busy}>{register?'Registrar':'Ingresar'}</button>{error&&<p role="alert">{error}</p>}</form><p className="auth-switch"><Link className="link-button" to={register?'/login':'/registro'}>{register?'Ya tengo una cuenta':'Crear cuenta'}</Link></p></div></div></section>;
}
const blank={name:'',category:'Frutas',price:1000,unit:'kg',stock:0,active:true};
function Producer(){
  const {session}=useSession(),[revision,refresh]=useState(0),[editing,setEditing]=useState(null),[form,setForm]=useState(blank),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const state=useLoad('/my-products',session.token,revision);
  function change(e){const {name,value,type,checked}=e.target;setForm(f=>({...f,[name]:type==='checkbox'?checked:type==='number'?Number(value):value}));}
  async function save(e){e.preventDefault();setBusy(true);setError('');try{if(editing)await api.put(`/products/${editing}`,form,auth(session));else await api.post('/products',form,auth(session));setEditing(null);setForm(blank);refresh(n=>n+1);}catch(e){setError(message(e));}finally{setBusy(false);}}
  function edit(p){setEditing(p.id);setForm({name:p.name,category:p.category,price:p.price,unit:p.unit,stock:p.stock,active:Boolean(p.active)});}
  return <section className="content-screen"><div className="producer-banner"><div><p className="eyebrow">Tu espacio de productor</p><h1>Tu cosecha merece ser vista.</h1><p>Publica tu oferta y mantén al día la disponibilidad.</p><Link className="button button-light" to="/solicitudes">Solicitudes recibidas →</Link></div><div className="producer-stat"><span>01</span><strong>Publica</strong><small>Precio y disponibilidad claros</small><span>02</span><strong>Recibe</strong><small>Solicitudes en un solo lugar</small></div></div><div className="producer-heading form-card"><h2>{editing?'Editar producto':'Publicar producto'}</h2><form className="stack-form" onSubmit={save}><label>Nombre<input name="name" value={form.name} onChange={change} required/></label><label>Categoría<select name="category" value={form.category} onChange={change}>{categories.map(c=><option key={c}>{c}</option>)}</select></label><label>Precio (COP)<input name="price" type="number" min="1" required value={form.price} onChange={change}/></label><label>Unidad<select name="unit" value={form.unit} onChange={change}>{['kg','docena','unidad','atado'].map(u=><option key={u}>{u}</option>)}</select></label><label>Disponibilidad<input name="stock" type="number" min="0" required value={form.stock} onChange={change}/></label><label><input name="active" type="checkbox" checked={form.active} onChange={change}/> Producto activo</label><button className="button button-primary" disabled={busy}>Guardar</button>{editing&&<button className="button button-outline" type="button" onClick={()=>{setEditing(null);setForm(blank);}}>Cancelar</button>}</form>{error&&<p role="alert">{error}</p>}</div><h2 className="producer-heading">Mis productos</h2><Status state={state}/><div className="producer-products">{state.data.map(p=><article className="card" key={p.id}><h3>{p.name}</h3><p>{p.active?'Activo':'Inactivo'} · {p.stock} {p.unit}</p><button className="button button-outline" onClick={()=>edit(p)}>Editar</button></article>)}</div></section>;
}
function Requests(){
  const {session}=useSession(),[revision,refresh]=useState(0),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const state=useLoad('/requests',session.token,revision);
  async function decide(id,status){setBusy(true);setError('');try{await api.patch(`/requests/${id}`,{status},auth(session));refresh(n=>n+1);}catch(e){setError(message(e));}finally{setBusy(false);}}
  return <section className="content-screen"><div className="section-heading"><div><p className="eyebrow green">Seguimiento</p><h1>{session.user.role==='producer'?'Solicitudes recibidas':'Mis solicitudes'}</h1></div><button className="button button-outline" onClick={()=>refresh(n=>n+1)}>Actualizar</button></div><Status state={state}/>{error&&<p role="alert">{error}</p>}{!state.loading&&!state.error&&!state.data.length&&<p>No hay solicitudes.</p>}{state.data.map(r=><article className="card request-card" key={r.id}><h2>{r.product}</h2><p>{r.quantity} {r.unit} <span className={`status-pill ${r.status==='Aceptada'?'accepted':r.status==='Rechazada'?'rejected':'pending'}`}>{r.status}</span></p><p>{r.note}</p>{session.user.role==='producer'&&r.status==='Pendiente'&&<><button className="button button-outline" disabled={busy} onClick={()=>decide(r.id,'Aceptada')}>Aceptar</button> <button className="button button-outline" disabled={busy} onClick={()=>decide(r.id,'Rechazada')}>Rechazar</button></>}</article>)}</section>;
}
function Guard({role,children}){const {session}=useSession();return !session?<Navigate to="/login" replace/>:role&&session.user.role!==role?<Navigate to="/" replace/>:children;}
function App(){const {session,setSession}=useSession();const [menu,setMenu]=useState(false);async function logout(){try{await api.post('/logout',{},auth(session));}catch{alert('No se pudo revocar la sesión en el servidor.');}finally{setSession(null);}}
  return <><a className="skip-link" href="#main">Saltar al contenido</a><header className="topbar"><Brand/><nav className={`topnav ${menu?'open':''}`} aria-label="Navegación principal" onClick={()=>setMenu(false)}><NavLink end className="nav-link" to="/">Explorar</NavLink>{session?<>{session.user.role==='producer'&&<NavLink className="nav-link" to="/productor">Mi espacio</NavLink>}<NavLink className="nav-link" to="/solicitudes">Solicitudes</NavLink><button className="button button-outline" onClick={logout}>Salir</button></>:<NavLink className="nav-link" to="/login">Ingresar</NavLink>}</nav><div className="top-actions"><button className="menu-button" aria-label="Menú" aria-expanded={menu} onClick={()=>setMenu(v=>!v)}>☰</button></div></header><main id="main"><Routes><Route path="/" element={<Catalog/>}/><Route path="/productos/:id" element={<Detail/>}/><Route path="/login" element={<Account key="login"/>}/><Route path="/registro" element={<Account key="register" register/>}/><Route path="/productor" element={<Guard role="producer"><Producer/></Guard>}/><Route path="/solicitudes" element={<Guard><Requests/></Guard>}/><Route path="*" element={<p>Página no encontrada. <Link to="/">Volver</Link></p>}/></Routes></main><footer className="footer"><Brand/><p>Una propuesta para acercar el campo y la comunidad.</p><span>AgriMarket · 2026</span></footer></>;
}
createRoot(document.getElementById('root')).render(<BrowserRouter><Provider><App/></Provider></BrowserRouter>);
