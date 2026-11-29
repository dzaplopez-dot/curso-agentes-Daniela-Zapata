# Base verificada del Módulo 9

Fecha de verificación: 29 de noviembre de 2026. Ruta: `/Users/carcila/Modulo9`. Sistema observado: macOS, Python 3.14.7, uv. No se ejecutó Windows.

## Procedencia y estado inicial

- Repositorio local en `main`, sin cambios al iniciar, commit `be3f5ce`, sincronizado con `origin/main`.
- `BASE.json` conserva la procedencia heredada `096d8fe37259a4c5d363c6eb666dc2976e6d0bc9`.
- `uv sync --locked` ya estaba disponible; no fue necesario reinstalar.
- `uv run pytest -q`: 65 pruebas aprobadas antes de cualquier cambio.
- Catálogo: 1.250 productos; FER-0001 a 121300 COP. Inventario: 827 filas. Proveedores: 75 sin datos de contacto. Ventas semilla: 8.
- Llaves foráneas e integridad SQLite correctas. Doce soportes autorizados con hashes conservados.
- Sin `backend/.env` ni claves expuestas. No se leyeron credenciales ni se hicieron llamadas pagadas.
- `OPENAI_OCR_MODEL=gpt-5.6-luna` y `OPENAI_CHAT_MODEL=gpt-5.6-luna` conservados; prompt `prompts/extractor-v1.txt` intacto.
- `uv run python -m src.app` en `127.0.0.1:8009` sirvió portada, mesa y construcción; puerto libre al verificar.

## Migración aplicada

La ampliación usa `src/migraciones.py` y eleva `PRAGMA user_version` de 3 a 4 sin reinicializar la práctica. Agrega tablas de clientes, sesiones, casos, conversaciones, trazas, documentos publicados, consultas, cotizaciones versionadas, aceptaciones, pedidos, entregas, novedades, recompras, reclamaciones, devoluciones, reembolsos, remisiones, escalamientos y registro de llamadas de modelo. `archivos_ingresados` incorpora `cliente_id` y `pedido_id` mediante `ALTER TABLE`, sin borrar filas heredadas.

Cuentas ficticias creadas por la migración: `ana@ejemplo.local`, `bruno@ejemplo.local` y `operador@ejemplo.local`. La contraseña de demostración está definida como `CLAVE_DEMO` en código; no es una credencial privada ni se copió a ningún registro de salida.

## Frontera antes y después

Antes: las API heredadas eran locales para un operador sin autenticación multiusuario; las rutas nuevas devolvían 501. Después: una sesión de cliente no puede usar `/mesa`, `/api/ventas`, `/api/archivos`, `/archivos/`, `/api/registros`, `/api/chat`, `/api/agente`, `/api/extracciones/`, `/api/comprobantes`, `/api/propuestas` ni `/api/configuracion`. La carga de soporte del cliente usa una ruta propia con validación y propietario. El operador conserva la mesa heredada y entra por `/api/cliente/sesion`.

## Resultado de la base

La base inicial quedó documentada y reproducible. Las capacidades nuevas no se consideran aprobadas por esta verificación: se registran en `AVANCE.md`, `MATRIZ-EJECUTADA.md` y `INFORME.md`.
