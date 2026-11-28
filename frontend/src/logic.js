// Pure state and navigation rules, shared with the frontend tests.
export const initialLoad = {loading:true,data:[],error:''};
export function reducer(state,action){
  if(action.type==='loading')return {loading:true,data:[],error:''};
  if(action.type==='success')return {loading:false,data:action.data,error:''};
  if(action.type==='error')return {loading:false,data:[],error:action.error};
  return state;
}
export function destination(role,from){
  if(from==='/productor'&&role==='producer')return from;
  if(from==='/solicitudes'||/^\/productos\/[1-9]\d*$/.test(from||''))return from;
  return role==='producer'?'/productor':'/';
}
export function message(error){
  const detail=error.response?.data?.detail;
  if(error.response?.status===401)return 'La sesión o las credenciales no son válidas. Ingresa nuevamente.';
  if(typeof detail==='string')return detail;
  if(Array.isArray(detail)){
    const labels={name:'nombre',email:'correo',password:'contraseña',role:'perfil',category:'categoría',price:'precio',unit:'unidad',stock:'disponibilidad',quantity:'cantidad',note:'nota',product_id:'producto',status:'estado',q:'búsqueda'};
    return 'Revisa los campos: '+[...new Set(detail.map(d=>labels[d.loc?.at(-1)]||'dato'))].join(', ')+'.';
  }
  return 'No fue posible completar la operación. Verifica los datos o la conexión.';
}
