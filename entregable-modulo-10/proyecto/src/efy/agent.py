from . import config, nlu, repository
from .repository import HerramientaError
from .texto import formatear_precio, titulo

AYUDA = (
    "Hola, soy tu asesor especializado de EFY Perfumería. Estoy aquí para ayudarte a "
    "encontrar el perfume que revela tu esencia.\n\n"
    "Puedes pedirme cosas como:\n"
    "• \"algo como Sauvage para hombre\"\n"
    "• \"un perfume floral para mujer\"\n"
    "• \"amaderado, dos unidades\"\n"
    "• \"3603 y 2398\" para agregar dos referencias en un mensaje\n"
    "• \"para mí\" y te recomiendo según lo que te ha gustado\n\n"
    f"Todas las referencias son de {config.ML_DEFECTO} ml y cuestan "
    f"{formatear_precio(config.PRECIO_DEFECTO)}. Te muestro opciones reales del catálogo "
    "y solo confirmo cuando me dices SÍ.\n"
    "Edición: \"quitar 3603\", \"cambiar 3603 a 2\".\n"
    "Escribe /carrito para ver tu pedido y /perfil para ver tus preferencias."
)

SIN_FILTROS = (
    "Para recomendarte necesito un poco más de contexto. ¿Es para hombre, mujer o unisex? "
    "¿Y qué familia te gusta: floral, frutal, amaderada, oriental, aromática o cítrica?\n\n"
    "Ejemplo: \"amaderado para hombre\"."
)

FAMILIAS = "floral, amaderada, oriental, aromática, cítrica, chipre o ambarada"


