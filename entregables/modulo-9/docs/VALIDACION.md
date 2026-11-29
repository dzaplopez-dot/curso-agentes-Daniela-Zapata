# Validación de la base del módulo 9

Preparación: 6 de noviembre de 2026. Origen: commit publicado 096d8fe37259a4c5d363c6eb666dc2976e6d0bc9 de la clase 8. Se creó una copia independiente sin incorporar los cambios de trabajo de otras ramas ni modificar la app anterior.

## Pruebas ejecutadas

macOS, Python 3.14.7 y uv. Instalación con uv sync --locked. scripts.iniciar_datos y scripts.verificar_base ejecutados correctamente. Pytest: 62 pruebas aprobadas, incluidas las 58 regresiones de la base y cuatro pruebas de infraestructura del módulo 9.

Los controles nuevos verifican portada y mesa; descarga de materiales desde lista fija; ausencia de claves expuestas; estado explícito de capacidades pendientes; stubs 501 sin llamadas a IA ni escrituras comerciales; ocho políticas versionadas y prompt original; paquete independiente con vault, fixtures y materiales; extracción y arranque del ZIP en un proceso separado, sin acceder a la clase 8.

Integridad SQLite y claves foráneas correctas. Semilla: 1.250 productos, 75 proveedores sin contactos, 827 filas de inventario y ocho ventas. Hashes de los doce soportes autorizados conservados. Prompt original SHA-256 9559d1c8ff92a5f293a0e0dea5509db4165a1b40fb638e7aca9cd16dcab2e170.

## Alcance de IA

No se configuró ni copió una clave, ni se hicieron llamadas pagadas durante esta preparación. Las regresiones de IA usan mocks identificados y bases temporales. Los informes históricos de OCR y agente del módulo 8 no acreditan el chat de cliente, que todavía no existe. Se conservan aparte en docs/heredado-modulo-8/.

## Pendientes del taller

Autenticación y aislamiento por cliente, chat con recuperación del vault, disponibilidad, cotizaciones, pedidos, seguimiento, historial, recompra, posventa, bandeja humana y trazas integrales siguen pendientes. La operación administrativa heredada sigue local para un operador sin permisos multiusuario. No se ofrece verificación bancaria, reserva de stock ni transferencias de reembolso.

Windows no se ejecutó en esta preparación. La app usa rutas relativas y comandos de Python/uv, pero no se declara una prueba realizada en ese sistema.

## Revisión de interfaz

Portada, búsqueda FER-0001 y precio 121300, navegación a mesa y ruta de construcción observadas en navegador. Sin clave ni invocación real de modelos. Vista móvil de 390 × 844 sin desbordamiento horizontal de página. JavaScript nuevo y heredado comprobado con node --check. No se hizo auditoría completa con lector de pantalla ni prueba física en teléfono.

## Ampliación del vault comercial

El 6 de noviembre se amplió el vault a 2.191 notas: 1.250 productos, cinco categorías, ocho políticas existentes, guías, 32 preguntas frecuentes, 75 proveedores y 827 referencias de inventario internas. Se conservaron las políticas manuales y la semilla. Inicio.md previo se respaldó fuera del vault, bajo datos/respaldos/, excluido de entregas.

Pytest: 65 pruebas aprobadas tras la ampliación. Se comprueban precios y nombres contra cada producto de la semilla; cobertura de proveedores e inventario; integridad de hashes; IDs y enlaces internos válidos; notas públicas sin enlaces a material interno; regeneración que conserva ediciones humanas; y ZIP independiente con todos los documentos. La regeneración se repitió sin cambios correctamente.

Las notas documentan precios de referencia y existencias históricas, sin declarar disponibilidad actual. Se conservaron estados y fechas originales, incluidas alertas de vencimiento. La conexión al bot sigue pendiente; los metadatos no son por sí mismos un control de acceso. No se exportaron compradores, ventas de trabajo, conversaciones, claves o contraseñas. No hubo llamadas a modelos ni escrituras en la base de trabajo.


## Desarrollo del taller paso a paso

