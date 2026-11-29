import json
from datetime import datetime, timezone

from . import config, db
from .texto import normalizar


class HerramientaError(Exception):
    def __init__(self, motivo, detalle=None):
        super().__init__(motivo)
        self.motivo = motivo
        self.detalle = detalle


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _filas(con):
    return [dict(r) for r in con.execute("SELECT * FROM perfumes WHERE activo = 1")]


def listar_todo():
    try:
        with db.conectar() as con:
            return _filas(con)
    except db.error_db() as exc:
        raise HerramientaError("catalogo_no_disponible", str(exc)) from exc


def nombres_conocidos():
    return sorted({f["inspirado_en"] for f in listar_todo()})


def casas_conocidas():
    return sorted({f["casa"] for f in listar_todo()})


def buscar(inspirado=None, casa=None, familia=None, genero=None, limite=6):
    filas = listar_todo()
    if genero:
        filas = [f for f in filas if f["genero"] == genero]
    if familia:
        objetivo = normalizar(familia)
        filas = [f for f in filas if normalizar(f["familia_base"]) == objetivo]
    if casa:
        filas = [f for f in filas if normalizar(casa) in normalizar(f["casa"])]
    if inspirado:
        filas = [f for f in filas if normalizar(inspirado) in normalizar(f["inspirado_en"])]
    filas.sort(key=lambda f: (f["inspirado_en"], f["codigo"]))
    return filas[:limite]


def ficha(codigo):
    try:
        with db.conectar() as con:
            row = con.execute(
                "SELECT * FROM perfumes WHERE codigo = ? AND activo = 1", (str(codigo),)
            ).fetchone()
    except db.error_db() as exc:
        raise HerramientaError("catalogo_no_disponible", str(exc)) from exc
    return dict(row) if row else None


def ver_stock(codigo):
    p = ficha(codigo)
    if not p:
        raise HerramientaError("referencia_no_existe", str(codigo))
    return p["stock"]


def stock_bajo(umbral=None):
    umbral = config.STOCK_BAJO if umbral is None else umbral
    filas = [f for f in listar_todo() if f["stock"] <= umbral]
    filas.sort(key=lambda f: f["stock"])
    return filas


def _sesion(con, chat_id):
    row = con.execute("SELECT * FROM sesiones WHERE chat_id = ?", (chat_id,)).fetchone()
    return dict(row) if row else None


def _guardar_sesion(con, chat_id, pedido_id):
    con.execute(
        """
        INSERT INTO sesiones (chat_id, pedido_id, actualizado_en) VALUES (?, ?, ?)
        ON CONFLICT (chat_id) DO UPDATE SET pedido_id = excluded.pedido_id,
                                            actualizado_en = excluded.actualizado_en
        """,
        (chat_id, pedido_id, _ahora()),
    )


def _insertar_pedido(con, chat_id, codigo, cantidad, msg_id, grupo_id):
    sql = (
        "INSERT INTO pedidos (grupo_id, chat_id, codigo, cantidad, msg_id, creado_en) "
        "VALUES (?, ?, ?, ?, ?, ?)"
    )
    params = (grupo_id, chat_id, str(codigo), cantidad, str(msg_id), _ahora())
    if con.dialecto == "postgres":
        return con.execute(sql + " RETURNING id", params).fetchone()["id"]
    return con.execute(sql, params).lastrowid


def _raiz(con, pedido_id):
    row = con.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    return dict(row) if row else None


def _filas_por_grupo(con, grupo_id):
    return [
        dict(r)
        for r in con.execute("SELECT * FROM pedidos WHERE grupo_id = ? ORDER BY id", (grupo_id,))
    ]


def _filas_grupo(con, pedido_id):
    raiz = _raiz(con, pedido_id)
    if not raiz:
        return []
    return _filas_por_grupo(con, raiz["grupo_id"] or raiz["id"])


def _filas_sesion(con, chat_id):
    sesion = _sesion(con, chat_id)
    if not sesion or not sesion["pedido_id"]:
        return []
    raiz = _raiz(con, sesion["pedido_id"])
    if raiz:
        return _filas_por_grupo(con, raiz["grupo_id"] or raiz["id"])
    return _filas_por_grupo(con, sesion["pedido_id"])