class Agente:
    def __init__(self, repositorio=None):
        self.repo = repositorio or repository

    def responder(self, chat_id, texto, msg_id):
        try:
            return self._responder(chat_id, texto, msg_id)
        except HerramientaError as exc:
            return self._error(exc)

    def _error(self, exc):
        motivos = {
            "catalogo_no_disponible": (
                "No pude consultar el catálogo en este momento, así que no registré ningún pedido. "
                "El estado no cambió; intenta de nuevo en un momento."
            ),
            "base_no_disponible": (
                "No pude guardar en la base de datos, así que el pedido no quedó registrado. "
                "Puedes intentarlo otra vez."
            ),
            "referencia_no_existe": "No encontré esa referencia en el catálogo.",
            "stock_insuficiente": (
                "No hay stock suficiente para esa cantidad. El pedido no se creó. "
                "Prueba con menos unidades o con otra referencia."
            ),
            "sin_borrador": (
                "No tengo un borrador pendiente. Primero dime qué perfume te interesa y armo uno."
            ),
            "pedido_cancelado": "Ese pedido está cancelado. Empecemos otro desde cero.",
            "item_no_en_carrito": "Esa referencia no está en tu carrito.",
        }
        return motivos.get(exc.motivo, "No pude completar la operación y no se guardó nada.")

    def _responder(self, chat_id, texto, msg_id):
        datos = nlu.interpretar(
            texto, self.repo.nombres_conocidos(), self.repo.casas_conocidas()
        )
        intencion = datos["intencion"]

        if intencion == "saludo":
            return AYUDA
        if intencion == "confirmar":
            return self._confirmar(chat_id)
        if intencion == "cancelar":
            return self._cancelar(chat_id)
        if intencion == "carrito":
            return self.ver_carrito(chat_id)
        if intencion == "quitar":
            return self._quitar(chat_id, datos.get("codigo_item"))
        if intencion == "cantidad_item":
            return self._cambiar(
                chat_id, datos.get("codigo_item"), datos.get("nueva_cantidad")
            )
        if intencion == "recomendar":
            return self._recomendar(chat_id)
        if intencion == "perfil":
            return self.ver_perfil(chat_id)

        codigos = datos.get("codigos") or []
        if codigos:
            return self._agregar(chat_id, codigos, msg_id)

        return self._buscar(datos, chat_id, msg_id)

    def _recordar(self, chat_id, filtros=None, item=None):
        filtros = filtros or {}
        item = item or {}
        try:
            self.repo.registrar_preferencias(
                chat_id,
                genero=filtros.get("genero") or item.get("genero"),
                familia=filtros.get("familia") or item.get("familia_base"),
                casa=filtros.get("casa") or item.get("casa"),
                inspirado=filtros.get("inspirado") or item.get("inspirado_en"),
            )
        except HerramientaError:
            pass

    def _buscar(self, datos, chat_id, msg_id):
        filtros = {
            clave: datos.get(clave) for clave in ("inspirado", "casa", "familia", "genero")
        }
        if not any(filtros.values()):
            return SIN_FILTROS

        filas = self.repo.buscar(limite=6, **filtros)

        if not filas and datos["genero"] == "U":
            alternos = dict(filtros)
            alternos.pop("genero")
            filas = self.repo.buscar(limite=6, **alternos)
            if filas:
                self._recordar(chat_id, filtros)
                return self._lista(
                    filas,
                    "No tenemos referencias unisex para esa búsqueda. Estas son las más cercanas:",
                )

        if not filas and datos["inspirado"]:
            alternativas = self.repo.buscar(
                familia=datos["familia"], genero=datos["genero"], limite=5
            ) if (datos["familia"] or datos["genero"]) else []
            if alternativas:
                self._recordar(chat_id, filtros)
                return self._lista(
                    alternativas,
                    f"No manejamos inspirado en {datos['inspirado']}. "
                    f"En la misma línea tenemos:",
                )
            return (
                f"No manejamos inspirado en {datos['inspirado']} y no lo voy a inventar. "
                f"¿Qué familia te gusta? Trabajo con {FAMILIAS}."
            )

        if not filas:
            return (
                "No encontré referencias con esos datos. Prueba con otra familia olfativa "
                f"({FAMILIAS}) o con otra casa."
            )

        self._recordar(chat_id, filtros)
        if len(filas) == 1:
            return self._borrador(chat_id, filas[0], datos["cantidad"], msg_id)

        return self._lista(filas, f"Encontré {len(filas)} referencias:")

    def _linea(self, f):
        return (
            f"• {f['codigo']} · {f['inspirado_en']} ({f['casa']})\n"
            f"  {titulo(f['familia_raw'])} · {f['ml']} ml · "
            f"{formatear_precio(f['precio'])} · stock {f['stock']}"
        )

    def _lista(self, filas, encabezado):
        cuerpo = "\n".join(self._linea(f) for f in filas)
        return (
            f"{encabezado}\n\n{cuerpo}\n\n"
            f"Todas son de {config.ML_DEFECTO} ml y cuestan "
            f"{formatear_precio(config.PRECIO_DEFECTO)}. "
            "Responde con el código de la que quieras y armo el borrador del pedido."
        )

    def _detalle_carrito(self, carrito):
        lineas = [
            f"• {item['cantidad']} × {item['codigo']} {item['inspirado_en']} "
            f"({item['casa']}) · {item['ml']} ml"
            for item in carrito["items"]
        ]
        lineas.append(f"Total: {formatear_precio(carrito['total'])}")
        return "\n".join(lineas)

    def _respuesta_carrito(self, r):
        carrito = r["carrito"]
        detalle = self._detalle_carrito(carrito)
        if r["duplicado"]:
            return (
                f"Ya tenía registrado este mensaje: pedido #{carrito['pedido_id']} "
                f"en estado {carrito['estado']}. No lo dupliqué.\n\n{detalle}"
            )
        return (
            f"Borrador #{carrito['pedido_id']}\n{detalle}\n\n"
            "Responde con otro código para agregar referencias, SÍ para confirmar todo "
            "o NO para cancelar. Todavía no se descontó stock."
        )

    def _borrador(self, chat_id, p, cantidad, msg_id):
        return self._agregar(chat_id, [{"codigo": p["codigo"], "cantidad": cantidad}], msg_id)

    def _agregar(self, chat_id, codigos, msg_id):
        for item in codigos:
            p = self.repo.ficha(item["codigo"])
            if not p:
                raise HerramientaError("referencia_no_existe", str(item["codigo"]))
            if int(p["stock"]) < int(item["cantidad"]):
                raise HerramientaError(
                    "stock_insuficiente", f"{p['stock']} < {item['cantidad']}"
                )

        respuesta = None
        for i, item in enumerate(codigos, start=1):
            id_mensaje = msg_id if len(codigos) == 1 else f"{msg_id}#{i}"
            r = self.repo.crear_borrador(
                chat_id, item["codigo"], item["cantidad"], id_mensaje
            )
            respuesta = self._respuesta_carrito(r)
            if r["duplicado"]:
                return respuesta
        return respuesta

    def ver_carrito(self, chat_id):
        try:
            carrito = self.repo.ver_carrito(chat_id)
        except HerramientaError as exc:
            return self._error(exc)
        if carrito["estado"] == "confirmado":
            return (
                f"Último pedido confirmado #{carrito['pedido_id']}\n"
                f"{self._detalle_carrito(carrito)}\n\n"
                "Este pedido ya descontó stock. Para hacer otro, dime qué perfume buscas."
            )
        return (
            f"Carrito del pedido #{carrito['pedido_id']}\n"
            f"{self._detalle_carrito(carrito)}\n\n"
            "Responde con otro código para agregar referencias, SÍ para confirmar todo "
            "o NO para cancelar."
        )

    def _respuesta_accion(self, encabezado, carrito):
        return (
            f"{encabezado}\n{self._detalle_carrito(carrito)}\n\n"
            "SÍ para confirmar todo o NO para cancelar. Todavía no se descontó stock."
        )

    def _quitar(self, chat_id, codigo):
        r = self.repo.quitar_item(chat_id, codigo)
        if r["vacio"]:
            return (
                f"Quité {codigo}. Tu carrito quedó vacío; empezamos uno nuevo cuando quieras."
            )
        return self._respuesta_accion(f"Quité {codigo}. Así quedó tu carrito:", r["carrito"])

    def _cambiar(self, chat_id, codigo, cantidad):
        r = self.repo.cambiar_cantidad(chat_id, codigo, cantidad)
        return self._respuesta_accion(
            f"Cantidad actualizada: {cantidad} × {codigo}.", r["carrito"]
        )

    def quitar_item(self, chat_id, codigo):
        try:
            return self._quitar(chat_id, codigo)
        except HerramientaError as exc:
            return self._error(exc)

    def cambiar_cantidad(self, chat_id, codigo, cantidad):
        try:
            cantidad = int(cantidad)
        except (TypeError, ValueError):
            return "La cantidad debe ser un número, por ejemplo: cambiar 3603 a 2."
        try:
            return self._cambiar(chat_id, codigo, cantidad)
        except HerramientaError as exc:
            return self._error(exc)

    def ver_perfil(self, chat_id):
        try:
            perfil = self.repo.preferencias(chat_id)
        except HerramientaError as exc:
            return self._error(exc)
        if not perfil or not any(
            [perfil.get("genero"), perfil.get("familias"), perfil.get("casas")]
        ):
            return (
                "Todavía no tengo suficiente historial para tu perfil. Dime qué te gusta "
                "(por ejemplo «amaderado para hombre») y lo recuerdo para la próxima."
            )
        generos = {"M": "hombre", "F": "mujer", "U": "unisex"}
        lineas = ["Tu perfil en EFY:"]
        if perfil.get("genero"):
            lineas.append(f"• Género: {generos.get(perfil['genero'], perfil['genero'])}")
        if perfil.get("familias"):
            lineas.append(
                "• Familias: " + ", ".join(titulo(f) for f in perfil["familias"])
            )
        if perfil.get("casas"):
            lineas.append("• Casas: " + ", ".join(perfil["casas"]))
        if perfil.get("inspiraciones"):
            lineas.append("• Inspiraciones: " + ", ".join(perfil["inspiraciones"]))
        lineas.append("Dime «para mí» y te recomiendo con esto.")
        return "\n".join(lineas)

    def _recomendar(self, chat_id):
        try:
            resultado = self.repo.recomendaciones(chat_id)
        except HerramientaError as exc:
            return self._error(exc)
        if not resultado["filas"]:
            return (
                SIN_FILTROS
                + "\n\nCuando me digas qué te gusta, lo guardo en tu perfil "
                "y te recomiendo sin preguntar."
            )
        return self._lista(resultado["filas"], "Para ti, según tu perfil:")

    def _confirmar(self, chat_id):
        r = self.repo.confirmar(chat_id)
        carrito = r["carrito"]
        detalle = self._detalle_carrito(carrito)
        if r["estado"] == "confirmado":
            for item in carrito["items"]:
                self._recordar(chat_id, item=item)
        if r["estado"] == "ya_confirmado":
            return (
                f"El pedido #{carrito['pedido_id']} ya estaba confirmado y no lo cobré "
                f"dos veces. No se descontó stock otra vez.\n\n{detalle}"
            )
        lineas = [f"Pedido #{carrito['pedido_id']} confirmado.", detalle]
        for codigo, stock in r["stock_restante"].items():
            lineas.append(f"Stock restante de {codigo}: {stock} unidades.")
        lineas.append("Puedes recogerlo en el local o pedir envío.")
        return "\n".join(lineas)

    def _cancelar(self, chat_id):
        self.repo.cancelar(chat_id)
        return (
            "Pedido cancelado. No se descontó stock de ninguna referencia y puedes "
            "empezar de nuevo cuando quieras."
        )
