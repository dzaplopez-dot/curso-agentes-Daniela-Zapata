# Bot de pedidos EFY · Proyecto final Módulo 10

Agente de IA para **EFY Perfumería** (Esencial for you) que atiende por Telegram, recomienda
perfumes inspirados a partir de lo que el cliente recuerda y deja el pedido registrado con el
stock descontado.

Fundación Cognitus · Entregable Módulo 10 · Demo Day **2 de diciembre de 2026**.

| Integrante | Responsabilidad |
|---|---|
| Daniela Zapata López | Documentación, evidencias y guion del Demo Day |

---

## 1. Usuario y problema

**Usuario:** cliente de EFY que escribe por redes pidiendo "algo como Sauvage" o "un perfume
dulce para la noche", y el asesor que responde cada consulta a mano.

**Problema:** el catálogo está organizado por *inspirado en*, *familia olfativa* y *casa*
(80 referencias, todas de 65 ml y $40.000), pero el cliente no conoce esa estructura: recuerda
marcas, no códigos. Cada consulta exige que alguien abra el PDF, busque, cotice y anote el
pedido aparte.

**Beneficio:** el cliente recibe opciones reales del catálogo en segundos, el pedido queda
registrado con su stock y EFY obtiene un panel consultable. Se comprueba con un caso concreto:
"algo como Sauvage para hombre" devuelve dos referencias válidas y un pedido confirmado que
baja el stock de 10 a 9.

---

## 2. Alcance de la primera versión

Incluye:

- Catálogo de **80 referencias** extraído del PDF de EFY 2024 y normalizado a CSV.
- Búsqueda por **inspirado en**, **casa**, **familia olfativa** y **género**.
- Desambiguación cuando la marca tiene varias versiones (Sauvage / Sauvage Elixir,
  Chance / Chance Eau Tendre, Light Blue femenino y masculino, 212, Amber Oud).
- Carrito con **varias referencias en un solo pedido**, visible con `/carrito` (borrador o último
  confirmado); se pueden escribir varios códigos en un mensaje (`3603 y 2398`,
  `dos unidades de 3603 y 2398`) y editarlo antes de confirmar (`quitar 3603`,
  `cambiar 3603 a 2`, `/quitar`, `/cantidad`).
- **Memoria de preferencias** por chat: guarda género, familias, casas e inspiraciones; `/perfil`
  las muestra y `para mi` recomienda sin volver a preguntar.
- Bienvenida del asesor especializado de EFY Perfumería.
- Borrador con confirmación explícita (SÍ / NO) y descuento de stock transaccional para todo el carrito.
- Idempotencia por `(chat_id, msg_id)`: el mismo mensaje no agrega dos ítems ni crea dos pedidos.
- Panel HTML con pedidos, stock bajo y ranking de familias y casas.
- 32 pruebas automatizadas (28 de flujo + 4 de la capa de backend); `pruebas.csv` detalla 24
  casos representativos.

No incluye: medios de pago, WhatsApp, presentaciones distintas de 65 ml, notas olfativas,
facturación electrónica, envíos.

---

## 3. Herramientas y arquitectura

- **Canal:** Telegram (`python-telegram-bot`).
- **Agente:** Python, máquina de estados; NLU por reglas y **LLM opcional** para extraer
  preferencias (si no hay `LLM_API_KEY`, funciona igual con reglas).
- **Datos:** SQLite local por defecto, con **selector de backend** para Supabase/Postgres
  (`EFY_BACKEND=sqlite|postgres`). Mismo esquema y mismas pruebas en ambos.
- **Salida:** panel HTML estático.

```
Telegram → NLU → orquestador → herramientas → SQLite → respuesta + panel
                                  buscar · ver_stock · crear_borrador
                                  confirmar · cancelar · quitar_item
                                  cambiar_cantidad · preferencias
                                  registrar_preferencias · recomendaciones
```

Diagramas editables en `diagramas/*.mmd`, imágenes en `diagramas/*.png`.

**Principio del diseño:** la IA interpreta el mensaje; el precio, el stock y la existencia del
código los resuelve la base de datos. El agente nunca inventa una referencia ni anuncia éxito
antes de guardar.

---

## 4. Cómo probarlo

Requisitos: Python 3.11+; se requiere internet para Telegram, para el LLM opcional y para
Supabase/Postgres. Las pruebas y la demo en SQLite funcionan sin red.

```powershell
cd entregable-modulo-10\proyecto
pip install -r requirements.txt
python demo.py --reiniciar
python -m pytest -q
```

`python demo.py --reiniciar` crea la base, carga las 80 referencias y ejecuta una conversación
de principio a fin. Deja la transcripción en `../evidencias/conversacion_demo.txt` y el panel
en `../evidencias/panel.html` (abrir con el navegador). Las evidencias se generan con una base
limpia; `proyecto/efy.db` es estado local de prueba (ignorado por Git) y no se entrega.

### Conectar el bot a Telegram

```powershell
cd entregable-modulo-10\proyecto
Copy-Item .env.example .env
# editar .env y pegar el token de BotFather en TELEGRAM_TOKEN
$env:PYTHONPATH = "src"
python -m efy.telegram_bot
```

### Variables de entorno

