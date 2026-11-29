const token=document.querySelector('meta[name="practica-token"]').content;
const $=id=>document.getElementById(id);
async function api(ruta,metodo='GET',datos){
  const opciones={method:metodo,credentials:'same-origin',headers:{'X-Practica-Token':token}};
  if(datos!==undefined){opciones.headers['Content-Type']='application/json';opciones.body=JSON.stringify(datos);}
  const r=await fetch(ruta,opciones);let j;try{j=await r.json();}catch(e){j={error:'Respuesta no JSON'};}
  if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
  return j;
}
function mostrar(id,valor){$(id).textContent=JSON.stringify(valor,null,2);}
function error(id,e){$(id).textContent='Error: '+e.message;}
async function sesion(){try{const y=await api('/api/cliente/yo');$('sesion').textContent=`Sesión: ${y.nombre} (${y.rol})`;return true;}catch(e){$('sesion').textContent='Sin sesión de cliente';return false;}}
async function accion(id, destiny, fn){$(id).addEventListener('click',async()=>{try{mostrar(destiny,await fn());}catch(e){error(destiny,e);}});}
async function subir(){const archivo=$('archivo').files[0];if(!archivo)throw new Error('Selecciona un archivo PNG o JPEG.');
  const datos=new FormData();datos.append('archivo',archivo);
  const r=await fetch('/api/cliente/soporte/archivos',{method:'POST',credentials:'same-origin',headers:{'X-Practica-Token':token},body:datos});
  const j=await r.json();if(!r.ok)throw new Error(j.error||'No se pudo cargar');return j.archivo.id;}
$('entrar').addEventListener('click',async()=>{try{mostrar('respuesta',await api('/api/cliente/sesion','POST',{correo:$('correo').value,contraseña:$('clave').value}));await sesion();}catch(e){error('respuesta',e);}});
$('registrar').addEventListener('click',async()=>{try{mostrar('respuesta',await api('/api/cliente/registro','POST',{nombre:$('reg-nombre').value,correo:$('correo').value,contraseña:$('clave').value}));await sesion();}catch(e){error('respuesta',e);}});
$('salir').addEventListener('click',async()=>{try{mostrar('respuesta',await api('/api/cliente/salir','POST',{}));await sesion();}catch(e){error('respuesta',e);}});
accion('preguntar','respuesta',async()=>{const r=await api('/api/cliente/chat','POST',{pregunta:$('pregunta').value});$('caso-id').value=r.caso_id;return r;});
accion('consultar','disponibilidad',()=>api('/api/cliente/disponibilidad/'+encodeURIComponent($('codigo').value)));
accion('cotizar','cotizacion',async()=>{
  const lineas=[{codigo:$('cot-codigo-1').value,cantidad:Number($('cot-cantidad-1').value)}];
  if(Number($('cot-cantidad-2').value)>0)lineas.push({codigo:$('cot-codigo-2').value,cantidad:Number($('cot-cantidad-2').value)});
  const c=await api('/api/cliente/cotizaciones','POST',{lineas,destino:$('destino').value,modalidad:$('modalidad').value});
  $('cot-id').value=c.id;$('cot-version').value=c.version;return c;});
accion('aceptar','aceptacion',async()=>{const a=await api(`/api/cliente/cotizaciones/${$('cot-id').value}/aceptar`,'POST',{version:Number($('cot-version').value),confirmacion:'ACEPTO'});$('aceptacion-id').value=a.aceptacion_id;$('clave-solicitud').value='solicitud-'+Date.now();return a;});
accion('pedir','pedido',async()=>{const p=await api('/api/cliente/pedidos','POST',{aceptacion_id:$('aceptacion-id').value,clave_solicitud:$('clave-solicitud').value,cotizacion_id:$('cot-id').value});$('pedido-id').value=p.id;return p;});
accion('subir-soporte','soporte',async()=>{const id=await subir();return api(`/api/cliente/pedidos/${$('pedido-id').value}/soporte`,'POST',{archivo_id:id});});
accion('ver-envio','seguimiento',()=>api(`/api/cliente/pedidos/${$('pedido-id').value}/envio`));
accion('ver-historial','seguimiento',()=>api('/api/cliente/historial'));
accion('recomprar','recompra',()=>api('/api/cliente/recompras','POST',{pedido_id:$('pedido-id').value,lineas:[{codigo:$('producto-afectado').value,cantidad:1}],clave_intencion:'recompra-'+Date.now()}));
accion('reclamar','reclamacion',async()=>{const r=await api('/api/cliente/reclamaciones','POST',{pedido_id:$('pedido-id').value,codigo:$('producto-afectado').value,cantidad_afectada:Number($('cantidad-afectada').value),motivo:$('motivo').value,descripcion:'Producto revisado en la entrega de la práctica.'});$('reclamacion-id').value=r.id;return r;});
accion('devolver','devolucion',async()=>{const d=await api('/api/cliente/devoluciones','POST',{reclamacion_id:$('reclamacion-id').value,cantidad:Number($('cantidad-afectada').value)});$('devolucion-id').value=d.id;return d;});
accion('pedir-reembolso','reembolso',()=>api('/api/cliente/reembolsos','POST',{reclamacion_id:$('reclamacion-id').value,devolucion_id:$('devolucion-id').value,clave_intencion:'reembolso-'+Date.now()}));
accion('escalar','escalamiento',async()=>{const e=await api('/api/cliente/escalamientos','POST',{caso_id:$('caso-id').value,motivo:$('motivo-escalamiento').value});return e;});
sesion();
