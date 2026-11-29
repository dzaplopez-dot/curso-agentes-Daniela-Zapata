from efy import db, repository
from efy.agent import AYUDA
from efy.repository import HerramientaError
from efy.texto import normalizar


def test_normalizacion_de_familias():
    assert normalizar("Aromática") == normalizar("AROMATICA")
    assert normalizar("FLORAL-MADEROSA") == "FLORAL MADEROSA"
    assert normalizar("Fougére") == normalizar("FOUGERE")


def test_catalogo_carga_las_80_referencias(agente):
    filas = repository.listar_todo()
    assert len(filas) == 80
    assert len({f["codigo"] for f in filas}) == 80
    assert {f["genero"] for f in filas} == {"F", "M", "U"}
    assert all(f["ml"] == 65 for f in filas)
    assert all(float(f["precio"]) == 40000 for f in filas)
    assert all(f["stock"] == 10 for f in filas)


def test_caso_normal_con_desambiguacion_y_confirmacion(agente):
    respuesta = agente.responder("u1", "busco algo como sauvage para hombre", "m1")
    assert "3859" in respuesta
    assert "2069" in respuesta
    assert "65 ml" in respuesta
    assert "$40.000" in respuesta

    respuesta = agente.responder("u1", "3859", "m2")
    assert "Borrador #" in respuesta
    assert "Todavía no se descontó stock" in respuesta

    respuesta = agente.responder("u1", "si", "m3")
    assert "confirmado" in respuesta
    assert "Stock restante de 3859: 9" in respuesta


def test_dato_ambiguo_pregunta_en_vez_de_adivinar(agente):
    respuesta = agente.responder("u2", "quiero chance", "m1")
    assert "893" in respuesta
    assert "3647" in respuesta
    assert "Responde con el código" in respuesta


def test_sin_coincidencia_no_inventa(agente):
    respuesta = agente.responder("u3", "quiero baccarat rouge", "m1")
    assert "No manejamos inspirado en" in respuesta
    assert "BACCARAT ROUGE" in respuesta
    assert repository.pedidos() == []


def test_dato_faltante_pide_contexto(agente):
    respuesta = agente.responder("u4", "algo rico", "m1")
    assert "necesito un poco más de contexto" in respuesta
    assert repository.pedidos() == []


def test_mensaje_repetido_no_duplica(agente):
    primera = agente.responder("u5", "dos unidades de 440", "m1")
    segunda = agente.responder("u5", "dos unidades de 440", "m1")
    assert "Borrador #" in primera
    assert "No lo dupliqué" in segunda
    pedidos = repository.pedidos()
    assert len(pedidos) == 1
    assert pedidos[0]["cantidad"] == 2


def test_falla_de_herramienta_no_anuncia_exito(agente, monkeypatch):
    def caido(*args, **kwargs):
        raise HerramientaError("catalogo_no_disponible", "simulado")

    monkeypatch.setattr(repository, "buscar", caido)
    respuesta = agente.responder("u6", "algo como sauvage", "m1")
    assert "No pude consultar el catálogo" in respuesta
    assert repository.pedidos() == []


def test_doble_confirmacion_no_descuenta_dos_veces(agente):
    agente.responder("u7", "3859", "m1")
    agente.responder("u7", "si", "m2")
    respuesta = agente.responder("u7", "si", "m3")
    assert "ya estaba confirmado" in respuesta
    assert repository.ver_stock("3859") == 9


def test_cancelar_no_descuenta_stock(agente):
    agente.responder("u8", "3859", "m1")
    respuesta = agente.responder("u8", "no", "m2")
    assert "cancelado" in respuesta
    assert repository.ver_stock("3859") == 10


def test_unisex_limitado_ofrece_alternativas(agente):
    respuesta = agente.responder("u9", "unisex floral", "m1")
    assert "No tenemos referencias unisex" in respuesta
    assert "Responde con el código" in respuesta


