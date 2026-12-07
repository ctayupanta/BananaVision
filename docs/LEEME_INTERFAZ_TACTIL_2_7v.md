# TAYULABS · Versión 2.7v — interfaz táctil de operación

Esta actualización conserva la arquitectura BananaVision anterior (motor `hibrido`, ONNX Runtime, reconocimiento por referencias ORB, registro SQLite, MQTT/HTTP, cámara USB y conteo por cruce). No cambia el contrato de datos.

## Pantalla principal

- La aplicación abre en **pantalla completa** por defecto; al iniciarse, intenta activar la cámara con la configuración ya guardada.
- La zona de operación muestra **únicamente** el logotipo TAYULABS suministrado, la imagen en vivo, el número de cajas del día en grande, la versión `2.7v` y el botón `CONFIGURACIÓN`.
- Las opciones de cámara, logos, cliente, MQTT, HTTP e historial **no se muestran** hasta validar el PIN.
- La imagen del logotipo se mantiene sin alteraciones en `assets/tayulabs_logo.png`; la aplicación recorta bordes transparentes solamente al mostrarla.
- Si no existe un modelo ONNX configurado o su carga falla, no intenta sustituirlo silenciosamente por otro motor. Se indica un problema para corregirlo en configuración.

## Primer acceso y PIN

1. Pulsa `CONFIGURACIÓN`.
2. La primera vez, crea un **PIN propio de 6 a 8 dígitos**, usando los botones del teclado numérico táctil. **No hay PIN predeterminado.**
3. Repítelo para confirmarlo. Entonces se abre el panel con las cuatro pestañas.
4. Para volver a la pantalla principal, pulsa `Cerrar y bloquear`.
5. En futuras aperturas del panel, necesitarás introducir el PIN. Puedes cambiarlo desde `Cambiar PIN` una vez desbloqueado. Para detener el programa desde la pantalla táctil, utiliza `Salir de la aplicación` dentro de este panel.

El PIN se almacena como un hash PBKDF2-SHA256 con sal aleatoria (no se guarda en texto plano) en `~/.local/share/bananavision_pi5/pin_admin.json`, protegido por permisos locales. Tras cinco PIN incorrectos, se aplica un bloqueo temporal. **Importante:** se trata de un bloqueo de acceso a la interfaz gráfica, no de cifrado de los archivos ni de una protección del sistema Linux ante acceso físico o privilegios del SO. No reemplaza medidas de producción.

## Registrar y eliminar logos

En `CONFIGURACIÓN → Logos y referencias`:

- Selecciona una marca existente en **Marcas registradas**: los campos Nombre e ID se rellenan y se muestran sus fotografías en la lista derecha.
- `Eliminar foto seleccionada`: elimina **solo** el recorte seleccionado. Puedes añadir luego fotografías nuevas conservando el mismo identificador.
- `Eliminar marca y todas sus fotos`: elimina la marca y las referencias asociadas, con confirmación. **Los conteos del historial se mantienen.**
- `📷 Tomar foto de logo y recortar`: usa la misma webcam ya activa; dibuja el rectángulo sobre el logo y pulsa `Guardar logo seleccionado`.
- `📷 Tomar foto de caja(s)`: guarda la captura original de la webcam en `~/.local/share/bananavision_pi5/dataset_entrada/` para **etiquetado y entrenamiento posterior**. No reentrena ni reemplaza el modelo ONNX automáticamente.
- `Subir fotografías`: mantiene la posibilidad de importar recortes y referencias existentes.

Los botones de captura están **solo** en `Logos y referencias`, no en la pantalla pública ni en la pestaña Cámara.

## Instalación o actualización desde 2.7

1. Cierra la aplicación anterior.
2. Si activaste previamente el servicio de conteo sin pantalla, detenlo para evitar competencia por la webcam: `sudo systemctl stop bananavision`.
3. Descomprime este ZIP. Copia/reemplaza los archivos del proyecto anterior desde la carpeta `bananavision_python_pi5`. **No borres la carpeta de datos** `~/.local/share/bananavision_pi5/`: allí están config, logos, ONNX descargados, capturas e historial.
4. Desde la carpeta del programa, ejecuta `chmod +x iniciar.sh instalar_raspberry.sh` y `./iniciar.sh`.
5. Si aparece el mensaje de que falta `.venv`, ejecuta una vez `./instalar_raspberry.sh` y luego `./iniciar.sh`.
6. No reinstales ni vuelvas a registrar tus logos si ya están guardados.

La aplicación utiliza un **bloqueo de proceso** para impedir que la interfaz gráfica y el servicio sin pantalla cuenten simultáneamente usando la misma carpeta de datos. Si otro contador está activo, detén ese proceso antes de abrir la interfaz.

### Desarrollo sin pantalla completa

Para visualizar una ventana normal (útil durante desarrollo), ejecuta:

```bash
BANANAVISION_WINDOWED=1 ./iniciar.sh
```

Esto no cambia la configuración permanente de la Raspberry.

## Comunicación de datos

Se conserva el payload exacto de tres propiedades:

```json
{
  "fecha": "2026-11-15T11:55:00-05:00",
  "logo_id": "dole",
  "cantidad_cajas": 1
}
```

No se envían imágenes de cámara, fotografías de cajas ni recortes de logos por MQTT/HTTP.

## Qué NO se implementa todavía

- **Arranque automático del programa gráfico tras encender la Raspberry Pi:** solicitado para una fase futura; esta versión inicia la webcam automáticamente **una vez que alguien abre la aplicación**.
- **Ejecutable cerrado/compilado y endurecimiento para despliegue a clientes:** también se reserva para producción. El PIN no impide acceder al código fuente por fuera de la interfaz.
- **Garantía de conteo industrial:** aún necesita validación del motor híbrido contra vídeo real de cajas juntas, incluyendo errores por cambios de iluminación, oclusiones y pérdida de seguimiento.

## Pruebas

`python3 -m unittest discover -s tests -v`

Incluye regresiones para PIN, límite de intentos, eliminación de una referencia conservando las demás, payload sin imágenes, bloqueo de dos procesos y motor híbrido existente.
