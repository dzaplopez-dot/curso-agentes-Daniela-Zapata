"""Capacidades del taller del módulo 9, construidas sobre la base heredada."""
import hashlib
import io
import json
import os
import re
import secrets
import tempfile
import time
import warnings
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, abort, current_app, jsonify, make_response, render_template, request
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

from . import ejercicios, vault
from .db import ROOT, conectar
from .migraciones import hash_clave

bp = Blueprint('taller', __name__)
COOKIE = 'm9_sesion'
MAX_BYTES = 8 * 1024 * 1024
INTENTOS = {}
ZONAS = ('Zona A', 'recogida')
TRANSICIONES = {
    'recogida': ['listo_para_recoger', 'retirado'],
    'domicilio': ['en_preparacion', 'despachado', 'entregado'],
}


class ErrorTaller(Exception):
    def __init__(self, mensaje, status=400):
        super().__init__(mensaje)
        self.status = status


@bp.errorhandler(ErrorTaller)
def error_taller(e):
    return jsonify(error=str(e)), e.status


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def nuevo(prefijo):
    return prefijo + '-' + uuid4().hex[:14].upper()


def serializar(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True, allow_nan=False)


def cuerpo():
    valor = request.get_json(silent=True)
    if not isinstance(valor, dict):
        abort(400, description='Se esperaba un objeto JSON.')
    return valor


def texto(valor, nombre, minimo=1, maximo=1000):
    if not isinstance(valor, str) or not minimo <= len(valor.strip()) <= maximo:
        raise ErrorTaller(f'{nombre} debe tener entre {minimo} y {maximo} caracteres.')
    return valor.strip()


def entero(valor, nombre, minimo=1, maximo=1_000_000_000):
    if type(valor) is not int or not minimo <= valor <= maximo:
        raise ErrorTaller(f'{nombre} debe ser un entero entre {minimo} y {maximo}.')
    return valor


def consultar(db, sql, parametros=()):
    fila = db.execute(sql, parametros).fetchone()
    return dict(fila) if fila else None


def trazar(db, caso_id, cliente_id, actor, accion, resultado, error=None, ids=None,
           origen='manual_sin_ia', inicio=None, duracion=None):
    db.execute('''INSERT INTO trazas(caso_id,cliente_id,actor,accion,resultado,error,ids,origen,duracion_ms,creado_en)
        VALUES(?,?,?,?,?,?,?,?,?,?)''',
        (caso_id, cliente_id, actor, accion, resultado, error, serializar(ids or []), origen,
         duracion if duracion is not None else int((time.monotonic() - (inicio or time.monotonic())) * 1000), ahora()))


def caso_de(db, cliente_id, motivo):
    existe = consultar(db, 'SELECT * FROM casos WHERE cliente_id=? AND motivo=? ORDER BY creado_en DESC LIMIT 1', (cliente_id, motivo))
    if existe:
        return existe['id']
    ident = nuevo('CAS')
    db.execute('INSERT INTO casos(id,cliente_id,motivo,creado_en) VALUES(?,?,?,?)', (ident, cliente_id, motivo[:150], ahora()))
    return ident


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def leer_sesion(db):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    fila = consultar(db, '''SELECT c.*,s.token_hash FROM sesiones s JOIN clientes c ON c.id=s.cliente_id
        WHERE s.token_hash=?''', (token_hash(token),))
    if not fila:
        return None
    return fila


def requerir(db, roles=('cliente',)):
    cliente = leer_sesion(db)
    if not cliente:
        abort(401, description='Inicia sesión para continuar.')
    if cliente['rol'] not in roles:
        abort(403, description='Esta operación requiere otro perfil.')
    return cliente


def cliente_activo(app, req):
    token = req.cookies.get(COOKIE)
    if not token:
        return False
    try:
        with conectar(app.config['DB_PATH']) as db:
            return consultar(db, '''SELECT 1 FROM sesiones s JOIN clientes c ON c.id=s.cliente_id
                WHERE s.token_hash=? AND c.rol='cliente' ''', (token_hash(token),)) is not None
    except Exception:
        return False


RUTAS_PRIVADAS = ('/mesa', '/api/ventas', '/api/archivos', '/archivos/', '/api/registros',
                  '/api/chat', '/api/agente', '/api/extracciones/', '/api/comprobantes',
                  '/api/propuestas', '/api/configuracion')


def es_ruta_heredada(path):
    if path.startswith(('/api/cliente/', '/api/operador/', '/api/modulo-9/')):
        return False
    return path.startswith(RUTAS_PRIVADAS)


def iniciar_sesion(respuesta, db, cliente_id):
    token = secrets.token_urlsafe(32)
    db.execute('INSERT INTO sesiones(token_hash,cliente_id,creado_en,ultimo_uso) VALUES(?,?,?,?)',
               (token_hash(token), cliente_id, ahora(), ahora()))
    respuesta.set_cookie(COOKIE, token, httponly=True, samesite='Lax', max_age=8 * 3600, path='/')
    return respuesta


@bp.post('/api/cliente/soporte/archivos')
def subir_soporte_cliente():
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        adjunto = request.files.get('archivo')
        if not adjunto:
            raise ErrorTaller('Selecciona un archivo PNG o JPEG.')
        extension = Path(adjunto.filename or '').suffix.lower()
        if extension not in ('.png', '.jpg', '.jpeg'):
            raise ErrorTaller('Solo se admiten PNG y JPEG.')
        contenido = adjunto.read(MAX_BYTES + 1)
        if len(contenido) > MAX_BYTES:
            abort(413)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error', Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(contenido)) as img:
                    formato = img.format
                    if formato not in ('PNG', 'JPEG') or img.width * img.height > 24_000_000:
                        raise ValueError()
                    img.verify()
                with Image.open(io.BytesIO(contenido)) as img:
                    img.load()
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError,
                Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise ErrorTaller('La imagen está dañada o no es un PNG/JPEG válido.') from None
        if (formato == 'PNG') != (extension == '.png'):
            raise ErrorTaller('La extensión no coincide con el contenido de la imagen.')
        digest = hashlib.sha256(contenido).hexdigest()
        nombre = digest + ('.png' if formato == 'PNG' else '.jpg')
        uploads = Path(current_app.config['UPLOAD_DIR'])
        db.execute('BEGIN IMMEDIATE')
        existente = consultar(db, 'SELECT * FROM archivos_ingresados WHERE sha256=?', (digest,))
        if existente:
            if not (uploads / nombre).exists():
                abort(409, description='Falta el original en disco; no se puede reutilizar.')
            if existente['cliente_id'] and existente['cliente_id'] != cliente['id']:
                raise ErrorTaller('Ese archivo ya pertenece a otra cuenta.', 409)
            if existente['pedido_id']:
                raise ErrorTaller('Ese archivo ya está vinculado a un pedido.', 409)
            db.execute('UPDATE archivos_ingresados SET cliente_id=? WHERE id=?', (cliente['id'], existente['id']))
            existente['cliente_id'] = cliente['id']
            return jsonify(archivo=existente, duplicado=True), 200
        fd, temporal = tempfile.mkstemp(dir=uploads, suffix='.part')
        destino = uploads / nombre
        try:
            with os.fdopen(fd, 'wb') as manejador:
                manejador.write(contenido)
                manejador.flush()
                os.fsync(manejador.fileno())
            os.replace(temporal, destino)
            archivo = {'id': 'ARC-' + uuid4().hex[:12], 'sha256': digest,
                       'nombre_original': (secure_filename(adjunto.filename) or 'soporte' + extension)[:150],
                       'nombre_guardado': nombre,
                       'mime': 'image/png' if formato == 'PNG' else 'image/jpeg',
                       'bytes': len(contenido), 'cargado_en': ahora(),
                       'estado': 'pendiente_reconocimiento', 'cliente_id': cliente['id'], 'pedido_id': None}
            db.execute('''INSERT INTO archivos_ingresados(id,sha256,nombre_original,nombre_guardado,mime,bytes,
                cargado_en,estado,cliente_id,pedido_id) VALUES(:id,:sha256,:nombre_original,:nombre_guardado,
                :mime,:bytes,:cargado_en,:estado,:cliente_id,:pedido_id)''', archivo)
            db.commit()
        except Exception:
            db.rollback()
            destino.unlink(missing_ok=True)
            raise
        finally:
            Path(temporal).unlink(missing_ok=True)
        trazar(db, None, cliente['id'], 'cliente', 'soporte_cargado', 'pendiente_reconocimiento', ids=[archivo['id']])
        return jsonify(archivo=archivo, duplicado=False), 201