def test_busqueda_por_casa(agente):
    respuesta = agente.responder("u10", "algo de christian dior", "m1")
    assert "3859" in respuesta
    assert "2069" in respuesta
    assert "718" in respuesta


def test_carrito_dos_referencias_se_confirma_una_sola_vez(agente):
    assert "Borrador #" in agente.responder("u11", "3859", "m1")
    respuesta = agente.responder("u11", "2069", "m2")
    assert "3859" in respuesta
    assert "2069" in respuesta
    assert "$80.000" in respuesta

    respuesta = agente.responder("u11", "si", "m3")
    assert "Pedido #" in respuesta
    assert "confirmado" in respuesta
    assert "Stock restante de 3859: 9" in respuesta
    assert "Stock restante de 2069: 9" in respuesta

    pedidos = repository.pedidos()
    assert len(pedidos) == 1
    assert pedidos[0]["unidades"] == 2
    assert pedidos[0]["total"] == 80000
    assert len(pedidos[0]["items"]) == 2


def test_carrito_ver_carrito(agente):
    agente.responder("u12", "3859", "m1")
    agente.responder("u12", "dos unidades de 440", "m2")
    respuesta = agente.responder("u12", "ver carrito", "m3")
    assert "Carrito del pedido" in respuesta
    assert "3859" in respuesta
    assert "440" in respuesta
    assert "$120.000" in respuesta


def test_carrito_muestra_el_ultimo_pedido_confirmado(agente):
    agente.responder("u24", "2398 y 612", "m1")
    agente.responder("u24", "si", "m2")
    respuesta = agente.responder("u24", "/carrito", "m3")
    assert "Último pedido confirmado #" in respuesta
    assert "2398" in respuesta
    assert "612" in respuesta
    assert "$80.000" in respuesta
    assert "ya descontó stock" in respuesta


def test_carrito_cancelacion_cancela_todas_las_lineas(agente):
    agente.responder("u13", "3859", "m1")
    agente.responder("u13", "2069", "m2")
    respuesta = agente.responder("u13", "no", "m3")
    assert "cancelado" in respuesta
    assert repository.ver_stock("3859") == 10
    assert repository.ver_stock("2069") == 10
    assert all(p["estado"] == "cancelado" for p in repository.pedidos())


def test_carrito_stock_insuficiente_no_confirma_nada(agente):
    agente.responder("u14", "3859", "m1")
    agente.responder("u14", "2069", "m2")
    with db.conectar() as con:
        con.execute("UPDATE perfumes SET stock = 0 WHERE codigo = '2069'")

    respuesta = agente.responder("u14", "si", "m3")
    assert "stock" in respuesta.lower()
    assert repository.ver_stock("3859") == 10
    assert all(p["estado"] == "borrador" for p in repository.pedidos())


def test_carrito_varios_codigos_en_un_solo_mensaje(agente):
    respuesta = agente.responder("u15", "3603 y 2398", "m1")
    assert "3603" in respuesta
    assert "2398" in respuesta
    assert "$80.000" in respuesta
    assert "Todavía no se descontó stock" in respuesta

    respuesta = agente.responder("u15", "ver carrito", "m2")
    assert "3603" in respuesta
    assert "2398" in respuesta

    respuesta = agente.responder("u15", "si", "m3")
    assert "confirmado" in respuesta
    assert "Stock restante de 3603: 9" in respuesta
    assert "Stock restante de 2398: 9" in respuesta

    pedidos = repository.pedidos()
    assert len(pedidos) == 1
    assert [item["codigo"] for item in pedidos[0]["items"]] == ["3603", "2398"]


def test_carrito_cantidades_por_codigo_en_un_mensaje(agente):
    respuesta = agente.responder("u16", "dos unidades de 3603 y 2398", "m1")
    assert "2 × 3603" in respuesta
    assert "1 × 2398" in respuesta
    assert "$120.000" in respuesta


