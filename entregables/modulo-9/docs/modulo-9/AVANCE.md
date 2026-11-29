# Avance del taller

Ejecución registrada el 29 de noviembre de 2026 sobre una base temporal aislada. Los IDs corresponden a esa ejecución con `mock_prueba` y `manual_sin_ia`; no son datos personales ni credenciales.

## Cuentas de demostración

| Correo | Rol | Contraseña de práctica |
| --- | --- | --- |
| `ana@ejemplo.local` | cliente | `Demostracion2026!` |
| `bruno@ejemplo.local` | cliente | `Demostracion2026!` |
| `operador@ejemplo.local` | operador | `Demostracion2026!` |

Entrar en `/cliente`. La mesa del operador está en `/operador9`; la mesa heredada sigue en `/mesa`. El operador inicia sesión en el mismo formulario de cliente.

## Registro por etapa

| Etapa | Archivos y migración | Regla comprobada | Esperado / observado | IDs y prueba | Origen y pendiente |
| --- | --- | --- | --- | --- | --- |
| 0 | `docs/modulo-9/BASE.md`; sin cambios de esquema | Arranque, catálogo, integridad y 65 pruebas iniciales | 65/65 antes de implementar | commit inicial `be3f5ce`; `BASE.json` | `manual_sin_ia`; Windows no ejecutado |
| 1 | `src/taller.py`, `src/migraciones.py` v4, `src/app.py` | Registro, login, salida, rol y frontera de API heredada | Bruno no ve recursos de Ana; operador entra a su mesa; sin sesión da 401 | `CLI-demoana`, `CLI-demobruno`, `CLI-demooperador`; `test_cuentas_y_aislamiento` | `mock_prueba`; sesión local, no servicio público |
| 2 | `src/vault.py`, `/api/cliente/chat` | Solo notas con `audiencia: cliente`; cita, versión y hash | «¿Cuánto dura una cotización?» citó `FAQ-01`; pregunta sin términos útiles dio `sin_evidencia` | caso `CAS-B586091D50AA4D`; `test_chat_con_fuentes_y_limite` | `manual_sin_ia`; IA real pendiente |
| 3 | `/api/cliente/disponibilidad/<codigo>` | Stock vigente, agotado y desconocido; sin escrituras de inventario | FER-0001 dio `positivo` y `121300`; inventario sin cambios | `test_disponibilidad_sin_internos_ni_escrituras` | `manual_sin_ia`; C05 requiere selección asistida, pendiente de interfaz |
| 4 | `emitir`, `editar_cotizacion`, `aceptar` | Total reproducible, versión vigente, vencimiento y condiciones publicadas | Dos líneas dieron `148000`; editar creó versión 2; versión 1 y vencida rechazadas | `COT-1985F923E8B94B` v1; `ACE-E13FB3C8433741`; `test_cotizacion_versionada_aceptacion_y_vencimiento` | `mock_prueba`; C03 con edición real de Obsidian no ejecutada |
| 5 | `crear_pedido`, `pedido_idempotencia` | Un pedido por aceptación y clave; doble clic y concurrencia devuelven el mismo ID | Primero 201, repetición 200; concurrencia produjo un pedido | `PED-BB7871D9A68644`; `test_pedido_idempotente_y_propiedad`, `test_pedido_concurrente_una_sola_orden` | `simulacion_falla` para interrupción; sin reserva de stock |
| 6 | `/api/cliente/soporte/archivos`, propuesta heredada, `confirmar_pedido` | Revisión, aprobación por versión, ejecución y vínculo con venta; banco `no_verificado` | Soporte del cliente y comprobante revisado dieron una venta y confirmación | `ARC-cd9ffd480bd0`, `CMP-0a91c39acfeb4ce5`, `PROP-008d968b145743e7`, `V-4ae802c249434556`, `OP-d32f580e0ff1468c`; `test_confirmacion_con_soporte_y_seguimiento` | `mock_prueba` en OCR; verificación bancaria pendiente |
| 7 | `actualizar_envio`, `ver_envio`, `novedad_cliente` | Solo operador registra transiciones; cliente solo consulta y reporta novedad | `en_preparación → despachado → entregado`; novedad no cambió entrega | `PED-BB7871D9A68644`; `test_confirmacion_con_soporte_y_seguimiento` | `manual_sin_ia`; integración con transportadora pendiente |
| 8 | `historial`, `recompra` | Solo compras propias; nueva cotización referencia el origen; reintento por clave conserva intención | Historial con 1 pedido; recompra `emitida` con precio histórico guardado | `REC-66D9166A21194F`; `test_historial_recompra_y_posventa` | `mock_prueba`; C17 y C26 parcialmente cubiertas |
| 9 | `reclamacion`, `devolucion`, `decision_devolucion` | Cantidad válida, política citada, autorización y recepción separadas | Exceso rechazado; recepción antes de autorizar rechazada; decisión registrada | `REC-6D25278444374B`, `DEV-891242241DDF4A`; `test_historial_recompra_y_posventa` | `mock_prueba`; C19/C20 no ejecutadas con reloj controlado |
| 10 | `solicitar_reembolso`, `decision_reembolso` | Saldo no excedido; aprobación administrativa y remisión sin mover dinero | Monto `121300`; remitido; mensaje de pago externo pendiente | `REMB-EC804387E98247`; `test_reembolso_administrativo_no_mueve_dinero` | `mock_prueba`; pago real no implementado |
| 11 | `escalar`, `bandeja`, `operar_caso`, `ver_caso` | Mismo caso con hechos, responsable y respuesta humana | Tomar, responder y cerrar; cliente consultó respuesta humana | `ESC-10B60FBEF88F44` sobre `CAS-B586091D50AA4D`; `test_escalamiento_trazas_e_informe` | `manual_sin_ia`; notificación externa no afirmada |
| 12 | `trazar`, `/api/operador/trazas/<caso>`, `/api/operador/informe` | Reconstrucción por caso y consumo conocido | 5 pasos del caso; 26 trazas; consumo `no disponible` | `CAS-B586091D50AA4D`; `test_escalamiento_trazas_e_informe` | `manual_sin_ia`; tokens no reportados |
| 13 | `tests/test_taller.py` con base temporal | Excepción antes del commit y repetición con misma clave | 503 sin pedido ni costo parcial; reintento produjo un pedido; repetición devolvió el mismo ID | `test_recuperacion_antes_y_despues_de_guardar` | `simulacion_falla`; sin falla en base de trabajo |
| 14 | `README.md`, `BASE.md`, `AVANCE.md`, `MATRIZ-EJECUTADA.md`, `GUION-DEMOSTRACION.md`, `INFORME.md`, empaquetador | Reinicio, documentación y ZIP limpio | Reinicio conservó ID y estado; `uv run pytest -q` terminó en verde | `test_reinicio_conserva_identidad_y_estado`, `test_reglas_adicionales_revision_plazo_recompra_y_saldo`; 78 pruebas | `mock_prueba`; ZIP verificado al cierre |

## Capacidades declaradas

`GET /api/modulo-9/estado` reporta las 15 etapas como `implementado`, `autenticacion_clientes=true`, `chat_cliente_con_vault=true` y `origen_ia=recuperacion_determinista_sin_llamadas_de_pago`. Esa declaración describe código construido y probado con mocks; no acredita IA real, verificación bancaria ni despliegue. Los pendientes específicos de cada caso se conservan en la matriz ejecutada.
