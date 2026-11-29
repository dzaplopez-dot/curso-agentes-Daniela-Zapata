"""Migraciones transaccionales; nunca reemplazan la semilla ni el estado existente."""
import hashlib

CLAVE_DEMO = 'Demostracion2026!'


def hash_clave(clave, salt):
    return hashlib.pbkdf2_hmac('sha256', clave.encode(), salt.encode(), 120_000).hex()


DDL = [
'''CREATE TABLE extracciones (
 id TEXT PRIMARY KEY, archivo_id TEXT NOT NULL UNIQUE REFERENCES archivos_ingresados(id),
 original TEXT NOT NULL, modelo TEXT NOT NULL, creado_en TEXT NOT NULL,
 origen TEXT NOT NULL CHECK(origen IN ('api_real','mock_prueba')),
 prompt_sha256 TEXT NOT NULL)''',
'''CREATE TABLE propuestas (
 id TEXT PRIMARY KEY, version INTEGER NOT NULL CHECK(version>0), tipo TEXT NOT NULL,
 contenido TEXT NOT NULL, estado TEXT NOT NULL CHECK(estado IN ('borrador','pendiente','aprobada','ejecutada')),
 creado_en TEXT NOT NULL, resultado TEXT)''',
'''CREATE TABLE aprobaciones (
 id TEXT PRIMARY KEY, propuesta_id TEXT NOT NULL REFERENCES propuestas(id),
 version INTEGER NOT NULL, contenido_sha256 TEXT NOT NULL, creado_en TEXT NOT NULL,
 UNIQUE(propuesta_id,version))''',
'''CREATE TABLE comprobantes (
 id TEXT PRIMARY KEY, extraccion_id TEXT NOT NULL UNIQUE REFERENCES extracciones(id),
 revision TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'revisado',
 propuesta_id TEXT NOT NULL UNIQUE REFERENCES propuestas(id), creado_en TEXT NOT NULL)''',
'''CREATE TABLE correcciones (
 id INTEGER PRIMARY KEY, comprobante_id TEXT NOT NULL REFERENCES comprobantes(id),
 campo TEXT NOT NULL, original TEXT NOT NULL, corregido TEXT NOT NULL,
 origen TEXT NOT NULL CHECK(origen='revision_humana'), motivo TEXT NOT NULL)''',
'''CREATE TABLE operaciones (
 id TEXT PRIMARY KEY, naturaleza TEXT NOT NULL CHECK(naturaleza IN ('cobro','financiacion','gasto')),
 monto INTEGER NOT NULL CHECK(monto>0), moneda TEXT NOT NULL CHECK(moneda='COP'),
 referencias TEXT NOT NULL, estado_financiero TEXT NOT NULL DEFAULT 'no_verificado'
 CHECK(estado_financiero='no_verificado'))''',
'''CREATE TABLE soportes_operacion (
 comprobante_id TEXT PRIMARY KEY REFERENCES comprobantes(id),
 operacion_id TEXT NOT NULL REFERENCES operaciones(id))''',
'''CREATE TABLE vinculos (
 id TEXT PRIMARY KEY, operacion_id TEXT NOT NULL UNIQUE REFERENCES operaciones(id),
 venta_id TEXT NOT NULL REFERENCES ventas(id), importe INTEGER NOT NULL CHECK(importe>0),
 propuesta_id TEXT NOT NULL UNIQUE REFERENCES propuestas(id))''',
'''CREATE TABLE ejecuciones (
 clave TEXT PRIMARY KEY, propuesta_id TEXT NOT NULL UNIQUE REFERENCES propuestas(id),
 resultado TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE eventos (
 id INTEGER PRIMARY KEY, entidad_id TEXT NOT NULL, tipo TEXT NOT NULL,
 detalle TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TRIGGER extraccion_inmutable_update BEFORE UPDATE ON extracciones
 BEGIN SELECT RAISE(ABORT,'Extracción inmutable'); END''',
'''CREATE TRIGGER extraccion_inmutable_delete BEFORE DELETE ON extracciones
  BEGIN SELECT RAISE(ABORT,'Extracción inmutable'); END''',
]