@bp.post('/api/cliente/registro')
def registro():
    datos = cuerpo()
    nombre = texto(datos.get('nombre'), 'El nombre', 2, 80)
    correo = texto(datos.get('correo'), 'El correo', 6, 150).lower()
    clave = datos.get('contraseña')
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', correo):
        raise ErrorTaller('Escribe un correo válido.')
    if not isinstance(clave, str) or not 10 <= len(clave) <= 200:
        raise ErrorTaller('La contraseña debe tener entre 10 y 200 caracteres.')
    salt = secrets.token_hex(12)
    ident = nuevo('CLI')
    with conectar(current_app.config['DB_PATH']) as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM clientes WHERE correo=?', (correo,)).fetchone():
            raise ErrorTaller('Ese correo ya tiene una cuenta.', 409)
        db.execute('INSERT INTO clientes(id,nombre,correo,salt,hash,rol,creado_en) VALUES(?,?,?,?,?,?,?)',
                   (ident, nombre, correo, salt, hash_clave(clave, salt), 'cliente', ahora()))
        trazar(db, None, ident, 'cliente', 'registro', 'cuenta_creada', ids=[ident])
        respuesta = make_response(jsonify(cliente_id=ident, rol='cliente'), 201)
        return iniciar_sesion(respuesta, db, ident)


@bp.post('/api/cliente/sesion')
def sesion():
    datos = cuerpo()
    correo = texto(datos.get('correo'), 'El correo', 6, 150).lower()
    clave = datos.get('contraseña')
    if not isinstance(clave, str):
        raise ErrorTaller('Escribe tu contraseña.')
    with conectar(current_app.config['DB_PATH']) as db:
        clave_intentos = INTENTOS.get(correo, (0, 0))
        if clave_intentos[0] >= 5 and time.monotonic() - clave_intentos[1] < 300:
            raise ErrorTaller('Demasiados intentos. Espera unos minutos.', 429)
        fila = consultar(db, 'SELECT * FROM clientes WHERE correo=?', (correo,))
        if not fila or not secrets.compare_digest(hash_clave(clave, fila['salt']), fila['hash']):
            INTENTOS[correo] = (clave_intentos[0] + 1, clave_intentos[1] or time.monotonic())
            raise ErrorTaller('Correo o contraseña incorrectos.', 401)
        INTENTOS.pop(correo, None)
        trazar(db, None, fila['id'], fila['rol'], 'inicio_sesion', 'autenticado', ids=[fila['id']])
        respuesta = make_response(jsonify(cliente_id=fila['id'], rol=fila['rol'], nombre=fila['nombre']))
        return iniciar_sesion(respuesta, db, fila['id'])


@bp.post('/api/cliente/salir')
def salir():
    with conectar(current_app.config['DB_PATH']) as db:
        token = request.cookies.get(COOKIE)
        if token:
            db.execute('DELETE FROM sesiones WHERE token_hash=?', (token_hash(token),))
    respuesta = make_response(jsonify(sesion=False))
    respuesta.delete_cookie(COOKIE, path='/')
    return respuesta


@bp.get('/api/cliente/yo')
def yo():
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
    return jsonify(cliente_id=cliente['id'], nombre=cliente['nombre'], rol=cliente['rol'], correo=cliente['correo'])


@bp.post('/api/cliente/chat')
def chat_cliente():
    inicio = time.monotonic()
    datos = cuerpo()
    pregunta = texto(datos.get('pregunta'), 'La pregunta', 3, 1000)
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        caso_id = datos.get('caso_id') or caso_de(db, cliente['id'], 'Consulta de política')
        caso = consultar(db, 'SELECT * FROM casos WHERE id=? AND cliente_id=?', (caso_id, cliente['id']))
        if not caso:
            abort(403, description='Ese caso no pertenece a tu cuenta.')
        conversacion = consultar(db, 'SELECT * FROM conversaciones WHERE cliente_id=? ORDER BY creado_en DESC LIMIT 1', (cliente['id'],))
        if not conversacion:
            ident = nuevo('CONV')
            db.execute('INSERT INTO conversaciones(id,cliente_id,caso_id,creado_en) VALUES(?,?,?,?)',
                       (ident, cliente['id'], caso_id, ahora()))
            conversacion = {'id': ident}
        try:
            fuentes = vault.buscar(db, pregunta)
            estado = 'con_evidencia'
        except vault.SinEvidencia as exc:
            fuentes = []
            estado = 'sin_evidencia'
            error = str(exc)
        else:
            error = None
        respuesta = vault.redactar(pregunta, fuentes)
        db.executemany('''INSERT INTO mensajes_cliente(conversacion_id,rol,texto,fuentes,origen,creado_en)
            VALUES(?,?,?,?,?,?)''', [
            (conversacion['id'], 'cliente', pregunta, '[]', 'manual_sin_ia', ahora()),
            (conversacion['id'], 'asistente', respuesta, serializar(fuentes), 'manual_sin_ia', ahora()),
        ])
        db.execute('''INSERT INTO consultas_chat(cliente_id,caso_id,pregunta,respuesta,fuentes,estado,consumo,origen,creado_en)
            VALUES(?,?,?,?,?,?,?,?,?)''',
            (cliente['id'], caso_id, pregunta, respuesta, serializar(fuentes), estado, 'no disponible', 'manual_sin_ia', ahora()))
        db.execute('''INSERT INTO llamadas_modelo(caso_id,operacion,modelo,estado_llamada,consumo,origen,creado_en)
            VALUES(?,?,?,?,?,?,?)''', (caso_id, 'recuperacion_vault', None, 'no_invocada', 'no disponible', 'manual_sin_ia', ahora()))
        trazar(db, caso_id, cliente['id'], 'cliente', 'chat_con_fuentes', estado, error,
               [f['documento_id'] for f in fuentes], inicio=inicio)
        return jsonify(respuesta=respuesta, fuentes=fuentes, estado=estado, caso_id=caso_id,
                       consumo='no disponible', origen='manual_sin_ia')


@bp.get('/api/cliente/disponibilidad/<codigo>')
def disponibilidad(codigo):
    inicio = time.monotonic()
    if not re.fullmatch(r'[A-Z]{3}-\d{4}', codigo):
        raise ErrorTaller('Código de producto no válido.')
    cantidad = request.args.get('cantidad')
    cantidad = entero(int(cantidad), 'La cantidad') if cantidad and cantidad.isdigit() else None
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        producto = consultar(db, 'SELECT codigo,nombre,unidad,precio_venta FROM productos WHERE codigo=?', (codigo,))
        if not producto:
            abort(404, description='No existe ese producto en el catálogo.')
        filas = [dict(r) for r in db.execute('SELECT stock,fecha_vencimiento,ultima_actualizacion FROM inventario WHERE producto_codigo=?', (codigo,))]
        hoy = date.today().isoformat()
        vigentes = [f for f in filas if f['stock'] > 0 and (not f['fecha_vencimiento'] or f['fecha_vencimiento'] > hoy)]
        total = sum(f['stock'] for f in vigentes)
        if not filas:
            estado = 'desconocido'
        elif total > 0:
            estado = 'positivo'
        else:
            estado = 'agotado'
        fecha = max((f['ultima_actualizacion'] for f in filas if f['ultima_actualizacion']), default=None)
        caso = caso_de(db, cliente['id'], 'Consulta de disponibilidad')
        db.execute('''INSERT INTO consultas_disponibilidad(cliente_id,caso_id,codigo,cantidad,estado,fecha_dato,procedencia,creado_en)
            VALUES(?,?,?,?,?,?,?,?)''', (cliente['id'], caso, codigo, cantidad, estado, fecha, 'inventario_histórico_solo_lectura', ahora()))
        trazar(db, caso, cliente['id'], 'cliente', 'disponibilidad', estado, ids=[codigo], inicio=inicio)
        resultado = dict(producto)
        resultado.update(estado=estado, cantidad_disponible=total if filas else None,
                         fecha_dato=fecha, unidad=producto['unidad'],
                         observacion='Disponibilidad histórica; requiere confirmación comercial. No se reservan existencias.')
        return jsonify(resultado)


def validar_lineas(db, lineas):
    if not isinstance(lineas, list) or not 1 <= len(lineas) <= 50:
        raise ErrorTaller('Envía entre 1 y 50 líneas.')
    normalizadas, vistos = [], set()
    for linea in lineas:
        if not isinstance(linea, dict):
            raise ErrorTaller('Línea no válida.')
        codigo = texto(linea.get('codigo'), 'El código', 4, 30)
        if codigo in vistos:
            raise ErrorTaller('Los códigos no se repiten; ajusta la cantidad.')
        cantidad = entero(linea.get('cantidad'), 'La cantidad', 1, 1000)
        producto = consultar(db, 'SELECT codigo,nombre,unidad,precio_venta FROM productos WHERE codigo=?', (codigo,))
        if not producto:
            raise ErrorTaller(f'No existe el producto {codigo}.')
        vistos.add(codigo)
        producto['cantidad'] = cantidad
        producto['subtotal'] = cantidad * producto['precio_venta']
        normalizadas.append(producto)
    return normalizadas


