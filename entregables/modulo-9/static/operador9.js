const token=document.querySelector('meta[name="practica-token"]').content;
const $=id=>document.getElementById(id);
async function api(ruta,metodo='GET',datos){
  const opciones={method:metodo,credentials:'same-origin',headers:{'X-Practica-Token':token}};
  if(datos!==undefined){opciones.headers['Content-Type']='application/json';opciones.body=JSON.stringify(datos);}
  const r=await fetch(ruta,opciones);let j;try{j=await r.json();}catch(e){j={error:'Respuesta no JSON'};}
  if(!r.ok)throw new Error(j.error||('HTTP '+r.status));return j;
}
function mostrar(id,v){$(id).textContent=JSON.stringify(v,null,2);}
function error(id,e){$(id).textContent='Error: '+e.message;}
function accion(id,dest,fn){$(id).addEventListener('click',async()=>{try{mostrar(dest,await fn());}catch(e){error(dest,e);}});}
accion('listar','casos',()=>api('/api/operador/casos'));
function caso(){return $('caso-id').value;}
accion('tomar','accion-caso',()=>api(`/api/operador/casos/${caso()}/tomar`,'POST',{}));
accion('responder','accion-caso',()=>api(`/api/operador/casos/${caso()}/responder`,'POST',{texto:$('respuesta-texto').value}));
accion('cerrar','accion-caso',()=>api(`/api/operador/casos/${caso()}/cerrar`,'POST',{}));
accion('trazas','traza',()=>api(`/api/operador/trazas/${caso()}`));
accion('informe','traza',()=>api('/api/operador/informe'));
accion('propuesta','propuesta-salida',async()=>{const p=await api(`/api/operador/pedidos/${$('pedido-id').value}/propuesta`,'POST',{comprobante_id:$('comprobante-id').value});$('propuesta-id').value=p.id;$('confirmacion').dataset.version=p.version;return p;});
const version=()=>Number($('confirmacion').dataset.version||1);
accion('aprobar','operacion',()=>api(`/api/propuestas/${$('propuesta-id').value}/aprobar`,'POST',{version:version(),confirmacion:$('confirmacion').value}));
accion('ejecutar','operacion',()=>api('/api/propuestas/ejecutar','POST',{id:$('propuesta-id').value,version:version()}));
accion('confirmar-pedido','operacion',()=>api(`/api/operador/pedidos/${$('pedido-id').value}/confirmar`,'POST',{propuesta_id:$('propuesta-id').value,confirmacion:$('confirmacion').value}));
accion('actualizar-entrega','entrega',()=>api(`/api/operador/pedidos/${$('pedido-id').value}/envio`,'POST',{estado:$('estado-entrega').value,fecha_efectiva:$('fecha-efectiva').value||undefined,motivo:$('motivo-entrega').value||undefined}));
accion('autorizar-dev','posventa',()=>api(`/api/operador/devoluciones/${$('devolucion-id').value}/autorizar`,'POST',{cantidad:Number($('cantidad').value),motivo:$('motivo-posventa').value}));
accion('recibir-dev','posventa',()=>api(`/api/operador/devoluciones/${$('devolucion-id').value}/recibir`,'POST',{cantidad:Number($('cantidad').value),motivo:$('motivo-posventa').value}));
accion('aprobar-rem','reembolso',()=>api(`/api/operador/reembolsos/${$('reembolso-id').value}/aprobar`,'POST',{monto:Number($('monto').value),motivo:$('motivo-posventa').value}));
accion('remitir-rem','reembolso',()=>api(`/api/operador/reembolsos/${$('reembolso-id').value}/remitir`,'POST',{responsable:'Operador de práctica',referencia:$('referencia').value,motivo:$('motivo-posventa').value}));
accion('revocar-rem','reembolso',()=>api(`/api/operador/reembolsos/${$('reembolso-id').value}/revocar`,'POST',{motivo:$('motivo-posventa').value}));
api('/api/operador/informe').then(()=>{$('sesion').textContent='Sesión: operador';}).catch(()=>{$('sesion').textContent='Inicia sesión como operador en el área del cliente.';});
