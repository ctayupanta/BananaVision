# Seguridad y divulgación responsable

**Estado:** software en etapa MVP, no auditado para despliegues industriales críticos.

## No publiques información sensible

No subas ninguno de estos archivos o carpetas desde una Raspberry en producción:

- `~/.local/share/bananavision_pi5/` (o la carpeta `BANANAVISION_DATA`).
- `config.json`, `pin_admin.json`, `eventos.sqlite3`, fotografías de cliente, tokens HTTP, contraseñas MQTT y modelos privados.
- Vídeos y fotos reales de líneas de producción sin autorización explícita.

El PIN protege la interfaz local, pero no es un sistema de control de acceso del sistema operativo. Restringe el acceso físico y remoto de la Raspberry.

## Recomendaciones de despliegue

- Usa MQTT con TLS y HTTPS con validación de certificados.
- Crea credenciales específicas por cliente y rota secretos periódicamente.
- No abras innecesariamente puertos entrantes; la aplicación publica eventos como cliente.
- Supervisa los errores, almacenamiento, temperatura y precisión del conteo.
- Realiza pruebas manuales antes de asociar este software con facturación o procesos críticos.

## Reportar vulnerabilidades

Evita publicar contraseñas, tokens, explotaciones contra instalaciones reales o datos de clientes en incidencias públicas. Usa un canal privado de contacto con los mantenedores del repositorio; configura la opción **Report a vulnerability** de GitHub antes de abrir reportes de seguridad.
