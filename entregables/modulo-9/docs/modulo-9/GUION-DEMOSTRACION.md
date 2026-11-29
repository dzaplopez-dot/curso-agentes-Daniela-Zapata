# Guion de demostración

Duración estimada: 6–8 minutos. No requiere Internet, claves ni servicios externos. Usa el puerto `8009`.

## Preparación

1. `cd /Users/carcila/Modulo9 && uv run python -m src.app`.
2. Abrir `/cliente` en el navegador. En el mismo navegador se puede alternar entre `/cliente` y `/operador9`, cerrando sesión entre cambios de rol.
3. La base de la práctica queda limpia: no ejecutar el demo sobre una base con datos personales. Para repetir, usar una copia temporal o reiniciar desde el ZIP limpio.

## Recorrido cliente

1. Iniciar sesión con `ana@ejemplo.local` y `Demostracion2026!`. Mostrar `/api/cliente/yo`: rol `cliente`, nombre `Ana`.
2. En el chat preguntar `¿cuánto dura una cotización?`. Mostrar respuesta con `FAQ-01`, versión y hash. Preguntar `zzqqxxwwvv`; mostrar `sin_evidencia` y que no se inventó respuesta.
3. Consultar `FER-0001`: disponible, `121300`, sin escritura de inventario.
4. Cotizar `FER-0001 x1` y `FER-0222 x1`, entregar en `Zona A` con modalidad `domicilio`: total `148000`, `COT-1985F923E8B94B` v1. Editar cantidad y mostrar v2; volver a v1 para demostrar rechazo de versión no vigente.
5. Aceptar la cotización vigente: `ACE-E13FB3C8433741`. Crear el pedido dos veces con la misma clave: primera crea `PED-BB7871D9A68644`, segunda devuelve el mismo ID.
6. Subir `soportes/comprobante_001.png` desde la pantalla del cliente y mostrar que el archivo queda ligado al pedido y a la cuenta de Ana.
7. Cerrar sesión, entrar con `bruno@ejemplo.local` e intentar `/api/cliente/pedidos/PED-BB7871D9A68644/envio`: 404. Intentar `/mesa`: 403.

## Recorrido operador

1. Entrar con `operador@ejemplo.local` en `/cliente` y abrir `/operador9`. Mostrar `/api/operador/informe`: 15 etapas implementadas, `origen=manual_sin_ia`, 26 trazas y pendientes visibles.
2. En `/operador9` revisar el caso `CAS-B586091D50AA4D`: 5 pasos de traza.
3. Procesar el comprobante en `/mesa`: extraer con `mock_prueba`, corregir si hace falta, aprobar la propuesta por versión y ejecutar. Mostrar `CMP-0a91c39acfeb4ce5` y `PROP-008d968b145743e7`.
4. Confirmar el pedido introduciendo `REVISADO`: venta `V-4ae802c249434556`, operación `OP-d32f580e0ff1468c`, pago `registrado_no_verificado`.
5. Registrar envío `en_preparación → despachado → entregado`. Mostrar código `200` y que no se mueve stock.
6. Como Ana, consultar historial y recomprar el pedido: `REC-66D9166A21194F` con comparación de precio histórico. Repetir la misma clave de intención: mismo ID.
7. Solicitar reclamación por daño: `REC-6D25278444374B`; devolución `DEV-891242241DDF4A`; autorizar y recibir por separado; pedir reembolso `REMB-EC804387E98247`. Mostrar texto de remisión a pago externo: no se transfiere dinero.
8. Escalar el caso desde el chat: `ESC-10B60FBEF88F44`. Como operador, tomar, responder y cerrar; como Ana, consultar la respuesta humana.
9. Repetir `/api/operador/informe`: reembolso remitido, escalamiento cerrado, 0 duplicados, `consumo=no disponible: no se invocaron modelos de pago`.

## Cierre y límites

- Mostrar `docs/modulo-9/MATRIZ-EJECUTADA.md`: pendientes `C03`, `C05`, `F03` y `F11` parcial.
- Decir explícitamente: no se usaron modelos de pago, no se verificó un banco, no se integró transportadora, no se probó en Windows.
- Para regenerar evidencias sin navegador: `uv run python /var/folders/3j/fbw071rj5_z4hdfr7tns07xw0000gn/T/opencode/demo_m9.py` (script temporal fuera del ZIP; el paquete usa las mismas APIs).
