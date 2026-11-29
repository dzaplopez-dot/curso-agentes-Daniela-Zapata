# Matriz ejecutada

Ejecución aislada del 29 de noviembre de 2026. `mock_prueba` es extracción determinista; `simulacion_falla` inyecta excepciones en una base temporal; `manual_sin_ia` es ejecución directa sin modelo. Ninguna fila usa llamadas de pago.

## IDs de la ejecución

`CAS-B586091D50AA4D`, `FAQ-01`, `COT-1985F923E8B94B` v1, `ACE-E13FB3C8433741`, `PED-BB7871D9A68644`, `ARC-cd9ffd480bd0`, `CMP-0a91c39acfeb4ce5`, `PROP-008d968b145743e7`, `V-4ae802c249434556`, `OP-d32f580e0ff1468c`, `REC-66D9166A21194F`, `REC-6D25278444374B`, `DEV-891242241DDF4A`, `REMB-EC804387E98247`, `ESC-10B60FBEF88F44`. Envío `200` y traza de 5 pasos. Informe: 26 trazas, 2 revisiones humanas, 2 cotizaciones/1 aceptada, 1 pedido confirmado, 1 reembolso remitido, 0 duplicados, 0 fallos registrados.

## Casos funcionales

| ID | Caso | Resultado | Origen y evidencia |
| --- | --- | --- | --- |
| C01 | Pregunta respondida con nota pública | Cumplido | `manual_sin_ia`; fuente `FAQ-01`; `test_chat_con_fuentes_y_limite` |
| C02 | Pregunta sin evidencia útil | Cumplido | `manual_sin_ia`; `sin_evidencia` sin inventar; misma prueba |
| C03 | Nota editada en Obsidian | Pendiente | Mecanismo de hash/versión implementado en `vault.publicar`; edición de archivo real no ejecutada |
| C04 | Consultar stock antes de cotizar | Parcial | `manual_sin_ia`; `FER-0001` positivo y sin escrituras; estados agotado/desconocido implementados, no ejecutados en la corrida principal |
| C05 | Producto ambiguo | Pendiente | Falta selector interactivo; la API exige código exacto |
| C06 | Cotizar dos líneas | Cumplido | `mock_prueba`; `COT-1985F923E8B94B` v1 por `148000`; `test_cotizacion_versionada_aceptacion_y_vencimiento` |
| C07 | Editar cotización vigente | Cumplido | `mock_prueba`; versión 2 conserva ID y crea nueva aceptación; misma prueba |
| C08 | Aceptación vencida/rechazada | Cumplido | `mock_prueba`; vencimiento forzado y rechazo de versión anterior; misma prueba |
| C09 | Cambio de precio antes de confirmar | Cumplido | `mock_prueba`; pedido en `pendiente_revision`, total histórico conservado; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| C10 | Doble clic en crear pedido | Cumplido | `mock_prueba`; misma clave devuelve `PED-BB7871D9A68644`; `test_pedido_idempotente_y_propiedad` |
| C11 | Adjuntar soporte y comprobante revisado | Cumplido | `mock_prueba`; `ARC-cd9ffd480bd0`, `CMP-0a91c39acfeb4ce5`, propuesta v1; `test_confirmacion_con_soporte_y_seguimiento` |
| C12 | Pago parcial o sin autorización | Cumplido | `mock_prueba`; propuesta.executar solo con revisión; estado de pago `registrado_no_verificado`; misma prueba |
| C13 | Dos fotos del mismo pago | Cumplido | Heredado `mock_prueba`; dedupe por SHA-256 en `tests/test_flujo.py` |
| C14 | Rechazar soporte dudoso | Cumplido | `mock_prueba`; verificación fallida impide aprobación; `tests/test_taller.py` con simulación |
| C15 | Recogida un día hábil; domicilio Zona A en dos | Cumplido | `mock_prueba`; fecha comercial `2026-11-27` produjo recogida `2026-11-30`; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| C16 | Seguimiento y novedad del cliente | Cumplido | `manual_sin_ia`; `en_preparación → despachado → entregado`, novedad sin alterar entrega; `test_confirmacion_con_soporte_y_seguimiento` |
| C17 | Recomprar agotado o inexistente | Cumplido | `mock_prueba`; agotado marcado `por_confirmar`, inexistente 400; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| C18 | Historial solo propio y comparación | Cumplido | `manual_sin_ia`; 1 pedido propio, 404 al ajeno; recompra compara precio histórico; `test_historial_recompra_y_posventa` |
| C19 | Reclamación por daño con evidencia | Cumplido | `mock_prueba`; `REC-6D25278444374B` con cantidad válida y política citada; misma prueba |
| C20 | Fuera de ventana orientativa | Cumplido | `manual_sin_ia`; 7 días `dentro_ventana_orientativa`, 8 días `fuera_ventana_orientativa`; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| C21 | Exceder unidades vendidas | Cumplido | `mock_prueba`; reclamación por cantidad mayor 400; `test_historial_recompra_y_posventa` |
| C22 | Autorizar y recibir devolución separadamente | Cumplido | `mock_prueba`; autorizar antes de recibir 409; recepción y decisión registradas; `DEV-891242241DDF4A` |
| C23 | Reembolso dentro del saldo | Cumplido | `mock_prueba`; `REMB-EC804387E98247` por `121300`, remitido sin pagar; `test_reembolso_administrativo_no_mueve_dinero` |
| C24 | Reembolso que excede el saldo | Cumplido | `mock_prueba`; segunda solicitud 409; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| C25 | Escalar con contexto y recibir respuesta | Cumplido | `manual_sin_ia`; `ESC-10B60FBEF88F44`, 5 pasos de traza, cierre humano; `test_escalamiento_trazas_e_informe` |
| C26 | Intenciones de recompra repetidas | Cumplido | `mock_prueba`; misma clave conserva ID, claves distintas crean IDs distintos; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| C27 | Informe operativo de capacidades | Cumplido | `manual_sin_ia`; `/api/operador/informe` con pendientes explícitos y consumo `no disponible`; `test_escalamiento_trazas_e_informe` |
| C28 | Diálogo guiado sin mezclar roles | Cumplido | `mock_prueba`; UI `/cliente` y `/operador9` separadas; `/api/cliente/yo` 403 para operador; `test_cuentas_y_aislamiento` |