def test_carrito_mensaje_multiple_no_se_duplica(agente):
    agente.responder("u17", "3603 y 2398", "m1")
    respuesta = agente.responder("u17", "3603 y 2398", "m1")
    assert "No lo dupliqué" in respuesta
    assert repository.pedidos()[0]["unidades"] == 2


def test_carrito_codigo_inexistente_no_agrega_nada(agente):
    respuesta = agente.responder("u18", "3603 y 9999", "m1")
    assert "No encontré esa referencia" in respuesta
    assert repository.pedidos() == []


def test_bienvenida_del_asesor_especializado():
    assert "asesor especializado de EFY Perfumería" in AYUDA
    assert "revela tu esencia" in AYUDA
    assert "/perfil" in AYUDA
    assert "por qué encaja" not in AYUDA


def test_busqueda_muestra_opciones_reales(agente):
    respuesta = agente.responder("u19", "amaderado para hombre", "m1")
    assert "3725" in respuesta
    assert "65 ml" in respuesta
    assert "Coincide por:" not in respuesta


def test_preferencias_recomendacion_y_perfil(agente):
    agente.responder("u20", "amaderado para hombre", "m1")
    perfil = repository.preferencias("u20")
    assert perfil["genero"] == "M"
    assert "MADEROSA" in perfil["familias"]

    respuesta = agente.responder("u20", "para mi", "m2")
    assert "según tu perfil" in respuesta
    assert "3725" in respuesta
    assert "Coincide por:" not in respuesta

    perfil_respuesta = agente.responder("u20", "mi perfil", "m3")
    assert "Tu perfil en EFY" in perfil_respuesta
    assert "Maderosa" in perfil_respuesta
    assert "hombre" in perfil_respuesta


def test_confirmacion_guarda_preferencias(agente):
    agente.responder("u21", "3859", "m1")
    agente.responder("u21", "si", "m2")
    perfil = repository.preferencias("u21")
    assert perfil["genero"] == "M"
    assert "AROMATICA" in perfil["familias"]
    assert "CHRISTIAN DIOR" in perfil["casas"]
    assert "SAUVAGE" in perfil["inspiraciones"]


def test_carrito_editable_quitar_y_cambiar_cantidad(agente):
    agente.responder("u22", "3603 y dos unidades de 2398", "m1")

    quitado = agente.responder("u22", "quitar 3603", "m2")
    assert "Quité 3603" in quitado
    assert "2 × 2398" in quitado
    assert "× 3603" not in quitado

    cambiado = agente.responder("u22", "cambiar 2398 a 3", "m3")
    assert "3 × 2398" in cambiado
    assert "$120.000" in cambiado
    assert "Coincide por:" not in cambiado

    readd = agente.responder("u22", "390", "m4")
    assert "3 × 2398" in readd
    assert "1 × 390" in readd
    assert "$160.000" in readd

    sin_2398 = agente.responder("u22", "quitar 2398", "m5")
    assert "× 2398" not in sin_2398
    assert "1 × 390" in sin_2398

    vacio = agente.responder("u22", "quitar 390", "m6")
    assert "carrito quedó vacío" in vacio
    assert repository.pedidos() == []


def test_cambiar_referencia_ausente_en_carrito(agente):
    agente.responder("u23", "3603", "m1")
    respuesta = agente.responder("u23", "cambiar 2398 a 2", "m2")
    assert "no está en tu carrito" in respuesta


def test_borrador_no_compromete_mas_stock_del_disponible(agente):
    agente.responder("u25", "cinco unidades de 3859", "m1")
    agente.responder("u25", "cinco unidades de 3859", "m2")
    respuesta = agente.responder("u25", "1 unidad de 3859", "m3")
    assert "stock" in respuesta.lower()
    assert repository.ver_carrito("u25")["unidades"] == 10
    assert repository.ver_stock("3859") == 10
