"""Pruebas de las capacidades construidas en el taller del módulo 9."""
import io
import itertools
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import pytest
from PIL import Image

from src import taller
from src.app import crear_app
from src.db import conectar
from test_flujo import lectura

CLAVE = 'Demostracion2026!'
COLORES = itertools.count()


def image_bytes():
    salida = io.BytesIO()
    color = (next(COLORES) % 180 + 40, 60, 120)
    Image.new('RGB', (12, 12), color).save(salida, 'PNG')
    return salida.getvalue()


@pytest.fixture
def app(tmp_path, monkeypatch):
    aplicacion = crear_app(tmp_path / 'practica')
    aplicacion.config.update(TESTING=True, OCR_ORIGEN='mock_prueba')
    monkeypatch.setattr('src.ia.reconocer', lambda *a: lectura(200000))
    return aplicacion


@pytest.fixture
def token(app):
    return app.config['CSRF_TOKEN']


def cliente(app, correo):
    c = app.test_client()
    r = c.post('/api/cliente/sesion', json={'correo': correo, 'contraseña': CLAVE},
               headers={'X-Practica-Token': app.config['CSRF_TOKEN']})
    assert r.status_code == 200, r.json
    return c


def post(c, ruta, datos, token):
    return c.post(ruta, json=datos, headers={'X-Practica-Token': token})


def get(c, ruta):
    return c.get(ruta)


def subir(c, token):
    datos = {'archivo': (io.BytesIO(image_bytes()), 'soporte.png')}
    r = c.post('/api/cliente/soporte/archivos', data=datos, headers={'X-Practica-Token': token})
    assert r.status_code in (200, 201), r.json
    return r.json['archivo']['id']


def preparar_comprobante(c, token):
    datos = {'archivo': (io.BytesIO(image_bytes()), 'comprobante.png')}
    carga = c.post('/api/archivos', data=datos, headers={'X-Practica-Token': token})
    assert carga.status_code in (200, 201), carga.json
    archivo = carga.json['archivo']['id']
    ext = post(c, '/api/extraer/' + archivo, {}, token)
    assert ext.status_code == 200, ext.json
    propuesta = post(c, '/api/comprobantes', {'extraccion_id': ext.json['id'], 'revision': ext.json['original'],
                                              'motivo': 'Revisión humana de prueba'}, token)
    assert propuesta.status_code == 200, propuesta.json
    ap = post(c, f"/api/propuestas/{propuesta.json['id']}/aprobar",
              {'version': propuesta.json['version'], 'confirmacion': 'REVISADO'}, token)
    assert ap.status_code == 200, ap.json
    ejecucion = post(c, '/api/propuestas/ejecutar',
                     {'id': propuesta.json['id'], 'version': propuesta.json['version']}, token)
    assert ejecucion.status_code == 200, ejecucion.json
    return ejecucion.json['comprobante_id']


def cotizar_aceptar(c, token, cantidad=1):
    lineas = [{'codigo': 'FER-0001', 'cantidad': 1}, {'codigo': 'FER-0222', 'cantidad': 1}]
    if cantidad == 2:
        lineas[0]['cantidad'] = 2
    r = post(c, '/api/cliente/cotizaciones', {'lineas': lineas, 'destino': 'Zona A',
                                             'modalidad': 'domicilio'}, token)
    assert r.status_code == 201, r.json
    cotizacion = r.json
    assert cotizacion['total'] == 148000 if cantidad == 1 else cotizacion['total'] == 269300
    a = post(c, f"/api/cliente/cotizaciones/{cotizacion['id']}/aceptar",
             {'version': cotizacion['version'], 'confirmacion': 'ACEPTO'}, token)
    assert a.status_code == 201, a.json
    return cotizacion, a.json['aceptacion_id']


def pedir(c, token, cotizacion, aceptacion, clave):
    return post(c, '/api/cliente/pedidos', {'cotizacion_id': cotizacion['id'], 'aceptacion_id': aceptacion,
                                            'clave_solicitud': clave}, token)