def condiciones_de(db, destino, modalidad, inicio):
    try:
        politica = vault.politica(db, 'POL-COTIZACIONES')
    except vault.SinEvidencia:
        politica = None
    if modalidad not in ('recogida', 'domicilio'):
        raise ErrorTaller('La modalidad debe ser recogida o domicilio.')
    destino = texto(destino, 'El destino', 2, 80)
    plazo = None
    if modalidad == 'recogida':
        plazo = 'Siguiente día hábil desde la confirmación comercial.'
    elif destino == 'Zona A':
        plazo = 'Entre el segundo y el tercer día hábil desde la confirmación comercial.'
    return {
        'politica_id': politica['documento_id'] if politica else 'no disponible',
        'politica_version': politica['version'] if politica else 'no disponible',
        'vigencia_dias': 7,
        'evento_inicio': 'confirmación comercial registrada por el operador',
        'zona_horaria': 'America/Bogota',
        'impuestos': 'Incluido en precio final; desglose no disponible en esta práctica.',
        'descuentos': 0,
        'transporte': 0,
        'plazo_entrega': plazo,
        'destino': destino,
        'modalidad': modalidad,
        'emitida_en': inicio,
    }, plazo is not None


def emitir(db, cliente, lineas, destino, modalidad, forma_pago, caso_id=None,
           id=None, version=None, origen_recompra_id=None, ahora_str=None):
    inicio = ahora_str or ahora()
    condiciones, completo = condiciones_de(db, destino, modalidad, inicio)
    total = sum(linea['subtotal'] for linea in lineas)
    estado = 'emitida' if completo else 'borrador'
    vence = (datetime.fromisoformat(inicio) + timedelta(days=7)).isoformat(timespec='seconds') if completo else None
    if id:
        anterior = consultar(db, 'SELECT * FROM cotizaciones WHERE id=? AND version=?', (id, version))
        if not anterior or anterior['cliente_id'] != cliente['id']:
            abort(404, description='No existe esa versión de la cotización.')
        if anterior['estado'] == 'aceptada':
            raise ErrorTaller('Una cotización aceptada no se edita; emite una nueva.', 409)
        version += 1
        db.execute("UPDATE cotizaciones SET estado='editada' WHERE id=? AND version=?", (id, version - 1))
    else:
        id, version = nuevo('COT'), 1
    db.execute('''INSERT INTO cotizaciones(id,cliente_id,caso_id,version,estado,emitida_en,vence_en,zona,destino,modalidad,
        forma_pago,politica_id,politica_version,condiciones,condiciones_hash,total,origen_recompra_id,creado_en)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
        (id, cliente['id'], caso_id, version, estado, inicio, vence, 'America/Bogota', destino, modalidad,
         forma_pago, condiciones['politica_id'], condiciones['politica_version'], serializar(condiciones),
         hashlib.sha256(serializar(condiciones).encode()).hexdigest(), total, origen_recompra_id, inicio))
    db.executemany('''INSERT INTO cotizacion_lineas(cotizacion_id,version,producto_codigo,nombre,unidad,cantidad,precio_unitario,subtotal)
        VALUES(?,?,?,?,?,?,?,?)''',
        [(id, version, l['codigo'], l['nombre'], l['unidad'], l['cantidad'], l['precio_venta'], l['subtotal']) for l in lineas])
    return consultar(db, 'SELECT * FROM cotizaciones WHERE id=? AND version=?', (id, version))


def documento_cotizacion(db, cotizacion):
    resultado = dict(cotizacion)
    resultado['condiciones'] = json.loads(cotizacion['condiciones'])
    resultado['lineas'] = [dict(r) for r in db.execute(
        'SELECT producto_codigo,nombre,unidad,cantidad,precio_unitario,subtotal FROM cotizacion_lineas WHERE cotizacion_id=? AND version=? ORDER BY id',
        (cotizacion['id'], cotizacion['version']))]
    return resultado


@bp.post('/api/cliente/cotizaciones')
def cotizar():
    inicio = time.monotonic()
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        lineas = validar_lineas(db, datos.get('lineas'))
        destino = datos.get('destino', 'recogida')
        modalidad = datos.get('modalidad', 'recogida')
        forma_pago = datos.get('forma_pago')
        if forma_pago is not None:
            forma_pago = texto(forma_pago, 'La forma de pago', 2, 80)
        caso_id = datos.get('caso_id')
        if caso_id and not consultar(db, 'SELECT 1 FROM casos WHERE id=? AND cliente_id=?', (caso_id, cliente['id'])):
            abort(403, description='Ese caso no pertenece a tu cuenta.')
        cotizacion = emitir(db, cliente, lineas, destino, modalidad, forma_pago, caso_id)
        trazar(db, caso_id, cliente['id'], 'cliente', 'cotizacion_emitida', cotizacion['estado'],
               ids=[cotizacion['id'], cotizacion['version']], inicio=inicio)
        return jsonify(documento_cotizacion(db, cotizacion)), 201


@bp.post('/api/cliente/cotizaciones/<ident>')
def editar_cotizacion(ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        anterior = consultar(db, 'SELECT * FROM cotizaciones WHERE id=? AND version=?', (ident, datos.get('version')))
        if not anterior or anterior['cliente_id'] != cliente['id']:
            abort(404, description='No existe esa versión de la cotización.')
        lineas = validar_lineas(db, datos.get('lineas'))
        cotizacion = emitir(db, cliente, lineas, datos.get('destino', anterior['destino']),
                            datos.get('modalidad', anterior['modalidad']), anterior['forma_pago'],
                            anterior['caso_id'], ident, anterior['version'], anterior['origen_recompra_id'])
        trazar(db, anterior['caso_id'], cliente['id'], 'cliente', 'cotizacion_editada', 'nueva_version',
               ids=[ident, cotizacion['version']])
        return jsonify(documento_cotizacion(db, cotizacion)), 201


def vigente(cotizacion):
    return cotizacion['estado'] == 'emitida' and cotizacion['vence_en'] and cotizacion['vence_en'] > ahora()


@bp.post('/api/cliente/cotizaciones/<ident>/aceptar')
def aceptar(ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        cotizacion = consultar(db, 'SELECT * FROM cotizaciones WHERE id=? AND version=?', (ident, datos.get('version')))
        if not cotizacion or cotizacion['cliente_id'] != cliente['id']:
            abort(404, description='No existe esa cotización.')
        if not vigente(cotizacion):
            raise ErrorTaller('La versión está vencida, es borrador o ya fue aceptada.', 409)
        if datos.get('confirmacion') != 'ACEPTO':
            raise ErrorTaller('La aceptación debe ser explícita.')
        aceptacion = nuevo('ACE')
        db.execute('INSERT INTO aceptaciones(id,cotizacion_id,version,cliente_id,aceptada_en) VALUES(?,?,?,?,?)',
                   (aceptacion, ident, cotizacion['version'], cliente['id'], ahora()))
        db.execute("UPDATE cotizaciones SET estado='aceptada' WHERE id=? AND version=?", (ident, cotizacion['version']))
        trazar(db, cotizacion['caso_id'], cliente['id'], 'cliente', 'aceptacion_cotizacion', 'registrada',
               ids=[ident, cotizacion['version'], aceptacion])
        return jsonify(aceptacion_id=aceptacion, cotizacion_id=ident, version=cotizacion['version']), 201


def documento_pedido(db, pedido):
    resultado = dict(pedido)
    resultado['lineas'] = [dict(r) for r in db.execute(
        'SELECT producto_codigo,nombre,unidad,cantidad,precio_unitario,subtotal FROM pedido_lineas WHERE pedido_id=? ORDER BY id', (pedido['id'],))]
    resultado['envio'] = consultar(db, 'SELECT * FROM envios WHERE pedido_id=?', (pedido['id'],))
    return resultado


def disponible_para(db, codigo):
    filas = [dict(r) for r in db.execute('SELECT stock,fecha_vencimiento FROM inventario WHERE producto_codigo=?', (codigo,))]
    hoy = date.today().isoformat()
    return any(f['stock'] > 0 and (not f['fecha_vencimiento'] or f['fecha_vencimiento'] > hoy) for f in filas) if filas else None


@bp.post('/api/cliente/pedidos')
def crear_pedido():
    inicio = time.monotonic()
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        clave = texto(datos.get('clave_solicitud'), 'La clave de solicitud', 8, 120)
        repetido = consultar(db, '''SELECT p.* FROM pedido_idempotencia i JOIN pedidos p ON p.id=i.pedido_id
            WHERE i.clave=? AND p.cliente_id=?''', (clave, cliente['id']))
        if repetido:
            return jsonify(documento_pedido(db, repetido)), 200
        aceptacion = consultar(db, 'SELECT * FROM aceptaciones WHERE id=?', (datos.get('aceptacion_id'),))
        if not aceptacion or aceptacion['cliente_id'] != cliente['id'] or aceptacion['estado'] != 'vigente':
            abort(404, description='No hay una aceptación vigente de tu cuenta con ese identificador.')
        cotizacion = consultar(db, 'SELECT * FROM cotizaciones WHERE id=? AND version=?',
                               (aceptacion['cotizacion_id'], aceptacion['version']))
        if not cotizacion or datos.get('cotizacion_id') != cotizacion['id']:
            raise ErrorTaller('La aceptación no corresponde a esa cotización.', 409)
        lineas_previas = [dict(r) for r in db.execute('''SELECT * FROM cotizacion_lineas
            WHERE cotizacion_id=? AND version=? ORDER BY id''', (cotizacion['id'], cotizacion['version']))]
        conflictos = []
        for linea in lineas_previas:
            precio = consultar(db, 'SELECT precio_venta FROM productos WHERE codigo=?', (linea['producto_codigo'],))
            if not precio or precio['precio_venta'] != linea['precio_unitario']:
                conflictos.append(linea['producto_codigo'] + ': precio vigente distinto')
            disponible = disponible_para(db, linea['producto_codigo'])
            if disponible is not True:
                conflictos.append(linea['producto_codigo'] + ': disponibilidad por confirmar')
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM pedido_idempotencia WHERE clave=?', (clave,)).fetchone():
            anterior = consultar(db, 'SELECT p.* FROM pedido_idempotencia i JOIN pedidos p ON p.id=i.pedido_id WHERE i.clave=?', (clave,))
            if anterior['cliente_id'] == cliente['id']:
                return jsonify(documento_pedido(db, anterior)), 200
            raise ErrorTaller('Esa clave de solicitud ya está usada.', 409)
        if db.execute('SELECT 1 FROM pedidos WHERE aceptacion_id=?', (aceptacion['id'],)).fetchone():
            anterior = consultar(db, 'SELECT * FROM pedidos WHERE aceptacion_id=?', (aceptacion['id'],))
            if anterior['cliente_id'] == cliente['id']:
                return jsonify(documento_pedido(db, anterior)), 200
            abort(403, description='Esa aceptación pertenece a otra cuenta.')
        ident = nuevo('PED')
        estado = 'pendiente_revision' if conflictos else 'pendiente_soporte'
        motivo = '; '.join(conflictos) if conflictos else None
        db.execute('''INSERT INTO pedidos(id,cliente_id,cotizacion_id,cotizacion_version,aceptacion_id,caso_id,
            estado_comercial,total,modalidad,destino,condiciones,motivo_revision,creado_en)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (ident, cliente['id'], cotizacion['id'], cotizacion['version'], aceptacion['id'], cotizacion['caso_id'],
             estado, cotizacion['total'], cotizacion['modalidad'], cotizacion['destino'], cotizacion['condiciones'], motivo, ahora()))
        db.executemany('''INSERT INTO pedido_lineas(pedido_id,producto_codigo,nombre,unidad,cantidad,precio_unitario,subtotal)
            VALUES(?,?,?,?,?,?,?)''',
            [(ident, l['producto_codigo'], l['nombre'], l['unidad'], l['cantidad'], l['precio_unitario'], l['subtotal']) for l in lineas_previas])
        db.execute('INSERT INTO pedido_idempotencia(clave,pedido_id,creado_en) VALUES(?,?,?)', (clave, ident, ahora()))
        db.execute("UPDATE aceptaciones SET estado='usada' WHERE id=?", (aceptacion['id'],))
        trazar(db, cotizacion['caso_id'], cliente['id'], 'cliente', 'pedido_creado', estado,
               '; '.join(conflictos) if conflictos else None, [ident, aceptacion['id']], inicio=inicio)
        return jsonify(documento_pedido(db, consultar(db, 'SELECT * FROM pedidos WHERE id=?', (ident,)))), 201