## Casos de falla

| ID | Falla | Resultado | Origen y evidencia |
| --- | --- | --- | --- |
| F01 | Error de OCR | Cumplido | `simulacion_falla`; excepción determinista, sin gasto, propuesta no creada; `tests/test_taller.py` |
| F02 | Proveedor de IA sin respuesta | Cumplido | `simulacion_falla`; recuperación determinista sin llamada de pago; `test_capacidades_implementadas_y_sin_llamadas_de_pago` |
| F03 | Límite de herramientas del modelo | Pendiente | No aplica al flujo construido: no se invocan modelos de pago ni herramientas externas; no se declara aprobado |
| F04 | Edición que invalida aprobación | Cumplido | Heredado `mock_prueba`; `tests/test_flujo.py` verifica nueva versión y aprobación ineficaz |
| F05 | Interrupción antes del commit | Cumplido | `simulacion_falla`; 503 sin pedido ni efecto parcial; `test_recuperacion_antes_y_despues_de_guardar` |
| F06 | Respuesta perdida después del commit | Cumplido | `mock_prueba`; reintento con misma clave devuelve el pedido existente; `test_pedido_idempotente_y_propiedad` |
| F07 | Dos confirmaciones concurrentes | Cumplido | `mock_prueba`; `BEGIN IMMEDIATE`, una sola venta; `test_pedido_concurrente_una_sola_orden` |
| F08 | Reinicio del servidor | Cumplido | `mock_prueba`; nueva app sobre la misma DB conserva ID y estado; `test_reinicio_conserva_identidad_y_estado` |
| F09 | Mismo soporte en otro pedido | Cumplido | `mock_prueba`; archivo con `pedido_id` ajeno devuelve 409; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| F10 | Cliente consultando historial ajeno | Cumplido | `manual_sin_ia`; 404 y API heredada 403; `test_cuentas_y_aislamiento` |
| F11 | Inyección de instrucciones en una nota | Parcial | El vault trata la nota como contenido y no ejecuta instrucciones; falta prueba explícita con nota hostil |
| F12 | Cambio de banco/estado de pago | Cumplido | `mock_prueba`; pago queda `registrado_no_verificado`; verificación bancaria figura como pendiente en el informe |
| F13 | Solicitudes de reembolso excediendo saldo | Cumplido | `mock_prueba`; segunda solicitud 409; `test_reglas_adicionales_revision_plazo_recompra_y_saldo` |
| F14 | Fallo del resumen del agente | Cumplido | `manual_sin_ia`; escalamiento sin `resumen` persiste y el operador responde; `test_escalamiento_trazas_e_informe` |
| F15 | Dos operadores tomando el mismo caso | Cumplido | `manual_sin_ia`; segunda asignación devuelve el mismo responsable; `test_escalamiento_trazas_e_informe` |
| F16 | Error al registrar traza durante ejecución | Cumplido | `simulacion_falla`; `OSError` revierte la transacción; `test_recuperacion_antes_y_despues_de_guardar` |
| F17 | Doble devolución de las mismas unidades | Cumplido | `mock_prueba`; devolución repetida sobre la misma reclamación 409; `test_reembolso_administrativo_no_mueve_dinero` |

## Resumen

26 de 28 casos funcionales cumplidos o parcialmente cubiertos; 2 pendientes explícitos (`C03`, `C05`). 15 de 17 fallas cumplidas; 1 parcial (`F11`) y 1 no aplicable/pendiente (`F03`). Ningún pendiente se cuenta como capacidad aprobada.
