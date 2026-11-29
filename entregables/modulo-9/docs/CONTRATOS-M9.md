# Contratos de extensión del módulo 9

## Estado implementado

`src/modulo9.py` mantiene `/construccion` y `/api/modulo-9/estado`; `RUTAS_PENDIENTES=[]` y las 15 etapas se declaran `implementado`. Esa declaración significa código construido, no aprobación de IA real. Los stubs 501 quedaron sustituidos por rutas en `src/taller.py`.

La sesión usa la cookie firmada `m9_sesion`. El servidor asigna `cliente_id`, rol y propiedad; `requerir` valida rol en cada ruta. Las escrituras heredadas conservan `X-Practica-Token`. Una sesión de cliente recibe 403 en `/mesa`, `/api/ventas`, `/api/archivos`, `/archivos/`, `/api/registros`, `/api/chat`, `/api/agente`, `/api/extracciones/`, `/api/comprobantes`, `/api/propuestas` y `/api/configuracion`. Una sesión de operador usa `/api/operador/informe`; `/api/cliente/yo` no es su endpoint de identidad.

## Disponible

Público y heredado:

- GET `/`, `/mesa`, `/construccion`, `/api/modulo-9/estado`.
- GET `/materiales/taller`, `/materiales/politicas`, `/materiales/casos`: lista fija, sin rutas arbitrarias.

Autenticación y cliente:

- POST `/api/cliente/registro`, `/api/cliente/sesion`, `/api/cliente/salir`.
- GET `/api/cliente/yo`; POST `/api/cliente/chat`; GET `/api/cliente/disponibilidad/<codigo>`.
- POST `/api/cliente/cotizaciones`, `/api/cliente/cotizaciones/<id>` para editar, `/api/cliente/cotizaciones/<id>/aceptar`.
- POST `/api/cliente/pedidos` con `clave_intencion` para idempotencia; GET `/api/cliente/pedidos/<id>`; POST `/api/cliente/pedidos/<id>/soporte` y `/api/cliente/pedidos/<id>/novedades`.
- POST `/api/cliente/soporte/archivos`: PNG/JPEG hasta 8 MiB, verificación de imagen, SHA-256 y propiedad.
- GET `/api/cliente/pedidos/<id>/envio`, `/api/cliente/historial`, `/api/cliente/devoluciones/<id>` y `/api/cliente/reembolsos/<id>`.
- POST `/api/cliente/recompras`, `/api/cliente/reclamaciones`, `/api/cliente/devoluciones`, `/api/cliente/reembolsos`, `/api/cliente/escalamientos`.
- GET `/api/cliente/casos/<id>`.

Operador:

- GET `/operador9`, `/api/operador/informe`, `/api/operador/casos`, `/api/operador/trazas/<caso>`.
- POST `/api/operador/pedidos/<id>/propuesta`, `/api/operador/pedidos/<id>/confirmar`, `/api/operador/pedidos/<id>/envio`.
- POST `/api/operador/devoluciones/<id>/autorizar` y `/api/operador/devoluciones/<id>/recibir`.
- POST `/api/operador/reembolsos/<id>/<accion>` con `accion` en `aprobar`, `rechazar` o `remitir`.
- POST `/api/operador/casos/<id>/<accion>` con `accion` en `tomar`, `responder` o `cerrar`.

## Reglas de contrato

El servidor determina identidad y propiedad. El vault aporta políticas; catálogo e inventario datos comerciales; SQLite operaciones. La recuperación del chat es determinista y sin llamadas de pago. El modelo heredado prepara y recomienda; el operador decide. Revisión, versión, aprobación y ejecución permanecen separadas. El inventario es solo lectura. El reembolso termina remitido a pago externo y el banco permanece `no_verificado`.

Las entidades nuevas tienen ID, versión cuando aplica, propietario y fechas. Caso, cotización, aceptación, pedido, propuesta, venta, envío, devolución, reembolso y escalamiento quedan relacionados. Los reintentos usan claves de intención; los efectos compuestos se ejecutan en transacción; los conflictos de precio, cantidad, saldo o versión devuelven 409/400 sin escribir.

Los pendientes de contrato son `C03`, `C05`, `F03` y `F11` parcial, detallados en `docs/modulo-9/MATRIZ-EJECUTADA.md`. No se declaran resueltos por pasar regresiones heredadas.

## Vault completo y audiencias

conocimiento/la-esquina/ incluye 2.191 notas. Catalogo/ tiene 1.250 productos y cinco índices de categoría. Las políticas manuales de raíz, Atencion/ y Guias/ describen el escenario. Interno/ contiene referencias de proveedores, costos, lotes y ubicaciones; su audiencia es interno. Inicio.md también es interno porque enlaza esos materiales.

El manifiesto identifica ruta, audiencia y hash. Los metadatos sirven para filtrar, pero no sustituyen permisos en servidor. Una búsqueda del cliente no devuelve notas internas ni sigue un enlace sin revalidar audiencia. Los importes y cantidades documentales no sustituyen una consulta operacional vigente. No hay sincronización automática del vault ni exportación de historiales privados.
