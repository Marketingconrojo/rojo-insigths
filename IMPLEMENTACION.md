# ROJO INSIGTHS 1.3 — Despliegue de piloto privado

**Solo cuentas y conversaciones de prueba.** No apto para producción ni para datos reales de clientes sin revisión de seguridad, privacidad y políticas de Meta. No contiene credenciales. No cambia la identidad visual de v1.2.

## 1. Preparar cuentas
- GitHub: crear repositorio **privado**, por ejemplo `rojo-insigths-piloto`.
- Render: crear cuenta en https://render.com/.
- Meta for Developers: https://developers.facebook.com/. Crear una app con los casos de uso empresariales pertinentes, habilitar WhatsApp y utilizar el número de prueba. Tomar nota del App Secret y del Phone Number ID (no el número de teléfono ni el ID de WABA). Instagram requiere una cuenta profesional de prueba y configuración de Instagram Messaging.
- No enviar contraseñas, secretos ni tokens por chat o subirlos a GitHub.

## 2. Publicar
1. Descomprimir el ZIP. Subir los archivos de esta carpeta a la raíz del repositorio privado (incluyendo `render.yaml`, `start.sh`, `app.py`, `requirements.txt`). No subir bases de datos ni secretos.
2. En Render, New > Blueprint; conectar GitHub y seleccionar el repositorio. Revisar `render.yaml`. El plan Starter y el disco de 1 GB son de pago: confirmar el total antes de aplicar el Blueprint. Render generará INSIGHT_PASSWORD y META_VERIFY_TOKEN. Introducir META_APP_SECRET y WA_PHONE_IDS con los valores de la app/número de prueba. Para un canal que no uses, puedes introducir `disabled` como marcador provisional y retirarlo después.
3. Alternativamente crear Web Service Python con build `pip install -r requirements.txt`, start `sh start.sh`, health path `/healthz`, disco de 1 GB en `/opt/render/project/src/storage`, variables según render.yaml. Si introduces claves manualmente, usa valores aleatorios largos para contraseña y token (distintos entre sí). No uses los secretos de test_live.py fuera de pruebas locales.
4. Tras el deploy, abrir la URL HTTPS que Render asigna. El usuario es `admin` y la contraseña es el valor privado de INSIGHT_PASSWORD en Render. `/healthz` verifica que el proceso responde; no certifica conexión con Meta.

## 3. Conectar Meta en modo prueba
1. En Meta, configurar callback `https://<tu-servicio>.onrender.com/webhooks/meta` y el valor de META_VERIFY_TOKEN. El endpoint responde al challenge y valida la firma HMAC de las notificaciones usando el App Secret.
2. Suscribir los campos pertinentes y la cuenta/número de prueba según el producto de Meta; verificar las suscripciones a nivel de cuenta. Para WhatsApp: `messages`, y `smb_message_echoes` si aplica a Coexistence. Para Instagram: eventos de mensajes y ecos según la modalidad habilitada. `WA_PHONE_IDS` y `IG_ACCOUNT_IDS` son listas de IDs autorizados separados por comas. Guardar variables y desplegar de nuevo si cambian.
3. Enviar mensajes ficticios desde y hacia la cuenta de prueba, verificar que ambos sentidos estén presentes en el panel. Algunos mensajes salientes no se entregan por webhook; si faltan, integrar el proveedor de envío o usar una bandeja de entrada instrumentada. No se debe concluir que no hubo respuesta cuando el canal es incompleto.
4. Abrir el panel > Conexión en vivo > iniciar sincronización. La interfaz consulta cada cinco segundos mientras está abierta. El servidor almacena mensajes mientras funciona incluso con el panel cerrado. Las reglas se ejecutan en el navegador; no hay IA generativa ni alertas en segundo plano.
5. Confirmar que tras un nuevo deploy la base persiste en el disco. Probar revocación de acceso y eliminación de datos ficticios; desuscribir Meta antes de eliminar la base y sus copias.

## 4. Pruebas locales
`python -m unittest test_live test_wsgi -v` (sin dependencias de terceros; usa eventos simulados). Se cubren challenge, autenticación, firmas, duplicados, IDs no autorizados, entradas/salidas simuladas y lectura de datos. No prueba Meta real, Gunicorn en Render ni seguridad de producción. Para probar el servidor anterior de desarrollo, ver LEEME.txt.

## 5. Antes de comercializar
Implementar multiempresa con aislamiento, inicio de sesión y roles individuales, OAuth/Embedded Signup, controles de retención y borrado, cifrado/gestión de secretos, límites de peticiones, respaldo y monitoreo, auditoría en worker, IA contextual con evidencia y validación humana, integración CRM, pruebas de carga y seguridad, autorizaciones y revisión de Meta, privacidad y condiciones de servicio. Facturación y telefonía son fases posteriores. No conectar el número principal sin comprobar coexistencia y consecuencias de migración.

Referencias oficiales:
- https://render.com/docs/blueprint-spec
- https://render.com/docs/disks
- https://developers.facebook.com/docs/graph-api/webhooks/getting-started/
- https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/
- https://developers.facebook.com/documentation/business-messaging/instagram-messaging/