@bp.get('/api/cliente/pedidos/<ident>')
def ver_pedido(ident):
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=? AND cliente_id=?', (ident, cliente['id']))
        if not pedido:
            abort(404, description='No existe ese pedido en tu cuenta.')
        return jsonify(documento_pedido(db, pedido))


@bp.post('/api/cliente/pedidos/<ident>/soporte')
def adjuntar_soporte(ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=? AND cliente_id=?', (ident, cliente['id']))
        if not pedido:
            abort(404, description='No existe ese pedido en tu cuenta.')
        archivo = consultar(db, 'SELECT * FROM archivos_ingresados WHERE id=?', (datos.get('archivo_id'),))
        if not archivo:
            abort(404, description='No existe ese archivo.')
        if archivo['cliente_id'] and archivo['cliente_id'] != cliente['id']:
            abort(403, description='Ese soporte pertenece a otra cuenta.')
        if archivo['pedido_id'] and archivo['pedido_id'] != ident:
            raise ErrorTaller('Ese soporte ya está vinculado a otro pedido.', 409)
        db.execute('UPDATE archivos_ingresados SET cliente_id=?,pedido_id=? WHERE id=?', (cliente['id'], ident, archivo['id']))
        trazar(db, pedido['caso_id'], cliente['id'], 'cliente', 'soporte_adjunto', 'en_revision', ids=[ident, archivo['id']])
        return jsonify(pedido_id=ident, archivo_id=archivo['id'], estado='soporte_en_revision',
                       estado_financiero='no_verificado')


@bp.get('/api/cliente/pedidos/<ident>/envio')
def ver_envio(ident):
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=? AND cliente_id=?', (ident, cliente['id']))
        if not pedido:
            abort(404, description='No existe ese pedido en tu cuenta.')
        envio = consultar(db, 'SELECT * FROM envios WHERE pedido_id=?', (ident,))
        eventos = [dict(r) for r in db.execute('SELECT estado,fecha_efectiva,fecha_registro,motivo,guia,transportadora FROM eventos_entrega WHERE pedido_id=? ORDER BY id', (ident,))]
        novedades = [dict(r) for r in db.execute('SELECT descripcion,estado,respuesta,creado_en FROM novedades WHERE pedido_id=? ORDER BY id', (ident,))]
        return jsonify(pedido_id=ident, estado_comercial=pedido['estado_comercial'],
                       envio=envio, eventos=eventos, novedades=novedades,
                       fuente='registro interno de práctica',
                       nota='Una estimación no demuestra despacho. No hay conexión con transportadora.')


@bp.post('/api/cliente/pedidos/<ident>/novedades')
def novedad_cliente(ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=? AND cliente_id=?', (ident, cliente['id']))
        if not pedido:
            abort(404, description='No existe ese pedido en tu cuenta.')
        descripcion = texto(datos.get('descripcion'), 'La novedad', 5, 500)
        db.execute('INSERT INTO novedades(pedido_id,descripcion,actor,creado_en) VALUES(?,?,?,?)',
                   (ident, descripcion, cliente['id'], ahora()))
        trazar(db, pedido['caso_id'], cliente['id'], 'cliente', 'novedad_entrega', 'registrada', ids=[ident])
        return jsonify(pedido_id=ident, estado='abierta',
                       nota='La novedad no cambia el estado de entrega.'), 201


def dia_habil(dia):
    while dia.weekday() >= 5:
        dia += timedelta(days=1)
    return dia


def estimar(confirmado_en, modalidad, destino):
    try:
        fecha = date.fromisoformat(confirmado_en[:10])
    except (ValueError, TypeError):
        return None, None
    if modalidad == 'recogida':
        inicio = dia_habil(fecha + timedelta(days=1))
        return inicio.isoformat(), inicio.isoformat()
    if destino == 'Zona A':
        inicio = dia_habil(fecha + timedelta(days=2))
        fin = dia_habil(inicio + timedelta(days=1))
        return inicio.isoformat(), fin.isoformat()
    return None, None


def requerir_operador(db):
    return requerir(db, ('operador',))


@bp.post('/api/operador/pedidos/<ident>/propuesta')
def propuesta_pedido(ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=?', (ident,))
        if not pedido:
            abort(404, description='No existe ese pedido.')
        if pedido['estado_comercial'] not in ('pendiente_soporte', 'pendiente_revision'):
            raise ErrorTaller('El pedido ya tiene una propuesta o está confirmado.', 409)
        comprobante = consultar(db, 'SELECT * FROM comprobantes WHERE id=?', (datos.get('comprobante_id'),))
        if not comprobante:
            abort(404, description='No existe el comprobante revisado.')
        lineas = [dict(r) for r in db.execute('SELECT * FROM pedido_lineas WHERE pedido_id=? ORDER BY id', (ident,))]
        for linea in lineas:
            precio = consultar(db, 'SELECT precio_venta FROM productos WHERE codigo=?', (linea['producto_codigo'],))
            if not precio or precio['precio_venta'] != linea['precio_unitario']:
                raise ErrorTaller('El precio vigente cambió; requiere nueva cotización y aceptación.', 409)
        fecha = datos.get('fecha_comercial') or date.today().isoformat()
        try:
            date.fromisoformat(fecha)
        except (TypeError, ValueError):
            raise ErrorTaller('Fecha comercial no válida.') from None
        contenido = {
            'comprobante_id': comprobante['id'], 'fecha_comercial': fecha,
            'cliente': consultar(db, 'SELECT nombre FROM clientes WHERE id=?', (pedido['cliente_id'],))['nombre'],
            'factura_externa': None,
            'lineas': [{'producto_codigo': l['producto_codigo'], 'cantidad': l['cantidad'],
                        'precio_unitario': l['precio_unitario']} for l in lineas],
            'confirmacion_venta_faltante': True,
            'moneda_confirmada': 'COP', 'confirmacion_operacion_unica': True,
            'importe_aplicado': datos.get('importe_aplicado', pedido['total']),
        }
        propuesta = ejercicios.preparar_operacion({'tipo': 'crear_venta', 'contenido': contenido}, db)
        trazar(db, pedido['caso_id'], pedido['cliente_id'], 'operador', 'propuesta_pedido', 'pendiente',
               ids=[ident, propuesta['id']])
        return jsonify(propuesta)


@bp.post('/api/operador/pedidos/<ident>/confirmar')
def confirmar_pedido(ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=?', (ident,))
        if not pedido:
            abort(404, description='No existe ese pedido.')
        if pedido['estado_comercial'] == 'confirmado':
            return jsonify(documento_pedido(db, pedido)), 200
        if datos.get('confirmacion') != 'REVISADO':
            raise ErrorTaller('Confirma la revisión humana de la propuesta ejecutada.')
        propuesta = ejercicios.consultar_propuesta(db, datos.get('propuesta_id'))
        if propuesta['estado'] != 'ejecutada':
            raise ErrorTaller('La propuesta debe estar aprobada y ejecutada.', 409)
        resultado = propuesta['resultado'] if isinstance(propuesta['resultado'], dict) else json.loads(propuesta['resultado'])
        venta_id = resultado.get('venta_id')
        if not venta_id:
            raise ErrorTaller('La ejecución no produjo una venta.', 409)
        if consultar(db, 'SELECT 1 FROM pedidos WHERE venta_id=?', (venta_id,)):
            raise ErrorTaller('Esa venta ya está vinculada a otro pedido.', 409)
        if datos.get('archivo_id'):
            archivo = consultar(db, 'SELECT * FROM archivos_ingresados WHERE id=?', (datos['archivo_id'],))
            if not archivo or archivo['pedido_id'] != ident:
                raise ErrorTaller('El soporte no está vinculado a este pedido.', 409)
        fecha_comercial = propuesta['contenido'].get('fecha_comercial')
        inicio, fin = estimar(fecha_comercial or ahora(), pedido['modalidad'], pedido['destino'])
        db.execute('BEGIN IMMEDIATE')
        db.execute('''UPDATE pedidos SET estado_comercial='confirmado',estado_pago='registrado_no_verificado',
            confirmado_en=?,venta_id=?,operacion_id=?,motivo_revision=NULL WHERE id=?''',
            (ahora(), venta_id, resultado.get('operacion_id'), ident))
        db.execute('''INSERT INTO envios(pedido_id,estado_entrega,modalidad,destino,confirmado_en,estimacion_desde,estimacion_hasta,actualizado_en)
            VALUES(?,?,?,?,?,?,?,?)''', (ident, 'sin_evento', pedido['modalidad'], pedido['destino'], ahora(), inicio, fin, ahora()))
        trazar(db, pedido['caso_id'], pedido['cliente_id'], 'operador', 'pedido_confirmado', 'confirmado',
               ids=[ident, venta_id, propuesta['id']])
        return jsonify(documento_pedido(db, consultar(db, 'SELECT * FROM pedidos WHERE id=?', (ident,))))


@bp.post('/api/operador/pedidos/<ident>/envio')
def actualizar_envio(ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=?', (ident,))
        if not pedido or pedido['estado_comercial'] != 'confirmado':
            abort(404, description='No hay un pedido confirmado con ese identificador.')
        estado = datos.get('estado')
        permitidos = TRANSICIONES[pedido['modalidad']]
        if estado not in permitidos:
            raise ErrorTaller(f'Estado no válido para {pedido["modalidad"]}: {", ".join(permitidos)}.')
        envio = consultar(db, 'SELECT * FROM envios WHERE pedido_id=?', (ident,))
        actual = envio['estado_entrega']
        actual_idx = permitidos.index(actual) if actual in permitidos else -1
        if permitidos.index(estado) <= actual_idx:
            raise ErrorTaller('No se permite retroceder ni repetir el estado de entrega.', 409)
        efectiva = datos.get('fecha_efectiva') or date.today().isoformat()
        try:
            date.fromisoformat(efectiva)
        except (TypeError, ValueError):
            raise ErrorTaller('La fecha efectiva debe ser YYYY-MM-DD.') from None
        guia = datos.get('guia')
        transportadora = datos.get('transportadora')
        if guia is not None:
            guia = texto(guia, 'La guía', 3, 60)
        if transportadora is not None:
            transportadora = texto(transportadora, 'La transportadora', 2, 80)
        db.execute('''INSERT INTO eventos_entrega(pedido_id,estado,fecha_efectiva,fecha_registro,actor,motivo,guia,transportadora)
            VALUES(?,?,?,?,?,?,?,?)''', (ident, estado, efectiva, ahora(), 'operador', datos.get('motivo'), guia, transportadora))
        db.execute('UPDATE envios SET estado_entrega=?,actualizado_en=?,guia=COALESCE(?,guia),transportadora=COALESCE(?,transportadora) WHERE pedido_id=?',
                   (estado, ahora(), guia, transportadora, ident))
        trazar(db, pedido['caso_id'], pedido['cliente_id'], 'operador', 'envio_actualizado', estado, ids=[ident])
        return jsonify(pedido_id=ident, estado_entrega=estado, fecha_efectiva=efectiva)


@bp.get('/api/cliente/historial')
def historial():
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        pedidos = []
        for fila in db.execute('SELECT * FROM pedidos WHERE cliente_id=? ORDER BY creado_en DESC,id DESC', (cliente['id'],)):
            pedido = dict(fila)
            pedido['lineas'] = [dict(r) for r in db.execute('SELECT * FROM pedido_lineas WHERE pedido_id=?', (pedido['id'],))]
            pedido['venta'] = None
            if pedido['venta_id']:
                pedido['venta'] = consultar(db, 'SELECT id,fecha_comercial,total,origen FROM resumen_ventas WHERE id=?', (pedido['venta_id'],))
            pedido['envio'] = consultar(db, 'SELECT estado_entrega,estimacion_desde,estimacion_hasta FROM envios WHERE pedido_id=?', (pedido['id'],))
            pedidos.append(pedido)
        return jsonify(cliente_id=cliente['id'], pedidos=pedidos,
                       nota='Solo compras vinculadas a esta cuenta por pedido; las ventas heredadas sin dueño no aparecen.')


@bp.post('/api/cliente/recompras')
def recompra():
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        clave = texto(datos.get('clave_intencion'), 'La clave de intención', 8, 120)
        anterior = consultar(db, 'SELECT * FROM recompras WHERE clave_intencion=? AND cliente_id=?', (clave, cliente['id']))
        if anterior:
            cotizacion = consultar(db, 'SELECT * FROM cotizaciones WHERE id=? ORDER BY version DESC LIMIT 1', (anterior['cotizacion_id'],))
            return jsonify(recompra=anterior, cotizacion=documento_cotizacion(db, cotizacion)), 200
        origen = consultar(db, 'SELECT * FROM pedidos WHERE id=? AND cliente_id=?', (datos.get('pedido_id'), cliente['id']))
        if not origen or origen['estado_comercial'] != 'confirmado':
            abort(404, description='No hay una compra propia confirmada con ese identificador.')
        lineas_origen = [dict(r) for r in db.execute('SELECT * FROM pedido_lineas WHERE pedido_id=? ORDER BY id', (origen['id'],))]
        seleccion = datos.get('lineas')
        if not isinstance(seleccion, list) or not seleccion:
            raise ErrorTaller('Selecciona al menos una línea de la compra anterior.')
        elegidas = []
        for item in seleccion:
            if not isinstance(item, dict):
                raise ErrorTaller('Línea de recompra no válida.')
            base = next((l for l in lineas_origen if l['producto_codigo'] == item.get('codigo')), None)
            if not base:
                raise ErrorTaller('Ese producto no estaba en la compra origen.')
            cantidad = entero(item.get('cantidad'), 'La cantidad', 1, 1000)
            elegidas.append({'codigo': base['producto_codigo'], 'cantidad': cantidad})
        cotizacion = emitir(db, cliente, validar_lineas(db, elegidas), datos.get('destino', origen['destino']),
                            datos.get('modalidad', origen['modalidad']), None, origen['caso_id'],
                            origen_recompra_id=None)
        ident = nuevo('REC')
        db.execute('''INSERT INTO recompras(id,cliente_id,pedido_id_origen,clave_intencion,estado,cotizacion_id,creado_en)
            VALUES(?,?,?,?,?,?,?)''', (ident, cliente['id'], origen['id'], clave, 'borrador', cotizacion['id'], ahora()))
        for linea in elegidas:
            precio = consultar(db, 'SELECT precio_venta FROM productos WHERE codigo=?', (linea['codigo'],))
            historico = next(l['precio_unitario'] for l in lineas_origen if l['producto_codigo'] == linea['codigo'])
            db.execute('''INSERT INTO recompra_lineas(recompra_id,producto_codigo,cantidad,precio_historico,precio_actual,disponibilidad,seleccionada)
                VALUES(?,?,?,?,?,?,1)''', (ident, linea['codigo'], linea['cantidad'], historico, precio['precio_venta'],
                                          'positivo' if disponible_para(db, linea['codigo']) else 'por_confirmar'))
        db.execute('UPDATE cotizaciones SET origen_recompra_id=? WHERE id=? AND version=?', (ident, cotizacion['id'], cotizacion['version']))
        trazar(db, origen['caso_id'], cliente['id'], 'cliente', 'recompra_preparada', 'borrador',
               ids=[ident, origen['id'], cotizacion['id']])
        return jsonify(recompra=consultar(db, 'SELECT * FROM recompras WHERE id=?', (ident,)),
                       cotizacion=documento_cotizacion(db, cotizacion),
                       comparacion=[dict(r) for r in db.execute('SELECT * FROM recompra_lineas WHERE recompra_id=?', (ident,))]), 201


def propiedad_venta(db, cliente_id, pedido_id):
    pedido = consultar(db, 'SELECT * FROM pedidos WHERE id=? AND cliente_id=?', (pedido_id, cliente_id))
    if not pedido or pedido['estado_comercial'] != 'confirmado' or not pedido['venta_id']:
        abort(404, description='No hay una compra propia confirmada con ese identificador.')
    return pedido


def politica_por_ruta(db, ruta, documento_id):
    try:
        return vault.politica(db, documento_id)
    except vault.SinEvidencia:
        return {'documento_id': 'no disponible', 'version': 'no disponible', 'ruta': ruta}


@bp.post('/api/cliente/reclamaciones')
def reclamacion():
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        pedido = propiedad_venta(db, cliente['id'], datos.get('pedido_id'))
        cantidad = entero(datos.get('cantidad_afectada'), 'La cantidad afectada', 1, 1000)
        codigo = texto(datos.get('codigo'), 'El producto', 4, 30)
        linea = consultar(db, 'SELECT * FROM pedido_lineas WHERE pedido_id=? AND producto_codigo=?', (pedido['id'], codigo))
        if not linea or cantidad > linea['cantidad']:
            raise ErrorTaller('La cantidad supera la comprada en esa línea.')
        motivo = texto(datos.get('motivo'), 'El motivo', 3, 80)
        descripcion = texto(datos.get('descripcion'), 'La descripción', 5, 1000)
        entrega = consultar(db, "SELECT fecha_efectiva FROM eventos_entrega WHERE pedido_id=? AND estado='entregado' ORDER BY id DESC LIMIT 1", (pedido['id'],))
        fecha_entrega = entrega['fecha_efectiva'] if entrega else datos.get('fecha_entrega')
        if fecha_entrega:
            try:
                date.fromisoformat(fecha_entrega)
            except (TypeError, ValueError):
                raise ErrorTaller('La fecha de entrega debe ser YYYY-MM-DD.') from None
            dias = (date.today() - date.fromisoformat(fecha_entrega)).days
            clasificacion = 'dentro_ventana_orientativa' if 0 <= dias <= 7 else 'fuera_ventana_orientativa'
        else:
            dias, clasificacion = None, 'sin_fecha_de_entrega'
        politica = politica_por_ruta(db, 'reclamaciones-y-devoluciones.md', 'POL-RECLAMACIONES-DEVOLUCIONES')
        ident = nuevo('REC')
        db.execute('''INSERT INTO reclamaciones(id,cliente_id,pedido_id,venta_id,producto_codigo,cantidad_afectada,motivo,
            descripcion,fecha_solicitud,fecha_entrega,politica_id,politica_version,estado,clasificacion,creado_en)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (ident, cliente['id'], pedido['id'], pedido['venta_id'], codigo, cantidad, motivo, descripcion,
             ahora(), fecha_entrega, politica['documento_id'], politica['version'], 'abierta', clasificacion, ahora()))
        trazar(db, pedido['caso_id'], cliente['id'], 'cliente', 'reclamacion_abierta', clasificacion,
               ids=[ident, pedido['id']])
        return jsonify(id=ident, estado='abierta', clasificacion=clasificacion, dias_desde_entrega=dias,
                       politica_id=politica['documento_id'], politica_version=politica['version'],
                       nota='La ventana es orientativa; no hay rechazo automático ni verificación externa.'), 201


@bp.post('/api/cliente/devoluciones')
def devolucion():
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        reclamacion = consultar(db, 'SELECT * FROM reclamaciones WHERE id=? AND cliente_id=?', (datos.get('reclamacion_id'), cliente['id']))
        if not reclamacion:
            abort(404, description='No existe esa reclamación en tu cuenta.')
        if consultar(db, 'SELECT 1 FROM devoluciones WHERE reclamacion_id=?', (reclamacion['id'],)):
            raise ErrorTaller('Esa reclamación ya tiene una solicitud de devolución.', 409)
        cantidad = entero(datos.get('cantidad'), 'La cantidad', 1, reclamacion['cantidad_afectada'])
        ident = nuevo('DEV')
        db.execute('''INSERT INTO devoluciones(id,reclamacion_id,estado,cantidad_solicitada,motivo,creado_en)
            VALUES(?,?,?,?,?,?)''', (ident, reclamacion['id'], 'solicitada', cantidad, reclamacion['motivo'], ahora()))
        trazar(db, None, cliente['id'], 'cliente', 'devolucion_solicitada', 'solicitada', ids=[ident, reclamacion['id']])
        return jsonify(id=ident, estado='solicitada', cantidad_solicitada=cantidad), 201


def decision_devolucion(accion, ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        devolucion = consultar(db, 'SELECT * FROM devoluciones WHERE id=?', (ident,))
        if not devolucion:
            abort(404, description='No existe esa devolución.')
        cantidad = entero(datos.get('cantidad'), 'La cantidad', 1, devolucion['cantidad_solicitada'])
        motivo = texto(datos.get('motivo'), 'El motivo', 5, 500)
        if accion == 'autorizar' and devolucion['estado'] != 'solicitada':
            raise ErrorTaller('Solo se puede autorizar una solicitud pendiente.', 409)
        if accion == 'recibir' and devolucion['estado'] != 'autorizada':
            raise ErrorTaller('Solo se puede recibir una devolución autorizada.', 409)
        if accion == 'autorizar':
            columna, estado = 'cantidad_autorizada', 'autorizada'
        else:
            columna, estado = 'cantidad_recibida', 'recibida'
        if devolucion[columna] + cantidad > devolucion['cantidad_solicitada']:
            raise ErrorTaller('La cantidad acumulada supera la solicitada.', 409)
        db.execute(f'UPDATE devoluciones SET {columna}={columna}+?,estado=? WHERE id=?', (cantidad, estado, devolucion['id']))
        db.execute('INSERT INTO devolucion_decisiones(devolucion_id,actor,tipo,cantidad,motivo,creado_en) VALUES(?,?,?,?,?,?)',
                   (devolucion['id'], 'operador', accion, cantidad, motivo, ahora()))
        trazar(db, None, None, 'operador', 'devolucion_' + accion, estado, ids=[devolucion['id']])
        return jsonify(id=devolucion['id'], estado=estado, cantidad=cantidad)


@bp.post('/api/operador/devoluciones/<ident>/autorizar')
def autorizar_devolucion(ident):
    return decision_devolucion('autorizar', ident)


@bp.post('/api/operador/devoluciones/<ident>/recibir')
def recibir_devolucion(ident):
    return decision_devolucion('recibir', ident)


@bp.get('/api/cliente/devoluciones/<ident>')
def ver_devolucion(ident):
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        fila = consultar(db, '''SELECT d.* FROM devoluciones d JOIN reclamaciones r ON r.id=d.reclamacion_id
            WHERE d.id=? AND r.cliente_id=?''', (ident, cliente['id']))
        if not fila:
            abort(404, description='No existe esa devolución en tu cuenta.')
        fila['decisiones'] = [dict(r) for r in db.execute('SELECT actor,tipo,cantidad,motivo,creado_en FROM devolucion_decisiones WHERE devolucion_id=? ORDER BY id', (ident,))]
        return jsonify(fila)


@bp.post('/api/cliente/reembolsos')
def solicitar_reembolso():
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        clave = texto(datos.get('clave_intencion'), 'La clave de intención', 8, 120)
        repetido = consultar(db, 'SELECT * FROM reembolsos WHERE clave_intencion=? AND cliente_id=?', (clave, cliente['id']))
        if repetido:
            return jsonify(repetido), 200
        reclamacion = consultar(db, 'SELECT * FROM reclamaciones WHERE id=? AND cliente_id=?', (datos.get('reclamacion_id'), cliente['id']))
        if not reclamacion:
            abort(404, description='No existe esa reclamación en tu cuenta.')
        devolucion = consultar(db, 'SELECT * FROM devoluciones WHERE id=? AND reclamacion_id=?', (datos.get('devolucion_id'), reclamacion['id']))
        if not devolucion or devolucion['estado'] != 'recibida':
            raise ErrorTaller('La devolución debe estar recibida antes de solicitar el reembolso.', 409)
        linea = consultar(db, 'SELECT * FROM venta_lineas WHERE venta_id=? AND producto_codigo=?',
                          (reclamacion['venta_id'], reclamacion['producto_codigo']))
        if not linea:
            abort(404, description='No existe la línea vendida asociada.')
        monto = devolucion['cantidad_recibida'] * linea['precio_unitario']
        usado = consultar(db, '''SELECT COALESCE(SUM(monto_solicitado+monto_aprobado),0) AS total FROM reembolsos
            WHERE reclamacion_id IN (SELECT id FROM reclamaciones WHERE venta_id=?)''', (reclamacion['venta_id'],))['total']
        vendido = consultar(db, 'SELECT total FROM resumen_ventas WHERE id=?', (reclamacion['venta_id'],))['total']
        if usado + monto > vendido:
            raise ErrorTaller('El monto supera el saldo reembolsable de la compra.', 409)
        ident = nuevo('REMB')
        db.execute('''INSERT INTO reembolsos(id,cliente_id,reclamacion_id,devolucion_id,producto_codigo,estado,
            monto_solicitado,motivo,clave_intencion,creado_en) VALUES(?,?,?,?,?,?,?,?,?,?)''',
            (ident, cliente['id'], reclamacion['id'], devolucion['id'], reclamacion['producto_codigo'], 'solicitado',
             monto, reclamacion['motivo'], clave, ahora()))
        db.execute('''INSERT INTO llamadas_modelo(caso_id,operacion,modelo,estado_llamada,consumo,origen,creado_en)
            VALUES(NULL,'reembolso',NULL,'no_invocada','no disponible','manual_sin_ia',?)''', (ahora(),))
        trazar(db, None, cliente['id'], 'cliente', 'reembolso_solicitado', 'solicitado', ids=[ident])
        return jsonify(id=ident, estado='solicitado', monto_solicitado=monto, moneda='COP',
                       nota='La aplicación no mueve dinero; la decisión es administrativa.'), 201


@bp.get('/api/cliente/reembolsos/<ident>')
def ver_reembolso(ident):
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        fila = consultar(db, 'SELECT * FROM reembolsos WHERE id=? AND cliente_id=?', (ident, cliente['id']))
        if not fila:
            abort(404, description='No existe ese expediente en tu cuenta.')
        fila['decisiones'] = [dict(r) for r in db.execute('SELECT actor,accion,monto,motivo,creado_en FROM decisiones_reembolso WHERE reembolso_id=? ORDER BY id', (ident,))]
        fila['remision'] = consultar(db, 'SELECT * FROM remisiones WHERE reembolso_id=?', (ident,))
        fila['mensaje_cliente'] = ('Trámite administrativo remitido; pago externo pendiente.'
                                   if fila['estado'] == 'remitido_a_pago_externo' else fila['estado'])
        return jsonify(fila)


def decision_reembolso(accion, ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        reembolso = consultar(db, 'SELECT * FROM reembolsos WHERE id=?', (ident,))
        if not reembolso:
            abort(404, description='No existe ese expediente.')
        motivo = texto(datos.get('motivo'), 'El motivo', 5, 500)
        estado = reembolso['estado']
        if accion == 'aprobar':
            if estado not in ('solicitado', 'en_revision'):
                raise ErrorTaller('Ese expediente no admite aprobación.', 409)
            monto = entero(datos.get('monto'), 'El monto', 0, reembolso['monto_solicitado'])
            nuevo_estado = 'aprobado_administrativamente'
        elif accion == 'rechazar':
            if estado in ('remitido_a_pago_externo', 'rechazado'):
                raise ErrorTaller('El expediente ya está cerrado.', 409)
            monto = 0
            nuevo_estado = 'rechazado'
        elif accion == 'revocar':
            if estado == 'remitido_a_pago_externo':
                raise ErrorTaller('Tras la remisión no se libera automáticamente.', 409)
            monto = 0
            nuevo_estado = 'revocado'
        else:
            if estado != 'aprobado_administrativamente':
                raise ErrorTaller('Solo se puede remitir un expediente aprobado.', 409)
            monto = reembolso['monto_aprobado']
            nuevo_estado = 'remitido_a_pago_externo'
        responsable = texto(datos.get('responsable'), 'El responsable', 3, 80) if accion == 'remitir' else 'operador'
        referencia = texto(datos.get('referencia'), 'La referencia', 3, 80) if accion == 'remitir' else None
        db.execute('BEGIN IMMEDIATE')
        db.execute('UPDATE reembolsos SET estado=?,monto_aprobado=?,version=version+1 WHERE id=?',
                   (nuevo_estado, monto if accion == 'aprobar' else reembolso['monto_aprobado'], reembolso['id']))
        db.execute('INSERT INTO decisiones_reembolso(reembolso_id,actor,accion,monto,motivo,version,creado_en) VALUES(?,?,?,?,?,?,?)',
                   (reembolso['id'], 'operador', accion, monto, motivo, reembolso['version'] + 1, ahora()))
        if accion == 'remitir':
            db.execute('INSERT OR REPLACE INTO remisiones(reembolso_id,responsable,referencia,creado_en) VALUES(?,?,?,?)',
                       (reembolso['id'], responsable, referencia, ahora()))
        trazar(db, None, reembolso['cliente_id'], 'operador', 'reembolso_' + accion, nuevo_estado, ids=[reembolso['id']])
        return jsonify(id=reembolso['id'], estado=nuevo_estado,
                       mensaje_cliente=('Trámite administrativo remitido; pago externo pendiente.'
                                        if nuevo_estado == 'remitido_a_pago_externo' else nuevo_estado))


@bp.post('/api/operador/reembolsos/<ident>/<accion>')
def operar_reembolso(ident, accion):
    if accion not in ('aprobar', 'rechazar', 'revocar', 'remitir'):
        abort(404, description='Acción no disponible.')
    return decision_reembolso(accion, ident)


@bp.post('/api/cliente/escalamientos')
def escalar():
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        caso = consultar(db, 'SELECT * FROM casos WHERE id=? AND cliente_id=?', (datos.get('caso_id'), cliente['id']))
        if not caso:
            abort(404, description='No existe ese caso en tu cuenta.')
        previo = consultar(db, 'SELECT * FROM escalamientos WHERE caso_id=?', (caso['id'],))
        if previo:
            return jsonify(previo), 200
        motivo = texto(datos.get('motivo'), 'El motivo', 5, 300)
        hechos = [dict(r) for r in db.execute('SELECT accion,resultado,ids FROM trazas WHERE caso_id=? ORDER BY id LIMIT 20', (caso['id'],))]
        chat = [dict(r) for r in db.execute('SELECT pregunta,respuesta,fuentes,estado FROM consultas_chat WHERE caso_id=? ORDER BY id DESC LIMIT 5', (caso['id'],))]
        pedidos = [dict(r) for r in db.execute('SELECT id,estado_comercial,estado_envio,venta_id FROM pedidos WHERE cliente_id=?', (cliente['id'],))]
        resumen = datos.get('resumen')
        if resumen is not None:
            resumen = texto(resumen, 'El resumen', 5, 1000)
        ident = nuevo('ESC')
        db.execute('''INSERT INTO escalamientos(id,caso_id,cliente_id,motivo,hechos,faltantes,fuentes,relaciones,resumen,creado_en)
            VALUES(?,?,?,?,?,?,?,?,?,?)''',
            (ident, caso['id'], cliente['id'], motivo, serializar(hechos), serializar(datos.get('faltantes', [])),
             serializar(chat), serializar(pedidos), resumen, ahora()))
        db.execute("UPDATE casos SET estado='pendiente_persona' WHERE id=?", (caso['id'],))
        trazar(db, caso['id'], cliente['id'], 'cliente', 'escalamiento', 'pendiente_persona', ids=[ident])
        return jsonify(id=ident, caso_id=caso['id'], estado='pendiente_persona',
                       nota='No se afirma notificación externa; la bandeja local es el canal de práctica.'), 201


@bp.get('/api/operador/casos')
def bandeja():
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        filas = []
        for fila in db.execute('SELECT * FROM escalamientos ORDER BY creado_en DESC,id DESC'):
            item = dict(fila)
            for clave in ('hechos', 'faltantes', 'fuentes', 'relaciones'):
                item[clave] = json.loads(item[clave])
            item['asignacion'] = consultar(db, 'SELECT * FROM asignaciones_caso WHERE caso_id=?', (fila['caso_id'],))
            item['respuestas'] = [dict(r) for r in db.execute('SELECT actor,origen,texto,creado_en FROM respuestas_caso WHERE caso_id=? ORDER BY id', (fila['caso_id'],))]
            filas.append(item)
        return jsonify(casos=filas)


def operar_caso(accion, ident):
    datos = cuerpo()
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        escalamiento = consultar(db, 'SELECT * FROM escalamientos WHERE caso_id=?', (ident,))
        if not escalamiento:
            abort(404, description='No existe ese escalamiento.')
        if accion == 'tomar':
            actual = consultar(db, 'SELECT * FROM asignaciones_caso WHERE caso_id=?', (escalamiento['caso_id'],))
            if actual:
                return jsonify(actual), 200
            db.execute('INSERT INTO asignaciones_caso(caso_id,operador_id,estado,asignado_en) VALUES(?,?,?,?)',
                       (escalamiento['caso_id'], 'operador', 'asignado', ahora()))
            db.execute("UPDATE escalamientos SET estado='asignado',version=version+1 WHERE id=?", (escalamiento['id'],))
            estado = 'asignado'
        elif accion == 'responder':
            texto_respuesta = texto(datos.get('texto'), 'La respuesta', 5, 1000)
            if not consultar(db, 'SELECT 1 FROM asignaciones_caso WHERE caso_id=?', (escalamiento['caso_id'],)):
                raise ErrorTaller('Toma el caso antes de responder.', 409)
            db.execute('INSERT INTO respuestas_caso(caso_id,actor,origen,texto,creado_en) VALUES(?,?,?,?,?)',
                       (escalamiento['caso_id'], 'operador', 'humano', texto_respuesta, ahora()))
            db.execute("UPDATE escalamientos SET estado='atendido',version=version+1 WHERE id=?", (escalamiento['id'],))
            estado = 'atendido'
        else:
            if not consultar(db, 'SELECT 1 FROM respuestas_caso WHERE caso_id=?', (escalamiento['caso_id'],)):
                raise ErrorTaller('El caso aún no tiene una respuesta humana.', 409)
            db.execute("UPDATE escalamientos SET estado='cerrado',version=version+1 WHERE id=?", (escalamiento['id'],))
            db.execute("UPDATE casos SET estado='cerrado' WHERE id=?", (escalamiento['caso_id'],))
            estado = 'cerrado'
        trazar(db, escalamiento['caso_id'], escalamiento['cliente_id'], 'operador', 'caso_' + accion, estado,
               ids=[escalamiento['id']])
        return jsonify(id=escalamiento['id'], caso_id=escalamiento['caso_id'], estado=estado)


@bp.post('/api/operador/casos/<ident>/<accion>')
def actuar_caso(ident, accion):
    if accion not in ('tomar', 'responder', 'cerrar'):
        abort(404, description='Acción no disponible.')
    return operar_caso(accion, ident)


@bp.get('/api/cliente/casos/<ident>')
def ver_caso(ident):
    with conectar(current_app.config['DB_PATH']) as db:
        cliente = requerir(db)
        caso = consultar(db, 'SELECT * FROM casos WHERE id=? AND cliente_id=?', (ident, cliente['id']))
        if not caso:
            abort(404, description='No existe ese caso en tu cuenta.')
        caso['respuestas'] = [dict(r) for r in db.execute('SELECT actor,origen,texto,creado_en FROM respuestas_caso WHERE caso_id=? ORDER BY id', (ident,))]
        caso['escalamiento'] = consultar(db, 'SELECT id,estado,motivo FROM escalamientos WHERE caso_id=?', (ident,))
        return jsonify(caso)


@bp.get('/api/operador/trazas/<ident>')
def trazabilidad(ident):
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        caso = consultar(db, 'SELECT * FROM casos WHERE id=?', (ident,))
        if not caso:
            abort(404, description='No existe ese caso.')
        pasos = [dict(r) for r in db.execute('SELECT * FROM trazas WHERE caso_id=? ORDER BY id', (ident,))]
        llamadas = [dict(r) for r in db.execute('SELECT * FROM llamadas_modelo WHERE caso_id=? ORDER BY id', (ident,))]
        ids = [ident]
        for paso in pasos:
            ids.extend(json.loads(paso['ids']))
        return jsonify(caso_id=ident, cliente_id=caso['cliente_id'], estado=caso['estado'],
                       pasos=pasos, llamadas=llamadas, ids_relacionados=sorted(set(ids)),
                       consumo='no disponible' if not llamadas else 'sin consumo reportado')


@bp.get('/api/operador/informe')
def informe():
    with conectar(current_app.config['DB_PATH']) as db:
        requerir_operador(db)
        total_trazas = db.execute('SELECT COUNT(*) FROM trazas').fetchone()[0]
        fallos = db.execute('SELECT COUNT(*) FROM trazas WHERE error IS NOT NULL').fetchone()[0]
        ck = db.execute("SELECT COUNT(*) FROM trazas WHERE accion LIKE 'ck%'").fetchone()[0]
        return jsonify(
            trazas=total_trazas, fallos_registrados=fallos,
            cotizaciones=dict(db.execute('SELECT COUNT(*) AS total, SUM(estado="aceptada") AS aceptadas FROM cotizaciones').fetchone()),
            pedidos=dict(db.execute('SELECT COUNT(*) AS total, SUM(estado_comercial="confirmado") AS confirmados, SUM(estado_comercial="pendiente_revision") AS revision FROM pedidos').fetchone()),
            duplicados_detectados=db.execute('SELECT COUNT(*) FROM pedido_idempotencia').fetchone()[0] - db.execute('SELECT COUNT(DISTINCT pedido_id) FROM pedido_idempotencia').fetchone()[0],
            escalamientos=dict(db.execute('SELECT COUNT(*) AS total, SUM(estado="pendiente_persona") AS pendientes, SUM(estado="cerrado") AS cerrados FROM escalamientos').fetchone()),
            reembolsos=dict(db.execute('SELECT COUNT(*) AS total, SUM(estado="remitido_a_pago_externo") AS remitidos, SUM(estado="revocado") AS revocados FROM reembolsos').fetchone()),
            consumo='no disponible: no se invocaron modelos de pago',
            origen='manual_sin_ia', revisiones_humanas=db.execute('SELECT COUNT(*) FROM aprobaciones').fetchone()[0],
            pendientes=['verificación bancaria', 'integración con transportadora', 'llamadas reales a modelos', 'prueba física en Windows'],
            nota='Los pendientes no cuentan como capacidades aprobadas.' + (f' ({ck})' if ck else ''))


@bp.get('/cliente')
def pagina_cliente():
    return render_template('cliente.html', csrf_token=current_app.config['CSRF_TOKEN'])


@bp.get('/operador9')
def pagina_operador():
    return render_template('operador9.html', csrf_token=current_app.config['CSRF_TOKEN'])


def registrar_taller(app):
    app.register_blueprint(bp)
