# Modelo público de correos de phishing

Ejecución local del 28 de noviembre de 2026 (Perú). Datos: `sahith002/phishing-email-dataset`, revisión `536179437b7d5ffc709cd003e3d063f07223affe`. La ficha declara inglés y LGPL-3.0 y atribuye el original a Cyber Cop en Kaggle; no se auditaron individualmente sus etiquetas.

Se leyeron 18 650 filas; se excluyeron 660 inválidas y 604 repeticiones del texto normalizado, quedando 17 386 registros. Se separaron 13 910 para desarrollo y 3476 para prueba, antes de construir vocabularios. Validación cruzada estratificada de tres pliegues y semilla 42: alfa 0.1, 1 y 10. Se eligió alfa 0.1 por F1 macro medio. Son configuraciones del mismo Naive Bayes multinomial, no tres arquitecturas diferentes.

Prueba reservada: exactitud 0.978136; precisión, sensibilidad y F1 macro 0.976557; 38 falsos positivos y 38 falsos negativos. Entrenamiento final: 5.143 s. Inferencia del componente: 0.358 ± 0.324 ms. El experimento completo duró 48.830 s en el equipo usado; repetirlo puede variar los tiempos. Los resultados por pliegue y por clase están en `training_results.json`.

La probabilidad es estadística sin calibrar. Se explica con contribuciones léxicas aditivas al logaritmo de las razones de probabilidad. Menos de tres términos distintos reconocidos produce abstención. No se ha validado generalización al español, a campañas nuevas ni a otro dataset. La deduplicación fue exacta tras normalización y truncamiento, sin agrupar campañas.

## Reproducir

Desde la raíz del repositorio, Python 3.11 o superior; entrenamiento y descarga usan biblioteca estándar:

```powershell
python scripts/download_public_phishing.py
python scripts/train_public_phishing.py
python -m pytest tests/research/test_public_phishing.py -q
```

La descarga comprueba SHA256. No se incorpora el CSV de 52 MB al repositorio. El entrenamiento regenera artefacto, particiones y métricas; conservar primero los resultados originales si se desean comparar ejecuciones. La ausencia de un artefacto válido produce HTTP 503, sin sustituirlo por resultados inventados.

## Integración comprobada

`postman_results.json` contiene un resumen sin credenciales de ocho solicitudes HTTP con 37 aserciones aprobadas. Se ejecutó el router real, autenticación JWT y PostgreSQL 16.14 nativo en un clúster local aislado. No se usó SQLite. La verificación de auditoría se conserva en `postgres_validation.json`. El lanzador `scripts/serve_phishing_validation.py` verifica este subsistema; no representa una ejecución integral de Ollama, Redis y recuperación vectorial.

Para repetir la colección, establecer `DATABASE_URL` hacia un PostgreSQL de pruebas y ejecutar el lanzador; este crea tablas y un usuario de prueba, por lo que debe utilizarse una base aislada. Después ejecutar `python scripts/create_phishing_api_checks.py` y `postman collection run postman/collections/phishing_public_model.json -e ops/local-validation/postman_environment.json`. El entorno contiene un JWT temporal y permanece ignorado por Git. Para pruebas de fallos y componentes se requieren las dependencias del backend y pytest; la integración requiere PostgreSQL y su controlador psycopg.

La licencia declarada para los datos no resuelve la licencia del código del proyecto, cuyo archivo LICENSE está vacío.

## Verificación metodológica independiente

La lista de comprobación del profesor se utilizó como criterio de auditoría, sin copiar sus consignas al artículo. El manuscrito conserva las ecuaciones, parámetros, selección y resultados necesarios para reproducir el estudio. `python scripts/audit_public_methodology.py` contrasta los pesos de Naive Bayes y las métricas con scikit-learn sobre las mismas particiones, comprueba separación y estratificación, y reconstruye las contribuciones de las 3476 predicciones de prueba. Requiere el archivo local `partitions.jsonl` generado por el entrenamiento, NumPy, SciPy y scikit-learn; el resultado es `methodology_audit.json`.

Esta comprobación es una verificación de implementación, no otro experimento de comparación entre algoritmos ni una validación externa. Se evaluó una arquitectura con tres configuraciones de alfa. No se ejecutó un estudio de comprensión de explicaciones por usuarios ni una prueba de interrupción y recuperación. R² y RMSE no se utilizaron para las etiquetas categóricas de este experimento. Los tiempos de inferencia informados excluyen explicación detallada y transporte HTTP.
