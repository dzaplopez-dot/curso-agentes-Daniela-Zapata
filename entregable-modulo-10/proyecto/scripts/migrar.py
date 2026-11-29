"""Copia catálogo, pedidos, preferencias y sesiones al backend configurado.

Uso:
    $env:EFY_BACKEND = "postgres"
    $env:DATABASE_URL = "postgresql://usuario:clave@host:5432/postgres"
    python scripts/migrar.py
"""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from efy import config, db


def leer_sqlite():
    if not config.DB_PATH.exists():
        raise SystemExit(f"No existe la base local {config.DB_PATH}. Ejecuta demo.py primero.")
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    tablas = {fila[0] for fila in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def filas(nombre):
        if nombre not in tablas:
            return []
        return [dict(r) for r in con.execute(f"SELECT * FROM {nombre}")]

    datos = (
        filas("perfumes"),
        filas("pedidos"),
        filas("preferencias"),
        filas("sesiones"),
    )
    con.close()
    return datos


def main():
    if config.BACKEND != "postgres":
        raise SystemExit("Define EFY_BACKEND=postgres y DATABASE_URL antes de migrar.")

    perfumes, pedidos, preferencias, sesiones = leer_sqlite()
    print(
        f"Origen: {len(perfumes)} perfumes · {len(pedidos)} pedidos · "
        f"{len(preferencias)} preferencias · {len(sesiones)} sesiones"
    )

    db.inicializar()
    ids = {}
    with db.conectar() as con:
        for p in perfumes:
            con.execute(
                """
                INSERT INTO perfumes
                    (codigo, inspirado_en, casa, genero, familia_raw, familia_base,
                     ml, precio, stock, activo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (codigo) DO UPDATE SET
                    stock = excluded.stock,
                    precio = excluded.precio,
                    activo = excluded.activo
                """,
                (
                    p["codigo"], p["inspirado_en"], p["casa"], p["genero"],
                    p["familia_raw"], p["familia_base"], p["ml"], p["precio"],
                    p["stock"], p["activo"],
                ),
            )

        for pedido in pedidos:
            existente = con.execute(
                "SELECT id FROM pedidos WHERE chat_id = ? AND msg_id = ?",
                (pedido["chat_id"], pedido["msg_id"]),
            ).fetchone()
            if existente:
                ids[pedido["id"]] = int(existente["id"])
                continue
            cursor = con.execute(
                """
                INSERT INTO pedidos (chat_id, codigo, cantidad, estado, msg_id, creado_en)
                VALUES (?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                (
                    pedido["chat_id"], pedido["codigo"], pedido["cantidad"],
                    pedido["estado"], pedido["msg_id"], pedido["creado_en"],
                ),
            )
            ids[pedido["id"]] = int(cursor.fetchone()["id"])

        for pedido in pedidos:
            grupo = ids.get(pedido["grupo_id"] or pedido["id"])
            destino = ids.get(pedido["id"])
            if grupo and destino:
                con.execute(
                    "UPDATE pedidos SET grupo_id = ? WHERE id = ?", (grupo, destino)
                )

        for registro in preferencias:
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
                    registro["chat_id"], registro["genero"], registro["familias"],
                    registro["casas"], registro["inspiraciones"],
                    registro["actualizado_en"],
                ),
            )

        for registro in sesiones:
            pedido_id = ids.get(registro["pedido_id"]) if registro["pedido_id"] else None
            con.execute(
                """
                INSERT INTO sesiones (chat_id, pedido_id, actualizado_en)
                VALUES (?, ?, ?)
                ON CONFLICT (chat_id) DO UPDATE SET
                    pedido_id = excluded.pedido_id,
                    actualizado_en = excluded.actualizado_en
                """,
                (registro["chat_id"], pedido_id, registro["actualizado_en"]),
            )

    print("Migración terminada. Verifica el conteo en el panel o en el Table editor.")


if __name__ == "__main__":
    main()