def _carrito(con, filas):
    if not filas:
        return None
    items = []
    total = 0.0
    for fila in filas:
        p = con.execute("SELECT * FROM perfumes WHERE codigo = ?", (fila["codigo"],)).fetchone()
        perfume = dict(p) if p else {}
        precio = float(perfume.get("precio") or 0)
        items.append(
            {
                "codigo": fila["codigo"],
                "cantidad": int(fila["cantidad"]),
                "inspirado_en": perfume.get("inspirado_en", ""),
                "casa": perfume.get("casa", ""),
                "familia_raw": perfume.get("familia_raw", ""),
                "familia_base": perfume.get("familia_base", ""),
                "genero": perfume.get("genero", ""),
                "ml": perfume.get("ml", config.ML_DEFECTO),
                "precio": precio,
                "stock": perfume.get("stock", 0),
            }
        )
        total += precio * int(fila["cantidad"])
    return {
        "pedido_id": int(filas[0]["id"]),
        "estado": filas[0]["estado"],
        "items": items,
        "total": total,
        "unidades": sum(item["cantidad"] for item in items),
    }


def ver_carrito(chat_id):
    try:
        with db.conectar() as con:
            carrito = _carrito(con, _filas_sesion(con, chat_id))
            if carrito and carrito["estado"] in {"borrador", "confirmado"}:
                return carrito

            recientes = [
                dict(r)
                for r in con.execute(
                    "SELECT * FROM pedidos WHERE chat_id = ? AND estado = 'confirmado' "
                    "ORDER BY id DESC",
                    (chat_id,),
                )
            ]
            if recientes:
                grupo_id = recientes[0]["grupo_id"] or recientes[0]["id"]
                return _carrito(con, _filas_por_grupo(con, grupo_id))

            raise HerramientaError("sin_borrador")
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def crear_borrador(chat_id, codigo, cantidad, msg_id):
    cantidad = max(1, int(cantidad or 1))
    try:
        with db.conectar() as con:
            p = con.execute(
                "SELECT * FROM perfumes WHERE codigo = ? AND activo = 1", (str(codigo),)
            ).fetchone()
            if not p:
                raise HerramientaError("referencia_no_existe", str(codigo))

            previo = con.execute(
                "SELECT * FROM pedidos WHERE chat_id = ? AND msg_id = ?",
                (chat_id, str(msg_id)),
            ).fetchone()
            if previo:
                filas = _filas_grupo(con, previo["id"])
                _guardar_sesion(con, chat_id, filas[0]["id"])
                return {"duplicado": True, "carrito": _carrito(con, filas)}

            sesion = _sesion(con, chat_id)
            raiz = None
            if sesion and sesion["pedido_id"]:
                candidato = _raiz(con, sesion["pedido_id"])
                if candidato and candidato["estado"] == "borrador":
                    raiz = candidato

            actuales = (
                _filas_por_grupo(con, raiz["grupo_id"] or raiz["id"]) if raiz else []
            )
            reservado = sum(
                int(f["cantidad"]) for f in actuales if f["codigo"] == str(codigo)
            )
            if int(p["stock"]) < cantidad + reservado:
                raise HerramientaError(
                    "stock_insuficiente", f"{p['stock']} < {cantidad + reservado}"
                )

            if raiz is None:
                pedido_id = _insertar_pedido(con, chat_id, codigo, cantidad, msg_id, None)
                con.execute("UPDATE pedidos SET grupo_id = ? WHERE id = ?", (pedido_id, pedido_id))
                raiz = _raiz(con, pedido_id)
            else:
                _insertar_pedido(
                    con, chat_id, codigo, cantidad, msg_id, raiz["grupo_id"] or raiz["id"]
                )

            _guardar_sesion(con, chat_id, raiz["id"])
            return {"duplicado": False, "carrito": _carrito(con, _filas_grupo(con, raiz["id"]))}
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def confirmar(chat_id):
    try:
        with db.conectar() as con:
            sesion = _sesion(con, chat_id)
            if not sesion or not sesion["pedido_id"]:
                raise HerramientaError("sin_borrador")
            filas = _filas_grupo(con, sesion["pedido_id"])
            carrito = _carrito(con, filas)
            if not carrito:
                raise HerramientaError("sin_borrador")
            if carrito["estado"] == "confirmado":
                return {"estado": "ya_confirmado", "carrito": carrito}
            if carrito["estado"] == "cancelado":
                raise HerramientaError("pedido_cancelado")

            for item in carrito["items"]:
                cur = con.execute(
                    "UPDATE perfumes SET stock = stock - ? WHERE codigo = ? AND stock >= ?",
                    (item["cantidad"], item["codigo"], item["cantidad"]),
                )
                if cur.rowcount == 0:
                    raise HerramientaError("stock_insuficiente", item["codigo"])

            marcadores = ",".join("?" for _ in filas)
            con.execute(
                f"UPDATE pedidos SET estado = 'confirmado' WHERE id IN ({marcadores})",
                [f["id"] for f in filas],
            )
            restantes = {}
            for item in carrito["items"]:
                p = con.execute(
                    "SELECT stock FROM perfumes WHERE codigo = ?", (item["codigo"],)
                ).fetchone()
                restantes[item["codigo"]] = int(p["stock"])
            carrito["estado"] = "confirmado"
            return {"estado": "confirmado", "carrito": carrito, "stock_restante": restantes}
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def cancelar(chat_id):
    try:
        with db.conectar() as con:
            sesion = _sesion(con, chat_id)
            if not sesion or not sesion["pedido_id"]:
                raise HerramientaError("sin_borrador")
            filas = _filas_grupo(con, sesion["pedido_id"])
            if not filas:
                raise HerramientaError("sin_borrador")
            marcadores = ",".join("?" for _ in filas)
            con.execute(
                f"UPDATE pedidos SET estado = 'cancelado' WHERE id IN ({marcadores})",
                [f["id"] for f in filas],
            )
            _guardar_sesion(con, chat_id, None)
            return {"ok": True}
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def pedidos(estado=None):
    try:
        with db.conectar() as con:
            sql = "SELECT * FROM pedidos"
            params = ()
            if estado:
                sql += " WHERE estado = ?"
                params = (estado,)
            filas = [dict(r) for r in con.execute(sql + " ORDER BY id", params)]
            grupos = {}
            for fila in filas:
                grupos.setdefault(fila["grupo_id"] or fila["id"], []).append(fila)
            resultados = []
            for grupo_id, miembros in grupos.items():
                carrito = _carrito(con, miembros)
                raiz = miembros[0]
                resultados.append(
                    {
                        "id": int(grupo_id),
                        "chat_id": raiz["chat_id"],
                        "estado": raiz["estado"],
                        "creado_en": raiz["creado_en"],
                        "msg_id": raiz["msg_id"],
                        "items": carrito["items"],
                        "total": carrito["total"],
                        "unidades": carrito["unidades"],
                        "codigo": carrito["items"][0]["codigo"],
                        "cantidad": carrito["unidades"],
                    }
                )
            resultados.sort(key=lambda p: p["id"], reverse=True)
            return resultados
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def _decode_list(valor):
    if not valor:
        return []
    try:
        datos = json.loads(valor)
        return [str(item) for item in datos] if isinstance(datos, list) else []
    except (TypeError, ValueError):
        return []


