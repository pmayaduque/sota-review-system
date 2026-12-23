# Instalar el descargador (una sola vez)

Sirve para todos los estudios. Es más cómodo en un computador; después no hay que volver a abrirlo.

1. Entra a [script.google.com](https://script.google.com) con la cuenta de Google donde está la carpeta `SOTA reviews`.
2. Pulsa **Nuevo proyecto** y ponle un nombre, por ejemplo *Descargador SOTA*.
3. Borra lo que aparece en el editor y pega todo el contenido de [`Code.gs`](Code.gs). Guarda.
4. En la barra superior elige la función **install** y pulsa **Ejecutar**.
5. Google pide permiso. Como el script es tuyo y no está publicado, muestra "Google no ha verificado esta aplicación": pulsa **Configuración avanzada** y luego **Ir a Descargador SOTA**. Revisa los permisos y acepta.
6. Abajo debe aparecer: *Listo: el descargador quedó instalado*.

Para comprobarlo, mira en Drive `SOTA reviews/_downloader/status.json`: se actualiza cada 10 minutos.

## Opcional: clave gratuita de OpenAlex

OpenAlex responde sin clave, pero con pocas búsquedas al día. Para tener más, crea una cuenta en [openalex.org](https://openalex.org), copia tu clave en [openalex.org/settings/api](https://openalex.org/settings/api) y guárdala tú en el script: **Configuración del proyecto > Propiedades del script**, con el nombre `OPENALEX_KEY`. No la envíes por el chat.

## Qué permisos pide y para qué

- **Drive:** leer las solicitudes y guardar los PDF. Google no permite limitarlo a una carpeta, así que el permiso cubre todo tu Drive. El código solo usa `SOTA reviews`.
- **Conectarse a servicios externos:** buscar en arXiv, OpenAlex y Crossref, y descargar las copias abiertas.
- **Administrar activadores:** el temporizador.

No pide ni guarda contraseñas, y no entra a la UdeA ni a las editoriales con tu cuenta.

## Detenerlo o actualizarlo

- **Detener:** ejecuta la función **uninstall**.
- **Actualizar:** pega la nueva versión de `Code.gs`, guarda y ejecuta **install** otra vez.

## Límites

Google permite a una cuenta personal un tiempo limitado de temporizadores al día. Si se alcanza, continúa solo al día siguiente. Los archivos de más de 50 MB no se pueden procesar.