M9_DDL = [
'''CREATE TABLE clientes (
 id TEXT PRIMARY KEY, nombre TEXT NOT NULL, correo TEXT NOT NULL UNIQUE,
 salt TEXT NOT NULL, hash TEXT NOT NULL, rol TEXT NOT NULL CHECK(rol IN ('cliente','operador')),
 creado_en TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1)''',
'''CREATE TABLE sesiones (
 token_hash TEXT PRIMARY KEY, cliente_id TEXT NOT NULL REFERENCES clientes(id),
 creado_en TEXT NOT NULL, ultimo_uso TEXT NOT NULL)''',
'''CREATE TABLE casos (
 id TEXT PRIMARY KEY, cliente_id TEXT NOT NULL REFERENCES clientes(id),
 motivo TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'abierto',
 version INTEGER NOT NULL DEFAULT 1, creado_en TEXT NOT NULL)''',
'''CREATE TABLE conversaciones (
 id TEXT PRIMARY KEY, cliente_id TEXT NOT NULL REFERENCES clientes(id),
 caso_id TEXT REFERENCES casos(id), creado_en TEXT NOT NULL)''',
'''CREATE TABLE mensajes_cliente (
 id INTEGER PRIMARY KEY, conversacion_id TEXT NOT NULL REFERENCES conversaciones(id),
 rol TEXT NOT NULL CHECK(rol IN ('cliente','asistente')), texto TEXT NOT NULL,
 fuentes TEXT NOT NULL DEFAULT '[]', origen TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE trazas (
 id INTEGER PRIMARY KEY, caso_id TEXT, cliente_id TEXT, actor TEXT NOT NULL,
 accion TEXT NOT NULL, resultado TEXT NOT NULL, error TEXT, ids TEXT NOT NULL DEFAULT '[]',
 origen TEXT NOT NULL, duracion_ms INTEGER NOT NULL DEFAULT 0, creado_en TEXT NOT NULL)''',
'''CREATE TABLE documentos_cliente (
 ruta TEXT PRIMARY KEY, documento_id TEXT NOT NULL, titulo TEXT NOT NULL,
 version TEXT NOT NULL, vigencia_desde TEXT NOT NULL, audiencia TEXT NOT NULL,
 hash TEXT NOT NULL, publicado_por TEXT NOT NULL)''',
'''CREATE TABLE consultas_chat (
 id INTEGER PRIMARY KEY, cliente_id TEXT NOT NULL, caso_id TEXT, pregunta TEXT NOT NULL,
 respuesta TEXT NOT NULL, fuentes TEXT NOT NULL, estado TEXT NOT NULL,
 consumo TEXT NOT NULL DEFAULT 'no disponible', origen TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE consultas_disponibilidad (
 id INTEGER PRIMARY KEY, cliente_id TEXT NOT NULL, caso_id TEXT, codigo TEXT NOT NULL,
 cantidad INTEGER, estado TEXT NOT NULL, fecha_dato TEXT, procedencia TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE cotizaciones (
  id TEXT NOT NULL, cliente_id TEXT NOT NULL REFERENCES clientes(id), caso_id TEXT,
 version INTEGER NOT NULL CHECK(version>0), estado TEXT NOT NULL CHECK(estado IN ('borrador','emitida','aceptada','vencida','editada')),
 emitida_en TEXT NOT NULL, vence_en TEXT, zona TEXT NOT NULL DEFAULT 'America/Bogota',
 destino TEXT NOT NULL, modalidad TEXT NOT NULL, forma_pago TEXT, politica_id TEXT,
 politica_version TEXT, condiciones TEXT NOT NULL, condiciones_hash TEXT NOT NULL,
 total INTEGER NOT NULL CHECK(total>=0), origen_recompra_id TEXT, creado_en TEXT NOT NULL,
 UNIQUE(id,version))''',
'''CREATE TABLE cotizacion_lineas (
 id INTEGER PRIMARY KEY, cotizacion_id TEXT NOT NULL, version INTEGER NOT NULL,
 producto_codigo TEXT NOT NULL, nombre TEXT NOT NULL, unidad TEXT, cantidad INTEGER NOT NULL CHECK(cantidad>0),
 precio_unitario INTEGER NOT NULL CHECK(precio_unitario>=0), subtotal INTEGER NOT NULL,
 FOREIGN KEY(cotizacion_id,version) REFERENCES cotizaciones(id,version))''',
'''CREATE TABLE aceptaciones (
 id TEXT PRIMARY KEY, cotizacion_id TEXT NOT NULL, version INTEGER NOT NULL,
 cliente_id TEXT NOT NULL, aceptada_en TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'vigente',
 FOREIGN KEY(cotizacion_id,version) REFERENCES cotizaciones(id,version))''',
'''CREATE TABLE pedidos (
 id TEXT PRIMARY KEY, cliente_id TEXT NOT NULL REFERENCES clientes(id),
 cotizacion_id TEXT NOT NULL, cotizacion_version INTEGER NOT NULL, aceptacion_id TEXT NOT NULL UNIQUE,
 caso_id TEXT, estado_comercial TEXT NOT NULL, estado_pago TEXT NOT NULL DEFAULT 'pendiente',
 estado_envio TEXT NOT NULL DEFAULT 'sin_envio', total INTEGER NOT NULL,
 modalidad TEXT NOT NULL, destino TEXT NOT NULL, condiciones TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 1, motivo_revision TEXT, confirmado_en TEXT,
 venta_id TEXT UNIQUE, operacion_id TEXT, creado_en TEXT NOT NULL)''',
'''CREATE TABLE pedido_lineas (
 id INTEGER PRIMARY KEY, pedido_id TEXT NOT NULL REFERENCES pedidos(id),
 producto_codigo TEXT NOT NULL, nombre TEXT NOT NULL, unidad TEXT,
 cantidad INTEGER NOT NULL CHECK(cantidad>0), precio_unitario INTEGER NOT NULL, subtotal INTEGER NOT NULL)''',
'''CREATE TABLE pedido_idempotencia (
 clave TEXT PRIMARY KEY, pedido_id TEXT NOT NULL REFERENCES pedidos(id), creado_en TEXT NOT NULL)''',
'''CREATE TABLE envios (
 pedido_id TEXT PRIMARY KEY REFERENCES pedidos(id), estado_entrega TEXT NOT NULL,
 modalidad TEXT NOT NULL, destino TEXT NOT NULL, confirmado_en TEXT,
 estimacion_desde TEXT, estimacion_hasta TEXT, actualizado_en TEXT,
 guia TEXT, transportadora TEXT)''',
'''CREATE TABLE eventos_entrega (
 id INTEGER PRIMARY KEY, pedido_id TEXT NOT NULL REFERENCES pedidos(id),
 estado TEXT NOT NULL, fecha_efectiva TEXT NOT NULL, fecha_registro TEXT NOT NULL,
 actor TEXT NOT NULL, motivo TEXT, guia TEXT, transportadora TEXT)''',
'''CREATE TABLE novedades (
 id INTEGER PRIMARY KEY, pedido_id TEXT NOT NULL REFERENCES pedidos(id),
 descripcion TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'abierta',
 actor TEXT NOT NULL, respuesta TEXT, creado_en TEXT NOT NULL)''',
'''CREATE TABLE recompras (
 id TEXT PRIMARY KEY, cliente_id TEXT NOT NULL, pedido_id_origen TEXT NOT NULL,
 clave_intencion TEXT NOT NULL UNIQUE, estado TEXT NOT NULL, cotizacion_id TEXT, creado_en TEXT NOT NULL)''',
'''CREATE TABLE recompra_lineas (
 id INTEGER PRIMARY KEY, recompra_id TEXT NOT NULL REFERENCES recompras(id),
 producto_codigo TEXT NOT NULL, cantidad INTEGER NOT NULL, precio_historico INTEGER NOT NULL,
 precio_actual INTEGER, disponibilidad TEXT, seleccionada INTEGER NOT NULL DEFAULT 1)''',
'''CREATE TABLE reclamaciones (
 id TEXT PRIMARY KEY, cliente_id TEXT NOT NULL, pedido_id TEXT, venta_id TEXT,
 producto_codigo TEXT, cantidad_afectada INTEGER NOT NULL CHECK(cantidad_afectada>0),
 motivo TEXT NOT NULL, descripcion TEXT NOT NULL, fecha_solicitud TEXT NOT NULL,
 fecha_entrega TEXT, politica_id TEXT, politica_version TEXT, estado TEXT NOT NULL,
 clasificacion TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, creado_en TEXT NOT NULL)''',
'''CREATE TABLE devoluciones (
 id TEXT PRIMARY KEY, reclamacion_id TEXT NOT NULL UNIQUE REFERENCES reclamaciones(id),
 estado TEXT NOT NULL, cantidad_solicitada INTEGER NOT NULL,
 cantidad_autorizada INTEGER NOT NULL DEFAULT 0, cantidad_recibida INTEGER NOT NULL DEFAULT 0,
 cantidad_cancelada INTEGER NOT NULL DEFAULT 0, motivo TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 1, creado_en TEXT NOT NULL)''',
'''CREATE TABLE devolucion_decisiones (
 id INTEGER PRIMARY KEY, devolucion_id TEXT NOT NULL REFERENCES devoluciones(id),
 actor TEXT NOT NULL, tipo TEXT NOT NULL, cantidad INTEGER NOT NULL, motivo TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE reembolsos (
 id TEXT PRIMARY KEY, cliente_id TEXT NOT NULL, reclamacion_id TEXT NOT NULL REFERENCES reclamaciones(id),
 devolucion_id TEXT REFERENCES devoluciones(id), producto_codigo TEXT NOT NULL,
 estado TEXT NOT NULL, monto_solicitado INTEGER NOT NULL CHECK(monto_solicitado>=0),
 monto_aprobado INTEGER NOT NULL DEFAULT 0, moneda TEXT NOT NULL DEFAULT 'COP',
 motivo TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
 clave_intencion TEXT NOT NULL UNIQUE, creado_en TEXT NOT NULL)''',
'''CREATE TABLE decisiones_reembolso (
 id INTEGER PRIMARY KEY, reembolso_id TEXT NOT NULL REFERENCES reembolsos(id),
 actor TEXT NOT NULL, accion TEXT NOT NULL, monto INTEGER NOT NULL, motivo TEXT NOT NULL,
 version INTEGER NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE remisiones (
 reembolso_id TEXT PRIMARY KEY REFERENCES reembolsos(id), responsable TEXT NOT NULL,
 referencia TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE escalamientos (
 id TEXT PRIMARY KEY, caso_id TEXT NOT NULL, cliente_id TEXT NOT NULL, motivo TEXT NOT NULL,
 estado TEXT NOT NULL DEFAULT 'pendiente_persona', hechos TEXT NOT NULL, faltantes TEXT NOT NULL,
 fuentes TEXT NOT NULL, relaciones TEXT NOT NULL, resumen TEXT, version INTEGER NOT NULL DEFAULT 1,
 creado_en TEXT NOT NULL)''',
'''CREATE TABLE asignaciones_caso (
 caso_id TEXT PRIMARY KEY, operador_id TEXT NOT NULL, estado TEXT NOT NULL, asignado_en TEXT NOT NULL)''',
'''CREATE TABLE respuestas_caso (
 id INTEGER PRIMARY KEY, caso_id TEXT NOT NULL, actor TEXT NOT NULL,
 origen TEXT NOT NULL CHECK(origen IN ('humano','agente')), texto TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE llamadas_modelo (
 id INTEGER PRIMARY KEY, caso_id TEXT, operacion TEXT NOT NULL, modelo TEXT,
 estado_llamada TEXT NOT NULL, consumo TEXT NOT NULL, tokens_entrada INTEGER,
 tokens_salida INTEGER, origen TEXT NOT NULL, creado_en TEXT NOT NULL)''',
'''CREATE TABLE pruebas_recuperacion (
 id TEXT PRIMARY KEY, caso_matriz TEXT NOT NULL, estado_antes TEXT NOT NULL,
 punto_interrupcion TEXT NOT NULL, accion_recuperacion TEXT NOT NULL, estado_despues TEXT NOT NULL,
 conteos_antes TEXT NOT NULL, conteos_despues TEXT NOT NULL, esperado TEXT NOT NULL,
 observado TEXT NOT NULL, origen TEXT NOT NULL, resultado TEXT NOT NULL, creado_en TEXT NOT NULL)''',
"ALTER TABLE archivos_ingresados ADD COLUMN cliente_id TEXT",
"ALTER TABLE archivos_ingresados ADD COLUMN pedido_id TEXT",
]