El 6 de noviembre se amplió la guía a 15 etapas, con preparación desde el repositorio público Modulo9, secuencia de construcción, explicación de cada prompt, validaciones guiadas, recuperación y guion de demostración. Se conservaron las políticas y el vault existentes. Se sincronizaron docs/modulo-9/modulo-9-taller.md, materiales/modulo-9-taller.md y su HTML. No se implementaron ni acreditaron nuevas capacidades de cliente.

Regresiones de la app local: 65 pruebas aprobadas. Revisión del material HTML con Chrome sin interfaz: 15 etapas, 34 controles de copia, acción de copiar comprobada, anclas y archivos locales vinculados válidos; ancho móvil de página y ventana de 390 píxeles, sin desbordamiento. Capturas de portada, cotización y etapa de cuentas revisadas en escritorio y móvil. Esta revisión corresponde al documento del taller, no a una implementación de esas funciones. Sin claves leídas ni llamadas reales a IA.


## Separación entre materiales para estudiantes y documentos del docente

Se corrigió el alcance de la exclusión: materiales/, docs/modulo-9/, docs/heredado-modulo-8/ y docs/TALLER.md se versionan. La clase, presentación, taller, políticas y casos para estudiantes forman parte del repositorio y del paquete. Solo docente/, guion-docente y GUIA-DOCENTE quedan ignorados y excluidos de la distribución.

Se restauraron las descargas del taller, políticas y casos y sus enlaces en /construccion. Las pruebas comprueban esas descargas, el arranque independiente del ZIP, la presencia de clase/presentación/taller y la ausencia de documentos exclusivos del docente.

Resultado de la corrección: 65 pruebas aprobadas; /construccion revisada en Chrome con sus tres descargas y sin desbordamiento a 390 píxeles. Reglas de Git comprobadas para incluir materiales estudiantiles y excluir guiones, guía y respuestas del docente.

## Implementación del taller, 29 de noviembre de 2026

Las secciones anteriores documentan el estado de preparación del 6 de noviembre. El 29 de noviembre se completaron las 15 etapas sobre una copia de trabajo de `/Users/carcila/Modulo9`; la base no se reinicializó y la migración elevó `PRAGMA user_version` de 3 a 4.

Resultado: `uv run pytest -q` → 78 pruebas aprobadas en 26,51 s. De ellas, 13 son de extremo a extremo en `tests/test_taller.py`. `node --check static/cliente.js`, `node --check static/operador9.js` y `python -m py_compile src/*.py tests/*.py` terminaron sin salida. No se comprobó TypeScript ni se configuró linter adicional; el repositorio no los define.

Ejecución de evidencia con `mock_prueba`, `manual_sin_ia` y `simulacion_falla`: caso `CAS-B586091D50AA4D`, cotización `COT-1985F923E8B94B`, pedido `PED-BB7871D9A68644`, venta `V-4ae802c249434556`, reembolso `REMB-EC804387E98247` y escalamiento `ESC-10B60FBEF88F44`. Informe: 26 trazas, 0 duplicados, consumo `no disponible: no se invocaron modelos de pago`.

Frontera comprobada: una sesión `cliente` recibe 403 en `/mesa`, `/api/ventas`, `/api/archivos`, `/archivos/`, `/api/registros`, `/api/chat`, `/api/agente`, `/api/extracciones/`, `/api/comprobantes`, `/api/propuestas` y `/api/configuracion`; el historial ajeno devuelve 404. La carga de soporte del cliente usa `/api/cliente/soporte/archivos`, con límite de 8 MiB, tipo PNG/JPEG, verificación de imagen, SHA-256 y propietario asignado por el servidor.

Consumo: 0 tokens y 0 llamadas de pago. No se leyó `backend/.env`, no se usaron credenciales y no se procesaron soportes en masa. Windows sigue sin probarse. La interfaz se verificó por cliente HTTP de Flask y comprobación sintáctica de JavaScript; no se hizo auditoría nueva con navegador ni lector de pantalla para `/cliente` y `/operador9`.

Los pendientes actualizados están separados en `docs/modulo-9/MATRIZ-EJECUTADA.md` y no se cuentan como capacidades aprobadas.
