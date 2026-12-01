# Arquitectura de SecBot con PostgreSQL

El análisis de correos utiliza un Naive Bayes multinomial entrenado con datos públicos. Su salida incluye procedencia, abstención y contribuciones de términos. Las reglas adicionales se presentan como señales auxiliares. El resultado se registra mediante la tabla `audit_log` existente de PostgreSQL; no se almacena el correo completo en esta nueva ruta.

```mermaid
flowchart TD
    U[Usuario autenticado] --> UI[Interfaz React]
    UI --> API[FastAPI y JWT]
    API --> MAIL[Análisis de correo]
    MAIL --> NB[Naive Bayes público y explicación léxica]
    MAIL --> RULES[Señales heurísticas auxiliares]
    MAIL --> PG[(PostgreSQL 16 audit_log)]
    API --> CHAT[Asistencia documental RAG]
    CHAT --> OLLAMA[Ollama local]
    CHAT --> VECTOR[(PostgreSQL con pgvector)]
    CHAT --> REDIS[Redis]
```

El subsistema de correo y su persistencia en PostgreSQL 16.14 fueron comprobados con solicitudes reales. El diagrama también muestra componentes existentes de asistencia documental; Ollama, Redis y pgvector no se volvieron a evaluar en esta ejecución.

```mermaid
flowchart TD
    DATA[CSV público fijado por revisión y SHA256] --> CLEAN[Normalización y deduplicación]
    CLEAN --> SPLIT[Separación estratificada semilla 42]
    SPLIT --> DEV[Desarrollo 13910]
    SPLIT --> TEST[Prueba reservada 3476]
    DEV --> CV[3 pliegues alfas 0.1 1 10]
    CV --> FIT[Ajuste final alfa 0.1]
    FIT --> MODEL[Artefacto JSON versionado]
    MODEL --> EVAL[Evaluación final]
    TEST --> EVAL
    MODEL --> API[Inferencia en FastAPI]
    API --> PG[(PostgreSQL 16 auditoría)]
```

El vocabulario se construye dentro de cada pliegue de entrenamiento. La prueba reservada interviene únicamente en la evaluación final. Los diagramas de esta página se mantienen como código Mermaid editable junto con la documentación técnica.