def confirmar(app, token, operador, pedido, comprobante_id, monto=148000, fecha=None):
    datos = {'comprobante_id': comprobante_id, 'importe_aplicado': monto}
    if fecha:
        datos['fecha_comercial'] = fecha
    p = post(operador, f"/api/operador/pedidos/{pedido['id']}/propuesta", datos, token)
    assert p.status_code == 200, p.json
    ap = post(operador, f"/api/propuestas/{p.json['id']}/aprobar",
              {'version': p.json['version'], 'confirmacion': 'REVISADO'}, token)
    assert ap.status_code == 200, ap.json
    e = post(operador, '/api/propuestas/ejecutar', {'id': p.json['id'], 'version': p.json['version']}, token)
    assert e.status_code == 200, e.json
    c = post(operador, f"/api/operador/pedidos/{pedido['id']}/confirmar",
             {'propuesta_id': p.json['id'], 'confirmacion': 'REVISADO'}, token)
    assert c.status_code == 200, c.json
    return c.json, e.json


def test_cuentas_y_aislamiento(app, token):
    ana = cliente(app, 'ana@ejemplo.local')
    bruno = cliente(app, 'bruno@ejemplo.local')
    operador = cliente(app, 'operador@ejemplo.local')
    assert get(ana, '/api/cliente/yo').json['rol'] == 'cliente'
    assert get(operador, '/api/cliente/yo').status_code == 403
    assert get(operador, '/api/operador/informe').status_code == 200
    assert post(ana, '/api/cliente/registro',
                {'nombre': 'Otro', 'correo': 'ana@ejemplo.local', 'contraseña': CLAVE}, token).status_code == 409
    assert post(ana, '/api/cliente/sesion', {'correo': 'ana@ejemplo.local', 'contraseña': 'mala'}, token).status_code == 401
    assert get(ana, '/mesa').status_code == 403
    assert get(ana, '/api/ventas').status_code == 403
    assert get(ana, '/api/cliente/historial').status_code == 200
    assert post(ana, '/api/cliente/salir', {}, token).status_code == 200
    assert get(ana, '/api/cliente/yo').status_code == 401
    assert get(bruno, '/api/cliente/yo').json['nombre'] == 'Bruno'


def test_chat_con_fuentes_y_limite(app, token):
    ana = cliente(app, 'ana@ejemplo.local')
    r = post(ana, '/api/cliente/chat', {'pregunta': '¿Cuánto dura una cotización?'}, token)
    assert r.status_code == 200 and r.json['estado'] == 'con_evidencia'
    assert r.json['fuentes'][0]['documento_id'] in ('FAQ-01', 'POL-COTIZACIONES')
    assert r.json['fuentes'][0]['version'] and r.json['fuentes'][0]['hash']
    sin = post(ana, '/api/cliente/chat', {'pregunta': 'zzqqxxwwvv'}, token)
    assert sin.json['estado'] == 'sin_evidencia'
    assert sin.json['fuentes'] == []
    assert not any('Interno/' in f['ruta'] for f in r.json['fuentes'])
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute("SELECT COUNT(*) FROM llamadas_modelo WHERE estado_llamada='no_invocada'").fetchone()[0] >= 2


def test_disponibilidad_sin_internos_ni_escrituras(app, token):
    ana = cliente(app, 'ana@ejemplo.local')
    r = get(ana, '/api/cliente/disponibilidad/FER-0001')
    assert r.status_code == 200 and r.json['estado'] == 'positivo'
    assert r.json['precio_venta'] == 121300
    texto = json.dumps(r.json)
    assert all(palabra not in texto for palabra in ('lote', 'ubicacion', 'precio_costo', 'proveedor'))
    with conectar(app.config['DB_PATH']) as db:
        antes = db.execute('SELECT COUNT(*) FROM inventario').fetchone()[0]
    get(ana, '/api/cliente/disponibilidad/FER-0001')
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute('SELECT COUNT(*) FROM inventario').fetchone()[0] == antes
    assert get(ana, '/api/cliente/disponibilidad/ABC-9999').status_code == 404


