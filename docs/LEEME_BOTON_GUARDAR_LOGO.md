# BananaVision 2.6.1 — Botón Guardar logo corregido

En la versión 2.6, el botón **Guardar logo seleccionado** estaba al pie de una ventana de recorte de tamaño fijo y podía quedar fuera de la pantalla (especialmente con webcam 1080p y escritorio 1024×600 o 1280×720).

## Cómo guardar una captura de logo

1. En **Logos y referencias**, selecciona una marca o escribe **Nombre comercial** e **ID del logo**.
2. Inicia la webcam en **Cámara y conteo**.
3. Pulsa **Tomar foto de logo (recortar)**.
4. Selecciona el logo arrastrando el mouse en la fotografía congelada.
5. En la parte **superior** de esa ventana, pulsa **Guardar logo seleccionado** o presiona **Ctrl+S** / **Enter**.
6. Aparecerá **Referencia registrada**. Si el logo no tiene textura suficiente, aparecerá un mensaje de error y conviene capturar otro ángulo.

Esta versión reduce solo la **vista previa** para caber en el monitor; el recorte se realiza sobre la fotografía original de la webcam. El botón se habilita después de una selección válida. La acción Cancelar o **Esc** no guarda nada.

## Instalación

Con BananaVision cerrado, sustituye los archivos de código de la versión anterior por los del ZIP. Si ya tienes BananaVision 2.6 instalado, basta reemplazar `dialogo_foto_logo.py` dentro de la carpeta del programa. No borres la carpeta de datos local de BananaVision (contiene marcas, fotografías y conteos).

Inicia con `./iniciar.sh`. No se requieren dependencias nuevas.
