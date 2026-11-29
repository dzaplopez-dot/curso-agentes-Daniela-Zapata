# Informe final del Módulo 9

## Alcance

Se construyó una capa local de cliente/operador sobre la práctica heredada sin reinicializar la base: autenticación por cookie firmada, vault de lectura pública, cotizaciones versionadas, pedidos con idempotencia, soportes ligados al pedido, seguimiento, posventa, reembolsos administrativos, escalamientos, trazas e informe operativo. La mesa antigua sigue disponible solo para el operador; las rutas administrativas tradicionales quedan protegidas frente a sesiones de cliente.

La propuesta, revisión, aprobación por versión y ejecución siguen separadas. El cliente solicita; el operador decide. El inventario es solo lectura. La verificación bancaria, la transportadora y los pagos reales no se simulan como resueltos.

## Organización

- `src/migraciones.py`: esquema v4 sin pérdida; 30 tablas nuevas y columnas de propiedad en archivos heredados.
- `src/taller.py`: blueprint con todas las rutas nuevas y trazabilidad por caso.
- `src/vault.py`: publicación determinista de notas con `audiencia: cliente`; búsqueda por términos y cita con versión/hash.
- `src/app.py`: cableado, CSRF y frontera de roles para rutas heredadas.
- `templates/` y `static/`: dos interfaces separadas, `/cliente` y `/operador9`.
- `tests/`: regresiones heredadas más 13 pruebas de extremo a extremo del taller.

## Cronología registrada

| Fecha | Hito |
| --- | --- |
| 2026-11-19 | Base heredada verificada: catálogo, inventario, registros y 65 pruebas |
| 2026-11-20 | Fecha de entrega indicada en el enunciado |
| 2026-11-29 | Migración v4, taller, interfaces, pruebas y documentación ejecutados |

La ejecución terminó después de la fecha indicada; el retraso se registra aquí y no se disfraza con fechas anteriores.

## Duración y consumo

- `uv run pytest -q`: 78 pruebas en 26,51 s.
- `node --check static/cliente.js` y `node --check static/operador9.js`: correctos, sin salida.
- `python -m py_compile src/*.py tests/*.py`: correcto, sin salida.
- Demo determinista: menos de un segundo sobre base SQLite temporal.
- Consumo de modelos: 0 tokens, 0 llamadas de pago. `origen=recuperacion_determinista_sin_llamadas_de_pago` en el estado; `informe.consumo=no disponible: no se invocaron modelos de pago`.
- Orígenes usados: `mock_prueba` para extracción y recomendaciones; `manual_sin_ia` para reglas del servidor; `simulacion_falla` para interrupciones y errores de traza.

## Calidad

- Aislamiento verificado: Bruno no ve pedidos de Ana; el operador no usa `/api/cliente/yo`; las API heredadas devuelven 403 a sesiones de cliente aunque los botones estén ocultos.
- Propiedad y unicidad: un pedido por aceptación/clave, concurrencia con `BEGIN IMMEDIATE`, archivos vinculados a un solo pedido, reembolso limitado al saldo vendido.
- Recuperación: fallo antes del commit deja cero efectos; repetir con la misma clave devuelve el documento existente; reiniciar la app conserva identidad y estado.
- Separación de hechos y decisión: la extracción propone, una persona revisa y aprueba una versión, y solo después se ejecuta.
- Frontera de datos: el vault expone solo notas públicas; no se entregan `Interno/`, costos, proveedores, lotes ni ubicaciones.
- Migraciones sin pérdida: `PRAGMA user_version=4`; las ventas y soportes semilla permanecen íntegros.
- Sin secretos: no hay `.env` en el paquete, no se imprimieron claves y no se procesaron soportes en masa.

## Trazas e informe

El caso `CAS-B586091D50AA4D` reconstruye 5 pasos: consulta con fuente, cotización/aceptación, pedido/soporte, confirmación/envío y escalamiento/cierre. El informe operativo resume 26 trazas, 2 cotizaciones, 1 pedido confirmado, 1 reembolso remitido, 1 escalamiento cerrado, 2 revisiones humanas, 0 duplicados y 0 fallos registrados en la base de demostración. Los fallos inyectados se ejecutan en bases temporales y no cuentan como incidentes de la base limpia.

## Pendientes declarados

- `C03`: no se editó una nota real de Obsidian durante la corrida; el vault recalcula hash para reflejar cambios.
- `C05`: falta selector interactivo para productos ambiguos por nombre.
- `F03`: no hay herramientas de modelos de pago, por lo que el caso no aplica y no se declara aprobado.
- `F11`: las notas se tratan como contenido, pero falta una prueba explícita con instrucciones hostiles.
- Verificación bancaria, integración con transportadora, llamadas reales a modelos y prueba física en Windows.
- IA real y OCR real; cualquier ejecución futura debe conservar los nombres de modelo indicados y registrar consumo.

## Cierre

El entregable es funcional y reproducible en macOS con `uv`. La documentación distingue capacidades ejecutadas, simulaciones y pendientes. No se publicó ni desplegó nada.