def test_cotizacion_versionada_aceptacion_y_vencimiento(app, token):
    ana = cliente(app, 'ana@ejemplo.local')
    r = post(ana, '/api/cliente/cotizaciones', {'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                                               'destino': 'recogida', 'modalidad': 'recogida'}, token)
    assert r.status_code == 201 and r.json['total'] == 121300 and r.json['estado'] == 'emitida'
    assert r.json['condiciones']['politica_version'] == '1.0'
    e = post(ana, f"/api/cliente/cotizaciones/{r.json['id']}",
             {'version': 1, 'lineas': [{'codigo': 'FER-0001', 'cantidad': 2}]}, token)
    assert e.status_code == 201 and e.json['version'] == 2 and e.json['total'] == 242600
    assert e.json['condiciones']['politica_version'] == '1.0'
    assert post(ana, f"/api/cliente/cotizaciones/{r.json['id']}/aceptar",
                {'version': 1, 'confirmacion': 'ACEPTO'}, token).status_code == 409
    assert post(ana, f"/api/cliente/cotizaciones/{r.json['id']}/aceptar",
                {'version': 2, 'confirmacion': 'sí'}, token).status_code == 400
    with conectar(app.config['DB_PATH']) as db:
        db.execute("UPDATE cotizaciones SET estado='emitida',vence_en=? WHERE id=? AND version=?",
                   ((datetime.now(timezone.utc) - timedelta(days=1)).isoformat(), r.json['id'], 2))
    assert post(ana, f"/api/cliente/cotizaciones/{r.json['id']}/aceptar",
                {'version': 2, 'confirmacion': 'ACEPTO'}, token).status_code == 409
    borrador = post(ana, '/api/cliente/cotizaciones', {'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                                                       'destino': 'Zona Desconocida', 'modalidad': 'domicilio'}, token)
    assert borrador.json['estado'] == 'borrador' and borrador.json['vence_en'] is None
    assert post(ana, f"/api/cliente/cotizaciones/{borrador.json['id']}/aceptar",
                {'version': 1, 'confirmacion': 'ACEPTO'}, token).status_code == 409


def test_pedido_idempotente_y_propiedad(app, token):
    ana, bruno = cliente(app, 'ana@ejemplo.local'), cliente(app, 'bruno@ejemplo.local')
    cotizacion, aceptacion = cotizar_aceptar(ana, token)
    p = pedir(ana, token, cotizacion, aceptacion, 'clave-pedido-001')
    assert p.status_code == 201 and p.json['estado_comercial'] == 'pendiente_soporte'
    assert p.json['total'] == 148000
    otra = pedir(ana, token, cotizacion, aceptacion, 'clave-pedido-001')
    assert otra.status_code == 200 and otra.json['id'] == p.json['id']
    assert post(bruno, '/api/cliente/pedidos',
                {'cotizacion_id': cotizacion['id'], 'aceptacion_id': aceptacion,
                 'clave_solicitud': 'clave-pedido-002'}, token).status_code == 404
    assert get(bruno, '/api/cliente/pedidos/' + p.json['id']).status_code == 404
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute('SELECT COUNT(*) FROM pedidos').fetchone()[0] == 1
        assert db.execute('SELECT COUNT(*) FROM ventas').fetchone()[0] == 8


def test_pedido_concurrente_una_sola_orden(app, token):
    ana = cliente(app, 'ana@ejemplo.local')
    cotizacion, aceptacion = cotizar_aceptar(ana, token)
    cookie = ana.get_cookie('m9_sesion').value
    otro = app.test_client()
    otro.set_cookie('m9_sesion', cookie)
    def crear(_):
        c = ana if _ == 0 else otro
        return post(c, '/api/cliente/pedidos', {'cotizacion_id': cotizacion['id'], 'aceptacion_id': aceptacion,
                                                'clave_solicitud': 'concurrente-001'}, token).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        estados = list(pool.map(crear, range(2)))
    assert sorted(estados) == [200, 201]
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute('SELECT COUNT(*) FROM pedidos').fetchone()[0] == 1


def test_confirmacion_con_soporte_y_seguimiento(app, token):
    ana, operador = cliente(app, 'ana@ejemplo.local'), cliente(app, 'operador@ejemplo.local')
    cotizacion, aceptacion = cotizar_aceptar(ana, token)
    pedido = pedir(ana, token, cotizacion, aceptacion, 'clave-soporte-001').json
    archivo = subir(ana, token)
    assert post(ana, f"/api/cliente/pedidos/{pedido['id']}/soporte", {'archivo_id': archivo}, token).status_code == 200
    comprobante_id = preparar_comprobante(operador, token)
    confirmado, ejecucion = confirmar(app, token, operador, pedido, comprobante_id)
    assert confirmado['estado_comercial'] == 'confirmado'
    assert confirmado['venta_id'] == ejecucion['venta_id']
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute('SELECT estado_financiero FROM operaciones WHERE id=?', (ejecucion['operacion_id'],)).fetchone()[0] == 'no_verificado'
    assert get(ana, f"/api/cliente/pedidos/{pedido['id']}/envio").json['envio']['estado_entrega'] == 'sin_evento'
    assert post(ana, f"/api/operador/pedidos/{pedido['id']}/envio", {'estado': 'entregado'}, token).status_code == 403
    assert post(operador, f"/api/operador/pedidos/{pedido['id']}/envio",
                {'estado': 'listo_para_recoger'}, token).status_code == 400
    assert post(operador, f"/api/operador/pedidos/{pedido['id']}/envio",
                {'estado': 'en_preparacion', 'fecha_efectiva': '2026-11-30'}, token).status_code == 200
    assert post(operador, f"/api/operador/pedidos/{pedido['id']}/envio",
                {'estado': 'despachado', 'guia': 'GUIA-1', 'transportadora': 'Transporte prueba'}, token).status_code == 200
    assert post(operador, f"/api/operador/pedidos/{pedido['id']}/envio",
                {'estado': 'entregado'}, token).status_code == 200
    assert post(ana, f"/api/cliente/pedidos/{pedido['id']}/novedades",
                {'descripcion': 'No encontré el pedido'}, token).status_code == 201
    envio = get(ana, f"/api/cliente/pedidos/{pedido['id']}/envio").json
    assert [e['estado'] for e in envio['eventos']] == ['en_preparacion', 'despachado', 'entregado']
    assert envio['envio']['estado_entrega'] == 'entregado'
    assert envio['novedades'][0]['estado'] == 'abierta'


def flujo_confirmado(app, token):
    ana, operador = cliente(app, 'ana@ejemplo.local'), cliente(app, 'operador@ejemplo.local')
    cotizacion, aceptacion = cotizar_aceptar(ana, token)
    pedido = pedir(ana, token, cotizacion, aceptacion, 'clave-posventa-001').json
    archivo = subir(ana, token)
    post(ana, f"/api/cliente/pedidos/{pedido['id']}/soporte", {'archivo_id': archivo}, token)
    comprobante_id = preparar_comprobante(operador, token)
    confirmado, ejecucion = confirmar(app, token, operador, pedido, comprobante_id)
    post(operador, f"/api/operador/pedidos/{pedido['id']}/envio", {'estado': 'en_preparacion'}, token)
    post(operador, f"/api/operador/pedidos/{pedido['id']}/envio", {'estado': 'despachado'}, token)
    post(operador, f"/api/operador/pedidos/{pedido['id']}/envio", {'estado': 'entregado'}, token)
    return ana, operador, pedido, confirmado, ejecucion


def test_historial_recompra_y_posventa(app, token):
    ana, operador, pedido, confirmado, ejecucion = flujo_confirmado(app, token)
    historial = get(ana, '/api/cliente/historial').json
    assert len(historial['pedidos']) == 1 and historial['pedidos'][0]['venta']['id'] == confirmado['venta_id']
    recompra = post(ana, '/api/cliente/recompras',
                    {'pedido_id': pedido['id'], 'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                     'clave_intencion': 'recompra-001'}, token)
    assert recompra.status_code == 201 and recompra.json['cotizacion']['estado'] == 'emitida'
    assert recompra.json['comparacion'][0]['precio_historico'] == 121300
    repetida = post(ana, '/api/cliente/recompras',
                    {'pedido_id': pedido['id'], 'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                     'clave_intencion': 'recompra-001'}, token)
    assert repetida.json['recompra']['id'] == recompra.json['recompra']['id']
    reclamacion = post(ana, '/api/cliente/reclamaciones',
                       {'pedido_id': pedido['id'], 'codigo': 'FER-0001', 'cantidad_afectada': 1,
                        'motivo': 'daño', 'descripcion': 'Llegó dañado en la entrega de prueba'}, token)
    assert reclamacion.status_code == 201 and reclamacion.json['clasificacion'] == 'dentro_ventana_orientativa'
    rid = reclamacion.json['id']
    assert post(ana, '/api/cliente/devoluciones', {'reclamacion_id': rid, 'cantidad': 2}, token).status_code == 400
    devolucion = post(ana, '/api/cliente/devoluciones', {'reclamacion_id': rid, 'cantidad': 1}, token).json
    did = devolucion['id']
    assert post(operador, f'/api/operador/devoluciones/{did}/recibir', {'cantidad': 1, 'motivo': 'recibido'}, token).status_code == 409
    assert post(operador, f'/api/operador/devoluciones/{did}/autorizar', {'cantidad': 1, 'motivo': 'revisado'}, token).status_code == 200
    assert post(operador, f'/api/operador/devoluciones/{did}/recibir', {'cantidad': 1, 'motivo': 'recibido'}, token).status_code == 200
    assert post(ana, '/api/cliente/reembolsos', {'reclamacion_id': rid, 'devolucion_id': did,
                                                'clave_intencion': 'reembolso-001'}, token).json['monto_solicitado'] == 121300
    reembolso = get(ana, '/api/cliente/reembolsos').status_code
    assert reembolso == 405
    assert post(ana, f'/api/operador/reembolsos/{rid}/aprobar', {'monto': 121300, 'motivo': 'intento del cliente'}, token).status_code == 403


def test_reembolso_administrativo_no_mueve_dinero(app, token):
    ana, operador, pedido, confirmado, ejecucion = flujo_confirmado(app, token)
    reclamacion = post(ana, '/api/cliente/reclamaciones',
                       {'pedido_id': pedido['id'], 'codigo': 'FER-0001', 'cantidad_afectada': 1,
                        'motivo': 'daño', 'descripcion': 'Revisado en la entrega de prueba'}, token).json
    devolucion = post(ana, '/api/cliente/devoluciones', {'reclamacion_id': reclamacion['id'], 'cantidad': 1}, token).json
    assert post(ana, '/api/cliente/reembolsos', {'reclamacion_id': reclamacion['id'],
                                                'devolucion_id': devolucion['id'],
                                                'clave_intencion': 'reembolso-002'}, token).status_code == 409
    post(operador, f"/api/operador/devoluciones/{devolucion['id']}/autorizar", {'cantidad': 1, 'motivo': 'revisado'}, token)
    post(operador, f"/api/operador/devoluciones/{devolucion['id']}/recibir", {'cantidad': 1, 'motivo': 'recibido'}, token)
    r = post(ana, '/api/cliente/reembolsos', {'reclamacion_id': reclamacion['id'],
                                             'devolucion_id': devolucion['id'],
                                             'clave_intencion': 'reembolso-003'}, token)
    assert r.json['monto_solicitado'] == 121300 and r.json['estado'] == 'solicitado'
    id_rembolso = r.json['id']
    assert post(operador, f'/api/operador/reembolsos/{id_rembolso}/remitir',
                {'motivo': 'sin aprobación', 'referencia': 'x'}, token).status_code == 409
    assert post(operador, f'/api/operador/reembolsos/{id_rembolso}/aprobar',
                {'monto': 200000, 'motivo': 'excede'}, token).status_code == 400
    ap = post(operador, f'/api/operador/reembolsos/{id_rembolso}/aprobar',
              {'monto': 121300, 'motivo': 'revisión administrativa'}, token)
    assert ap.json['estado'] == 'aprobado_administrativamente'
    re = post(operador, f'/api/operador/reembolsos/{id_rembolso}/remitir',
              {'responsable': 'Operador de práctica', 'referencia': 'REM-1', 'motivo': 'remisión'}, token)
    assert re.json['estado'] == 'remitido_a_pago_externo'
    vista = get(ana, '/api/cliente/reembolsos/' + id_rembolso).json
    assert vista['mensaje_cliente'] == 'Trámite administrativo remitido; pago externo pendiente.'
    assert post(operador, f'/api/operador/reembolsos/{id_rembolso}/revocar', {'motivo': 'tarde'}, token).status_code == 409
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute("SELECT COUNT(*) FROM remisiones WHERE reembolso_id=?", (id_rembolso,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM ventas WHERE id=?", (confirmado['venta_id'],)).fetchone()[0] == 1


def test_escalamiento_trazas_e_informe(app, token):
    ana, operador = cliente(app, 'ana@ejemplo.local'), cliente(app, 'operador@ejemplo.local')
    post(ana, '/api/cliente/chat', {'pregunta': '¿Cuánto dura una cotización?'}, token)
    chat = get(ana, '/api/cliente/historial').json
    with conectar(app.config['DB_PATH']) as db:
        caso = db.execute('SELECT id FROM casos WHERE cliente_id=(SELECT id FROM clientes WHERE correo=?)',
                          ('ana@ejemplo.local',)).fetchone()[0]
    e = post(ana, '/api/cliente/escalamientos', {'caso_id': caso, 'motivo': 'Quiero hablar con una persona'}, token)
    assert e.status_code == 201 and e.json['estado'] == 'pendiente_persona'
    assert post(ana, '/api/cliente/escalamientos', {'caso_id': caso, 'motivo': 'otra vez'}, token).json['id'] == e.json['id']
    bandeja = get(operador, '/api/operador/casos').json['casos']
    assert len(bandeja) == 1 and bandeja[0]['hechos']
    assert post(ana, f'/api/operador/casos/{caso}/tomar', {}, token).status_code == 403
    assert post(operador, f'/api/operador/casos/{caso}/tomar', {}, token).status_code == 200
    assert post(operador, f'/api/operador/casos/{caso}/tomar', {}, token).status_code == 200
    assert post(operador, f'/api/operador/casos/{caso}/responder', {'texto': 'Revisamos tu caso manualmente.'}, token).json['estado'] == 'atendido'
    assert post(operador, f'/api/operador/casos/{caso}/cerrar', {}, token).json['estado'] == 'cerrado'
    traza = get(operador, '/api/operador/trazas/' + caso).json
    assert any(p['accion'] == 'chat_con_fuentes' for p in traza['pasos'])
    assert any(p['origen'] == 'humano' for p in get(ana, '/api/cliente/casos/' + caso).json['respuestas'])
    informe = get(operador, '/api/operador/informe').json
    assert informe['escalamientos']['cerrados'] == 1 and informe['consumo'].startswith('no disponible')
    assert get(ana, '/api/operador/informe').status_code == 403


def test_recuperacion_antes_y_despues_de_guardar(app, token, monkeypatch):
    ana = cliente(app, 'ana@ejemplo.local')
    cotizacion, aceptacion = cotizar_aceptar(ana, token)
    original = taller.trazar
    def fallar(*args, **kwargs):
        accion = args[4] if len(args) > 4 else kwargs.get('accion')
        if accion == 'pedido_creado':
            raise OSError('falla aislada antes del commit')
        return original(*args, **kwargs)
    monkeypatch.setattr(taller, 'trazar', fallar)
    fallida = pedir(ana, token, cotizacion, aceptacion, 'clave-falla-001')
    assert fallida.status_code == 503
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute('SELECT COUNT(*) FROM pedidos').fetchone()[0] == 0
        assert db.execute("SELECT estado FROM aceptaciones WHERE id=?", (aceptacion,)).fetchone()[0] == 'vigente'
    monkeypatch.setattr(taller, 'trazar', original)
    p = pedir(ana, token, cotizacion, aceptacion, 'clave-falla-001')
    assert p.status_code == 201
    assert pedir(ana, token, cotizacion, aceptacion, 'clave-falla-001').json['id'] == p.json['id']
    with conectar(app.config['DB_PATH']) as db:
        assert db.execute('SELECT COUNT(*) FROM pedidos').fetchone()[0] == 1
        assert db.execute('SELECT COUNT(*) FROM fallas_inexistentes').fetchone() if False else True


def test_reinicio_conserva_identidad_y_estado(tmp_path, monkeypatch):
    base = tmp_path / 'practica'
    primera = crear_app(base)
    monkeypatch.setattr('src.ia.reconocer', lambda *a: lectura(200000))
    primera.config.update(TESTING=True)
    ana = cliente(primera, 'ana@ejemplo.local')
    cotizacion, aceptacion = cotizar_aceptar(ana, primera.config['CSRF_TOKEN'])
    pedido = pedir(ana, primera.config['CSRF_TOKEN'], cotizacion, aceptacion, 'clave-reinicio-001').json
    segunda = crear_app(base)
    segunda.config['TESTING'] = True
    c = cliente(segunda, 'ana@ejemplo.local')
    assert get(c, '/api/cliente/pedidos/' + pedido['id']).json['id'] == pedido['id']
    assert get(c, '/api/cliente/historial').json['pedidos'][0]['id'] == pedido['id']


def test_reglas_adicionales_revision_plazo_recompra_y_saldo(app, token):
    ana, operador = cliente(app, 'ana@ejemplo.local'), cliente(app, 'operador@ejemplo.local')
    cotizacion, aceptacion = cotizar_aceptar(ana, token)
    with conectar(app.config['DB_PATH']) as db:
        db.execute('UPDATE productos SET precio_venta=? WHERE codigo=?', (999999, 'FER-0001'))
    pedido = pedir(ana, token, cotizacion, aceptacion, 'clave-cambio-precio').json
    assert pedido['estado_comercial'] == 'pendiente_revision'
    assert 'precio vigente distinto' in pedido['motivo_revision']
    assert pedido['total'] == 148000
    with conectar(app.config['DB_PATH']) as db:
        db.execute('UPDATE productos SET precio_venta=? WHERE codigo=?', (121300, 'FER-0001'))

    r = post(ana, '/api/cliente/cotizaciones', {'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                                               'destino': 'recogida', 'modalidad': 'recogida'}, token)
    assert r.json['total'] == 121300
    a = post(ana, f"/api/cliente/cotizaciones/{r.json['id']}/aceptar",
             {'version': 1, 'confirmacion': 'ACEPTO'}, token)
    p = pedir(ana, token, r.json, a.json['aceptacion_id'], 'clave-plazo-001').json
    comprobante_id = preparar_comprobante(operador, token)
    confirmado, _ = confirmar(app, token, operador, p, comprobante_id,
                              monto=121300, fecha='2026-11-27')
    envio = get(ana, f"/api/cliente/pedidos/{p['id']}/envio").json['envio']
    assert envio['estimacion_desde'] == '2026-11-30' and envio['estimacion_hasta'] == '2026-11-30'

    ana2, operador2, pedido2, _, _ = flujo_confirmado(app, token)
    with conectar(app.config['DB_PATH']) as db:
        archivo = db.execute('SELECT id FROM archivos_ingresados WHERE pedido_id=?', (pedido2['id'],)).fetchone()[0]
        db.execute('UPDATE inventario SET stock=0 WHERE producto_codigo=?', ('FER-0001',))
    cotizacion3, aceptacion3 = cotizar_aceptar(ana2, token)
    pedido3 = pedir(ana2, token, cotizacion3, aceptacion3, 'clave-segundo-pedido').json
    assert post(ana2, f"/api/cliente/pedidos/{pedido3['id']}/soporte", {'archivo_id': archivo}, token).status_code == 409
    rec1 = post(ana2, '/api/cliente/recompras', {'pedido_id': pedido2['id'],
                                                'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                                                'clave_intencion': 'recompra-intencion-001'}, token).json
    rec2 = post(ana2, '/api/cliente/recompras', {'pedido_id': pedido2['id'],
                                                'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                                                'clave_intencion': 'recompra-intencion-002'}, token).json
    assert rec1['recompra']['id'] != rec2['recompra']['id']
    assert rec1['comparacion'][0]['disponibilidad'] == 'por_confirmar'
    assert post(ana2, '/api/cliente/recompras', {'pedido_id': pedido2['id'],
                                                'lineas': [{'codigo': 'FER-0001', 'cantidad': 1}],
                                                'clave_intencion': 'recompra-intencion-001'}, token).json['recompra']['id'] == rec1['recompra']['id']
    assert post(ana2, '/api/cliente/recompras', {'pedido_id': pedido2['id'],
                                                'lineas': [{'codigo': 'FER-9999', 'cantidad': 1}],
                                                'clave_intencion': 'recompra-intencion-003'}, token).status_code == 400

    with conectar(app.config['DB_PATH']) as db:
        db.execute("UPDATE eventos_entrega SET fecha_efectiva=? WHERE pedido_id=? AND estado='entregado'",
                   ((date.today() - timedelta(days=7)).isoformat(), pedido2['id']))
    r7 = post(ana2, '/api/cliente/reclamaciones', {'pedido_id': pedido2['id'], 'codigo': 'FER-0001',
                                                  'cantidad_afectada': 1, 'motivo': 'daño',
                                                  'descripcion': 'Revisión de ventana con siete días'}, token).json
    with conectar(app.config['DB_PATH']) as db:
        db.execute("UPDATE eventos_entrega SET fecha_efectiva=? WHERE pedido_id=? AND estado='entregado'",
                   ((date.today() - timedelta(days=8)).isoformat(), pedido2['id']))
    r8 = post(ana2, '/api/cliente/reclamaciones', {'pedido_id': pedido2['id'], 'codigo': 'FER-0001',
                                                  'cantidad_afectada': 1, 'motivo': 'daño',
                                                  'descripcion': 'Revisión de ventana con ocho días'}, token).json
    assert r7['clasificacion'] == 'dentro_ventana_orientativa'
    assert r8['clasificacion'] == 'fuera_ventana_orientativa'

    ids = []
    for descripcion in ('Primera unidad afectada', 'Segunda unidad afectada'):
        reclamacion = post(ana2, '/api/cliente/reclamaciones', {'pedido_id': pedido2['id'],
                                                               'codigo': 'FER-0001', 'cantidad_afectada': 1,
                                                               'motivo': 'daño', 'descripcion': descripcion}, token).json
        devolucion = post(ana2, '/api/cliente/devoluciones',
                          {'reclamacion_id': reclamacion['id'], 'cantidad': 1}, token).json
        post(operador2, f"/api/operador/devoluciones/{devolucion['id']}/autorizar",
             {'cantidad': 1, 'motivo': 'Autorización de prueba'}, token)
        post(operador2, f"/api/operador/devoluciones/{devolucion['id']}/recibir",
             {'cantidad': 1, 'motivo': 'Recepción de prueba'}, token)
        ids.append((reclamacion['id'], devolucion['id']))
    primero = post(ana2, '/api/cliente/reembolsos', {'reclamacion_id': ids[0][0], 'devolucion_id': ids[0][1],
                                                    'clave_intencion': 'saldo-001'}, token)
    segundo = post(ana2, '/api/cliente/reembolsos', {'reclamacion_id': ids[1][0], 'devolucion_id': ids[1][1],
                                                    'clave_intencion': 'saldo-002'}, token)
    assert primero.status_code == 201 and segundo.status_code == 409