def _fila_preferencias(con, chat_id):
    fila = con.execute("SELECT * FROM preferencias WHERE chat_id = ?", (chat_id,)).fetchone()
    return dict(fila) if fila else None


def preferencias(chat_id):
    try:
        with db.conectar() as con:
            fila = _fila_preferencias(con, chat_id)
            if not fila:
                return {}
            return {
                "genero": fila.get("genero"),
                "familias": _decode_list(fila.get("familias")),
                "casas": _decode_list(fila.get("casas")),
                "inspiraciones": _decode_list(fila.get("inspiraciones")),
                "actualizado_en": fila.get("actualizado_en"),
            }
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def registrar_preferencias(chat_id, genero=None, familia=None, casa=None, inspirado=None):
    try:
        with db.conectar() as con:
            actual = _fila_preferencias(con, chat_id) or {}

            def mezclar(clave, valor):
                lista = _decode_list(actual.get(clave))
                if valor:
                    limpio = str(valor).strip()
                    if limpio and normalizar(limpio) not in {normalizar(x) for x in lista}:
                        lista.append(limpio)
                return lista[-5:]

            datos = {
                "genero": genero or actual.get("genero") or None,
                "familias": mezclar("familias", familia),
                "casas": mezclar("casas", casa),
                "inspiraciones": mezclar("inspiraciones", inspirado),
            }
            con.execute(
                """
                INSERT INTO preferencias
                    (chat_id, genero, familias, casas, inspiraciones, actualizado_en)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (chat_id) DO UPDATE SET
                    genero = excluded.genero,
                    familias = excluded.familias,
                    casas = excluded.casas,
                    inspiraciones = excluded.inspiraciones,
                    actualizado_en = excluded.actualizado_en
                """,
                (
                    chat_id,
                    datos["genero"],
                    json.dumps(datos["familias"]),
                    json.dumps(datos["casas"]),
                    json.dumps(datos["inspiraciones"]),
                    _ahora(),
                ),
            )
            return datos
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def recomendaciones(chat_id, limite=6):
    perfil = preferencias(chat_id)
    genero = perfil.get("genero")
    for familia in perfil.get("familias", []):
        filas = buscar(familia=familia, genero=genero, limite=limite)
        if filas:
            criterio = {"familia": familia}
            if genero:
                criterio["genero"] = genero
            return {"filas": filas, "criterio": criterio}
    for casa in perfil.get("casas", []):
        filas = buscar(casa=casa, genero=genero, limite=limite)
        if filas:
            criterio = {"casa": casa}
            if genero:
                criterio["genero"] = genero
            return {"filas": filas, "criterio": criterio}
    if genero:
        return {
            "filas": buscar(genero=genero, limite=limite),
            "criterio": {"genero": genero},
        }
    return {"filas": [], "criterio": {}}