def migrar(db):
    db.execute('BEGIN IMMEDIATE')
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version > 4:
        raise RuntimeError('Base creada por una versión posterior de la aplicación.')
    if version == 1:
        for sql in DDL:
            db.execute(sql)
        db.execute('PRAGMA user_version=2')
        version=2
    if version == 2:
        db.execute("ALTER TABLE mensajes_chat ADD COLUMN origen TEXT NOT NULL DEFAULT 'determinista' CHECK(origen IN ('determinista','agente_ia'))")
        db.execute('PRAGMA user_version=3')
        version=3
    if version == 3:
        for sql in M9_DDL:
            db.execute(sql)
        for correo, nombre, rol, salt in (
            ('ana@ejemplo.local', 'Ana', 'cliente', 'demo-ana'),
            ('bruno@ejemplo.local', 'Bruno', 'cliente', 'demo-bruno'),
            ('operador@ejemplo.local', 'Operador', 'operador', 'demo-operador'),
        ):
            db.execute('INSERT OR IGNORE INTO clientes(id,nombre,correo,salt,hash,rol,creado_en) VALUES(?,?,?,?,?,?,?)',
                       ('CLI-' + salt.replace('-', ''), nombre, correo, salt, hash_clave(CLAVE_DEMO, salt), rol, '2026-11-06T00:00:00+00:00'))
        db.execute('PRAGMA user_version=4')
    db.commit()