| Variable | Uso | Obligatoria |
|---|---|---|
| `TELEGRAM_TOKEN` | token del bot | solo para Telegram |
| `LLM_API_KEY` | interpretación con modelo | no |
| `LLM_BASE_URL`, `LLM_MODEL` | endpoint compatible con OpenAI | no |
| `EFY_BACKEND` | `sqlite` (por defecto) o `postgres` | no |
| `DATABASE_URL` | cadena de conexión de Supabase/Postgres | solo con `postgres` |
| `EFY_DB_PATH` | ruta de la base | no |
| `EFY_CATALOGO` | ruta del CSV del catálogo | no |
| `EFY_STOCK_INICIAL` | stock simulado por referencia (10) | no |
| `EFY_PRECIO_DEFECTO` | precio único (40000) | no |
| `EFY_ML_DEFECTO` | presentación (65) | no |
| `EFY_STOCK_BAJO` | umbral del panel de stock bajo (5) | no |

Copiar `.env.example` y pegar el token real solo en `.env` (ignorado por Git). Si el token apareció
en `.env.example`, revocarlo en BotFather y generar uno nuevo antes de compartir el repositorio.

### Cambiar a Supabase

```powershell
pip install "psycopg[binary]"
$env:EFY_BACKEND = "postgres"
$env:DATABASE_URL = "postgresql://postgres:CLAVE@db.PROYECTO.supabase.co:5432/postgres"
python demo.py            # crea las tablas y carga el catálogo en Supabase
python scripts/migrar.py  # copia perfumes, pedidos, preferencias y sesiones de la base local
```

El esquema se adapta solo: `BIGINT GENERATED BY DEFAULT AS IDENTITY`, `TIMESTAMPTZ` y
`NUMERIC(12,2)` en Postgres; `INTEGER PRIMARY KEY AUTOINCREMENT` en SQLite. La idempotencia
`UNIQUE (chat_id, msg_id)` funciona igual en ambos.

**Recomendación para el Demo Day:** usar SQLite (sin red ni latencia) y dejar Supabase listo
para el panel en vivo y el acceso por usuario.

---

## 5. Resultados

- **Pruebas:** 32 de 32 en verde (`evidencias/pruebas_resultado.txt`). Detalle de 24 casos
  representativos y resultados observados en `pruebas.csv`.
- **Conversación real de la demo:** `evidencias/conversacion_demo.txt`.
- **Panel con datos generados:** `evidencias/panel.html` (2 pedidos confirmados con 2 referencias
  cada uno, $200.000; stock 9 en 3859, 2069 y 390, stock 8 en 440).

Casos del módulo cubiertos:

| Prueba exigida | Resultado observado |
|---|---|
| Caso normal | "como Sauvage para hombre" → 3859 y 2069 · 65 ml · $40.000 · pedido confirmado, stock 9 |
| Dato faltante o ambiguo | "algo rico" pide género y familia; "quiero chance" lista 893 y 3647 |
| Mensaje repetido | mismo `msg_id` dos veces → 1 solo pedido, aviso de duplicado |
| Falla de herramienta | catálogo caído → "no pude consultar… no registré ningún pedido", 0 pedidos |
| Preferencias | "amaderado para hombre" → `para mi` recomienda según el perfil guardado sin repetir preguntas |
| Carrito editable | `quitar 3603`, `cambiar 2398 a 3` y volver a agregar `390` → $160.000; al quitar todo, carrito vacío |

Casos extra probados: doble confirmación, cancelación, unisex limitado, búsqueda por casa,
bienvenida personalizada, stock reservado en el borrador y normalización de familias
(`Aromática`/`AROMATICA`, `Fougere`/`Fougère`, `FLORAL-MADEROSA`).

---

## 6. Limitaciones conocidas

1. **Sin stock real.** Se simulan 10 unidades por referencia; el descuento es real en la base
   pero el inventario no viene de EFY.
2. **Precio y presentación únicos** ($40.000 / 65 ml). Están en columnas con default para no
   romper el esquema cuando existan otras presentaciones.
3. **Unisex casi vacío:** solo 3 de 80 referencias. El bot avisa y ofrece alternativas.
4. **Sin notas olfativas** en el catálogo impreso: no hay búsqueda semántica todavía.
5. **Problemas del catálogo fuente:** `PRECICE TERNATIONAL` (ref. 764) y `JEAN PAUL GAUTIER`
   se conservaron tal cual para no inventar datos; ver `datos/revision_datos.md`.
6. **La similitud con la marca original no se certifica.** El bot dice "inspirado en" y no
   compara precios ni calidad con el original.
7. **SQLite en local por defecto.** Supabase está soportado, pero requiere `psycopg`,
   `DATABASE_URL` y conexión a internet; por eso la demo corre en SQLite como respaldo.

---

## 7. Estructura del entregable

```
entregable-modulo-10/
├── README.md
├── planeacion.md
├── pruebas.csv
├── diagramas/
│   ├── flujo.mmd / flujo.png
│   └── arquitectura.mmd / arquitectura.png
├── datos/
│   ├── catalogo.csv          (80 referencias normalizadas)
│   └── revision_datos.md     (hallazgos del PDF)
├── evidencias/
│   ├── conversacion_demo.txt
│   ├── pruebas_resultado.txt
│   └── panel.html
└── proyecto/
    ├── demo.py
    ├── conftest.py
    ├── pytest.ini
    ├── requirements.txt
     ├── .env.example
     ├── scripts/migrar.py     (SQLite → Supabase)
     ├── scripts/probar_llm.py (prueba manual del LLM opcional)
     ├── src/efy/              (agent, nlu, repository, db, config, seed, texto, llm,
     │                         panel, telegram_bot)
     └── tests/                (test_flujo.py, test_backend.py)
```

Fuente del catálogo: `Listado de EFY terminado para imprimir 2024.pdf` (escaneado, 6 páginas;
archivo no incluido en el entregable). Se convirtió a texto con render a 300 dpi y lectura
visual, y se normalizó a `datos/catalogo.csv`.
