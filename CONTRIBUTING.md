# Contribuir a BananaVision

¡Gracias por interesarte en mejorar este proyecto de TAYULABS!

1. Abre una issue explicando el problema o mejora propuesta.
2. Crea una rama para el cambio y mantén el alcance pequeño.
3. Incluye pruebas automatizadas para cambios de conteo, seguimiento, integraciones o seguridad.
4. Ejecuta `python3 -m unittest discover -s tests -v` con entorno gráfico o `xvfb-run -a`.
5. Nunca incluyas credenciales, imágenes privadas ni modelos de terceros sin licencia de redistribución.
6. Envía un pull request con resumen, pruebas realizadas y, para cambios de UI, una captura libre de datos de clientes.

## Cambios prioritarios

- Separación de cajas físicamente pegadas sin duplicar el conteo.
- Validación con vídeos anotados y métricas reproducibles.
- Optimización de FPS para Raspberry Pi 5 / ARM64.
- Mejora de accesibilidad y experiencia táctil.
- Manejo robusto de pérdida de cámara y red.

El código contribuido debe poder distribuirse bajo la licencia MIT de este repositorio. No incorpores código o datasets incompatibles con esa licencia.
