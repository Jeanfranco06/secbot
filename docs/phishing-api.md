# Análisis de correos con modelo entrenado y PostgreSQL

`POST /api/v1/chat/analyze-email` conserva su URL y autenticación bearer JWT.
Acepta `sender` (hasta 512 caracteres), `subject` (1000) y `body` (20000).
Al menos asunto o cuerpo debe contener texto. El modelo procesa asunto y cuerpo,
normaliza espacios y limita la entrada a 5000 caracteres, igual que al entrenar.

La respuesta conserva `verdict`, `verdict_level`, `risk_score`, `red_flags`,
`sender_analysis`, `iocs_found` y `recommendations`. Añade `analysis_mode`,
`trained_model`, `heuristic_score`, `iocs`, `analysis_id` y `processing_ms`.
Las señales heurísticas son complementarias y no cambian la etiqueta estadística.

`trained_model` identifica versión, hash del artefacto, dataset y revisión,
idioma, etiqueta, puntuación y contribuciones por palabra. Las probabilidades no
están calibradas. La etiqueta binaria usa umbral 0,5. El veredicto de interfaz
usa los intervalos del puntaje 0–34, 35–64 y 65–100 como niveles de revisión,
sin atribuirles una probabilidad operacional validada.

Con menos de tres términos conocidos el modelo se abstiene: `label=null`,
`phishing_probability=null`, `risk_score=null` y `abstained=true`. Una abstención
requiere revisión humana y no se muestra como un correo seguro.

Una respuesta exitosa registra en `audit_log` de PostgreSQL la procedencia del
modelo, etiqueta, puntuación, hash del contenido y longitud. No almacena el
remitente, asunto, cuerpo ni términos de explicación en esa auditoría.

Errores: 401 por token inválido; 401 o 403 sin credenciales según versión de
FastAPI; 422 por contenido vacío o demasiado largo; 503 por artefacto ausente o
inválido o si falla la persistencia PostgreSQL. No se sustituye silenciosamente
el modelo por reglas cuando falta el artefacto.

El esquema OpenAPI se obtiene de FastAPI. La colección local
`postman/collections/phishing_public_model.json` verifica este contrato contra
el router de producción con autenticación real y PostgreSQL aislado. El lanzador
`scripts/serve_phishing_validation.py` evita cargar el resto de servicios RAG;
su ejecución no establece el funcionamiento integral de chat, Ollama o pgvector.
