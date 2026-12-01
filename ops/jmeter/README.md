# Configuración de los planes locales

`secbot_health_stress.jmx` consulta `/health`; `secbot_login_stress.jmx` consulta `/api/v1/auth/login`. Sus resultados corresponden a esas rutas, no al análisis de correo ni al flujo completo de RAG.

El plan de login obtiene el cuerpo JSON de la propiedad JMeter `login_body`. Guarda los datos de una cuenta de pruebas en un archivo local ignorado por Git, por ejemplo `ops/local-validation/jmeter-user.properties`:

```properties
login_body={"email":"usuario@example.invalid","password":"CAMBIAR_LOCALMENTE"}
```

Sustituye los valores dentro de ese archivo y carga las propiedades al ejecutar el plan:

```powershell
jmeter -n -t ops/jmeter/secbot_login_stress.jmx -q ops/local-validation/jmeter-user.properties -l ops/local-validation/login.jtl
```

Los scripts `run_escalation.ps1`, `run_fine_tuning.ps1` y `run_spike_test.ps1` cargan ese archivo automáticamente y comprueban su existencia antes de ejecutar el plan. Los resultados JTL y los entornos de validación permanecen locales. El plan no incorpora contraseñas ni JWT estáticos.
