"""Punto de entrada del módulo 9. Las capacidades nuevas se construyen en el taller.

No conecta automáticamente notas a un modelo ni fabrica datos operacionales.
"""
from flask import Blueprint, abort, jsonify, render_template, send_file
from .db import ROOT

BASE_COMMIT = '096d8fe37259a4c5d363c6eb666dc2976e6d0bc9'
ETAPAS = [
    ('0', 'Comprobar la base', 'Abrir la aplicación, consultar datos y ejecutar las pruebas.', 'implementado'),
    ('1', 'Cuentas e identidad', 'Construir registro, acceso, cierre de sesión y permisos por cliente.', 'implementado'),
    ('2', 'Conocimiento en Obsidian', 'Recuperar fragmentos del vault y responder con fuentes.', 'implementado'),
    ('3', 'Disponibilidad', 'Consultar existencias, fechas y datos desconocidos sin reservar.', 'implementado'),
    ('4', 'Cotizaciones', 'Calcular y emitir un documento completo con aceptación de versión.', 'implementado'),
    ('5', 'Pedidos', 'Transformar una aceptación en una orden única y revisable.', 'implementado'),
    ('6', 'Confirmar por soporte', 'Relacionar el pedido con la revisión y operación heredada.', 'implementado'),
    ('7', 'Entregas', 'Registrar preparación, despacho, recogida y novedades.', 'implementado'),
    ('8', 'Historial y recompra', 'Consultar compras propias y preparar una cotización nueva.', 'implementado'),
    ('9', 'Reclamaciones y devoluciones', 'Guardar evidencias y decisiones sobre cantidades.', 'implementado'),
    ('10', 'Reembolso administrativo', 'Evaluar el expediente y reservar saldo sin mover dinero.', 'implementado'),
    ('11', 'Atención humana', 'Asignar y retomar el mismo caso con su contexto.', 'implementado'),
    ('12', 'Trazas y métricas', 'Reconstruir el recorrido y medir resultados y consumo disponible.', 'implementado'),
    ('13', 'Recuperación', 'Provocar fallas aisladas y continuar sin efectos duplicados.', 'implementado'),
    ('14', 'Preparar la entrega', 'Documentar y demostrar recorridos, pruebas y pendientes.', 'implementado'),
]

RUTAS_PENDIENTES = []


def registrar_modulo9(app, token):
    bp = Blueprint('modulo9', __name__)

    @bp.get('/construccion')
    def construccion():
        return render_template('construccion.html', etapas=ETAPAS, csrf_token=token)

    @bp.get('/materiales/<nombre>')
    def material(nombre):
        permitidos = {
            'taller': 'modulo-9-taller.md',
            'politicas': 'modulo-9-politicas-y-datos.md',
            'casos': 'modulo-9-casos-y-evidencias.md',
        }
        if nombre not in permitidos:
            abort(404, description='No existe ese material.')
        return send_file(ROOT/'docs/modulo-9'/permitidos[nombre],
                         as_attachment=True, download_name=permitidos[nombre],
                         mimetype='text/markdown; charset=utf-8')

    @bp.get('/api/modulo-9/estado')
    def estado():
        return jsonify(
            nombre='Módulo 9', tipo='taller_construido', base_commit=BASE_COMMIT,
            autenticacion_clientes=True, chat_cliente_con_vault=True,
            origen_ia='recuperacion_determinista_sin_llamadas_de_pago',
            almacenamiento='SQLite y archivos locales',
            etapas=[dict(numero=n, nombre=t, descripcion=d, estado=e) for n,t,d,e in ETAPAS],
        )

    def pendiente(etapa, capacidad):
        def responder(**_):
            return jsonify(error='Esta capacidad se construye durante el taller.',
                           codigo='capacidad_pendiente', capacidad=capacidad,
                           etapa=etapa, implementado=False), 501
        return responder

    for ruta, metodo, etapa, capacidad in RUTAS_PENDIENTES:
        bp.add_url_rule(ruta, endpoint='pendiente_'+capacidad,
                        view_func=pendiente(etapa, capacidad), methods=[metodo])
    app.register_blueprint(bp)
