# secbot

El análisis de correos incorpora un Naive Bayes multinomial entrenado con un dataset público fijado por revisión y SHA256, explicación léxica, abstención y auditoría en PostgreSQL. No se utiliza SQLite para los resultados nuevos.

- [Dataset, métricas y reproducción](docs/research/benchmark/public_email/README.md)
- [Arquitectura y diagramas con PostgreSQL](docs/architecture.md)
- [Contrato del endpoint de análisis](docs/phishing-api.md)
- [Configuración local de pruebas JMeter](ops/jmeter/README.md)

La prueba reservada incluyó 3476 correos en inglés: exactitud 97,81 % y F1 macro 0,9766. Se verificó el router autenticado y su persistencia con PostgreSQL 16.14, ocho solicitudes HTTP y 37 aserciones aprobadas. Estos resultados no establecen desempeño en español ni validación integral de los servicios de asistencia documental.
