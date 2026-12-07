# TAYULABS 2.7v · Ajuste de presentación (15 nov 2026)

Esta actualización conserva el motor híbrido y el funcionamiento de BananaVision 2.7v.

## Cambios
- Pantalla pública blanca, con logo PNG original de TAYULABS (isotipo y palabra completos, sin estirarlo).
- Un contador adaptable que muestra 3.000, 12.500, 1.000.000 y otros valores sin recortar cifras.
- Logo pequeño de TAYULABS también en la cabecera del panel de Configuración (después del PIN).
- Título público mínimo: solo logo, versión 2.7v y botón Configuración; cámara y contador abajo.
- No modifica datos de conteo, base SQLite, PIN, referencias de logos, motor ONNX, MQTT ni HTTP.

## Actualización desde la anterior 2.7v
1. Cierra la app y detén el servicio anterior si se ejecuta en paralelo.
2. Sustituye los archivos de la carpeta `bananavision_python_pi5` por los de este paquete.
3. No borres `~/.local/share/bananavision_pi5/` ni la ruta personalizada de tus datos.
4. Ejecuta `./iniciar.sh` desde la carpeta del programa.
5. No hace falta reinstalar dependencias si ya funcionaba 2.7v.

## Comprobar la pantalla
- En la vista pública, comprueba que el logotipo y nombre aparecen sobre fondo blanco.
- Entra con PIN a Configuración para ver el logo pequeño en la barra superior.
- El conteo no se reinicia: la cifra mostrada es el total de **hoy** calculado de la tabla de eventos.
- El separador de miles en pantalla es punto, solo a nivel visual. No cambia el JSON MQTT/HTTP.
- Resoluciones de 1024×600 y mayores son el objetivo inicial; en otras pantallas el contador ajusta la fuente automáticamente.