def _borrador_activo(con, chat_id):
    filas = _filas_sesion(con, chat_id)
    if not filas or filas[0]["estado"] != "borrador":
        raise HerramientaError("sin_borrador")
    return filas


def quitar_item(chat_id, codigo):
    try:
        with db.conectar() as con:
            filas = _borrador_activo(con, chat_id)
            codigo = str(codigo or "")
            objetivos = [f for f in filas if f["codigo"] == codigo]
            if not objetivos:
                raise HerramientaError("item_no_en_carrito", codigo)
            marcadores = ",".join("?" for _ in objetivos)
            con.execute(
                f"DELETE FROM pedidos WHERE id IN ({marcadores})",
                [f["id"] for f in objetivos],
            )
            grupo_id = filas[0]["grupo_id"] or filas[0]["id"]
            restantes = _filas_por_grupo(con, grupo_id)
            if not restantes:
                _guardar_sesion(con, chat_id, None)
                return {"vacio": True, "carrito": None}
            nuevo_raiz = restantes[0]["id"]
            if nuevo_raiz != grupo_id:
                restantes_marcadores = ",".join("?" for _ in restantes)
                con.execute(
                    f"UPDATE pedidos SET grupo_id = ? WHERE id IN ({restantes_marcadores})",
                    [nuevo_raiz] + [f["id"] for f in restantes],
                )
                restantes = _filas_por_grupo(con, nuevo_raiz)
            _guardar_sesion(con, chat_id, nuevo_raiz)
            return {"vacio": False, "carrito": _carrito(con, restantes)}
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc


def cambiar_cantidad(chat_id, codigo, cantidad):
    cantidad = max(1, int(cantidad or 1))
    try:
        with db.conectar() as con:
            filas = _borrador_activo(con, chat_id)
            codigo = str(codigo or "")
            perfume = con.execute(
                "SELECT * FROM perfumes WHERE codigo = ? AND activo = 1", (codigo,)
            ).fetchone()
            if not perfume:
                raise HerramientaError("referencia_no_existe", codigo)
            if perfume["stock"] < cantidad:
                raise HerramientaError("stock_insuficiente", f"{perfume['stock']} < {cantidad}")
            objetivos = [f for f in filas if f["codigo"] == codigo]
            if not objetivos:
                raise HerramientaError("item_no_en_carrito", codigo)
            con.execute(
                "UPDATE pedidos SET cantidad = ? WHERE id = ?", (cantidad, objetivos[0]["id"])
            )
            if len(objetivos) > 1:
                marcadores = ",".join("?" for _ in objetivos[1:])
                con.execute(
                    f"DELETE FROM pedidos WHERE id IN ({marcadores})",
                    [f["id"] for f in objetivos[1:]],
                )
            grupo_id = filas[0]["grupo_id"] or filas[0]["id"]
            return {"carrito": _carrito(con, _filas_por_grupo(con, grupo_id))}
    except db.error_db() as exc:
        raise HerramientaError("base_no_disponible", str(exc)) from exc
