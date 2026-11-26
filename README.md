# Haven Studio v0.21 — Asset Workspace

## Actualizar
Cierra todas las consolas y pestañas antiguas. Extrae la carpeta `Haven-Studio-v0.21` y ejecuta `start.bat`. Conserva `%LOCALAPPDATA%\Haven Studio`: allí están los recursos, configuraciones, borradores y CodeWalker. No es necesario reinstalar el motor si ya existe. No se incluyen datos de usuario.

## Buscador
- Consultas de GitHub y Cfx.re en paralelo, caché limitada a 5 minutos para respuestas correctas, eliminación de duplicados, búsqueda por marcas, cancelación de respuestas obsoletas en el navegador.
- Las tarjetas verifican metadatos al acercarse al área visible, con un máximo de cuatro consultas concurrentes. Las fotografías se cargan de forma diferida; no se inventan imágenes. Filtros compactos y explicación cuando ocultan todos los resultados. La opción de precio sin confirmar no convierte un recurso en gratuito.
- Un candidato a descarga no es un ZIP ya verificado. La comprobación del archivo y Defender se mantienen durante la importación. Se puede pegar una publicación pública de Cfx.re o un enlace compatible mediante Importar enlace. No se evitan autenticación, captcha o pago; RAR y 7z no se admiten.

## Instalación
Pulsa Instalar en FiveM desde el editor o Mis recursos. Selecciona un servidor detectado o el archivo server.cfg mediante el selector de Windows (también acepta la ruta de la carpeta). Revisa la variante estática y autoriza la instalación. Haven guarda la textura activa, comprueba que no haya otros borradores pendientes, analiza con Defender, copia el recurso a resources/[haven], respalda server.cfg y añade ensure. Si dispones de RCON local, puedes facilitar contraseña y puerto para intentar activarlo; la contraseña no se almacena. Sin RCON, copia los comandos para Live Console de txAdmin. No se sobrescriben recursos existentes; la activación y el spawn deben comprobarse. La detección de servidores está limitada a ubicaciones habituales y no identifica por sí sola qué perfil está activo.

## Texturas
El selector de superficies busca por nombre exacto o hash y contempla los YTD padre locales. Si solo existe una textura compartida o integrada, se puede consultar su origen y exportar su vista PNG cuando esté disponible. No se modifica GTA V ni se reescriben texturas integradas en YFT. El editor mantiene los mecanismos de guardado de v0.19.

## Pruebas y límites
88 pruebas de Python superadas, incluyendo búsquedas simuladas, configuración y detección de carpetas de servidor. Pruebas de materiales y selección UV/hover con WebGL simulado. Prueba de navegador Chromium con API simulada de filtros vacíos, recuperación de resultados y asistente de instalación. No se han probado descargas online reales, selector nativo Windows, Defender, FXServer ni renderizado WebGL real. No se garantiza compatibilidad con todos los recursos ni se han medido tiempos en el equipo del usuario.

## v0.21 — guardado e instalación
- La ampliación de `blank` valida una ranura de decoración de un material de pintura con UV reales (paint3/4/6/7 y samplers explícitos), el diccionario local, el índice y la textura original transparente. Si otros materiales usan ese mismo nombre, también pueden cambiar; se avisa. No se editan los archivos de GTA V.
- Ampliación de plantillas DXT3, DXT5, BC7 UNORM y BGRA/RGBA compatibles, conservando formato y mipmaps. Se verifica el YTD reconstruido antes de sustituirlo. Los formatos no admitidos o archivos dañados siguen bloqueados.
- Borradores recuperables: si falla el YTD se conserva el PNG, se permite cambiar de textura cuando el borrador queda guardado y se intentan reconstruir todos los borradores del recurso antes de instalar/exportar. No se instala si alguno sigue pendiente.
- Si ya instalaste este mismo proyecto mediante Haven, puedes marcar la opción de actualizarlo. Se conserva una copia del recurso anterior, se evita duplicar `ensure` y se mantienen los controles de Defender y colisiones. No sobrescribe recursos ajenos. Ejecuta `refresh` y `ensure nombre` en txAdmin para activar la versión.
- Pruebas: 97 pruebas Python, 19 comprobaciones de materiales JS y prueba de selección/visor con WebGL simulado; navegador Chromium con backend simulado. No se ha ejecutado CodeWalker, Defender ni FXServer en Windows. No se dispone del ZIP Coquette E10. La variante estática puede omitir configuraciones de luces/extras/tuning dañadas o scripts del autor; no garantiza funcionamiento idéntico al original.
