# Cómo publicar BananaVision en GitHub

## Opción 1: desde la web

1. Entra a https://github.com/new e inicia sesión.
2. Nombre del repositorio sugerido: `BananaVision`.
3. Selecciona **Public**.
4. No añadas README, `.gitignore` ni licencia desde GitHub: ya están en esta carpeta.
5. Crea el repositorio vacío.
6. Descomprime el ZIP entregado, abre **Add file → Upload files** y arrastra **los archivos y carpetas extraídos**, no el ZIP sin descomprimir.
7. Confirma el commit inicial.

## Opción 2: con Git (recomendada para futuras actualizaciones)

Tras descomprimir el ZIP y abrir una terminal **dentro de la carpeta** que contiene `README.md`:

```bash
git init
git branch -M main
git add .
git status
git commit -m "Publicar BananaVision 2.7v open source"
git remote add origin https://github.com/TU-USUARIO/BananaVision.git
git push -u origin main
```

Reemplaza `TU-USUARIO` con tu cuenta y crea primero el repositorio remoto vacío en GitHub. Para autenticarte, usa tu acceso de GitHub/SSH o credencial válida; GitHub no admite contraseña de cuenta para `git push` sobre HTTPS.

## Antes de pulsar Public

- [ ] Verifiqué que soy titular o tengo permiso para licenciar el código.
- [ ] Revisé `LICENSE` (MIT) y la excepción de marca de TAYULABS.
- [ ] No hay credenciales, PIN, bases de datos, fotos reales de clientes ni pesos ONNX de terceros.
- [ ] Quiero que este código concreto sea públicamente reutilizable bajo MIT.
- [ ] Probé la aplicación en mi hardware; el MVP no es un contador industrial certificado.

**Nota:** una vez publicado bajo MIT, terceros pueden usar y redistribuir esa versión (también comercialmente) cumpliendo la licencia. Hacer privado el repositorio después no revoca las copias ya distribuidas. Los desarrollos futuros independientes pueden publicarse bajo otras condiciones si eres titular de sus derechos.
