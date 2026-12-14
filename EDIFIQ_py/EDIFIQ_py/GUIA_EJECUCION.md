# Guía para instalar y ejecutar EDIFIQ en otro computador

Esta guía describe una instalación local en Windows. El proyecto se probó con
Python 3.14.7 y MySQL Community Server 8.4. No es una guía de despliegue para
publicar el sistema en Internet.

## 1. Archivos y programas necesarios

Antes de comenzar, asegúrate de tener:

- El proyecto completo, incluido [`manage.py`](./manage.py) y
  [`requirements.txt`](./requirements.txt).
- Python 3.14 instalado. Se recomienda usar la misma versión probada en el
  computador actual.
- MySQL Community Server 8.4 instalado y en ejecución. MySQL Workbench se
  recomienda para importar el volcado siguiendo estos pasos.
- El volcado SQL de EDIFIQ que se compartió por separado.
- Si se necesitan las funciones que consultan el esquema legado, el archivo
  `edifiq_legado.sqlite3` del computador actual. Este archivo está excluido
  por `.gitignore`, no se genera desde el volcado MySQL y debe copiarse
  manualmente a la carpeta raíz del proyecto.

> **El volcado SQL compartido no está actualmente guardado como archivo dentro
> de este proyecto.** Antes de trasladarlo, guárdalo en
> `sql\edifiq_mysql_8_4.sql` y copia ese archivo al otro computador.

## 2. Instalar y preparar MySQL

1. Instala MySQL Community Server 8.4 e inicia su servicio.
2. Comprueba el puerto configurado en la instalación. El proyecto usa `3308`
   por defecto; si MySQL está escuchando en el puerto habitual `3306`, se puede
   dejar así y ajustar `DB_PORT` en `.env` más adelante.
3. Abre MySQL Workbench, conéctate como administrador local y abre
   `sql\edifiq_mysql_8_4.sql`.
4. Ejecuta el script completo. Este crea la base `edifiq`, sus tablas y datos
   iniciales.

> **Advertencia:** el script contiene `DROP DATABASE IF EXISTS edifiq`. Al
> ejecutarlo se elimina y vuelve a crear cualquier base que ya se llame
> `edifiq`. No lo ejecutes sobre una base con datos que quieras conservar;
> realiza primero un respaldo y confirma que estás conectado al servidor
> correcto.

Después de importar la base, crea un usuario local para la aplicación desde
Workbench, conectado como administrador. Reemplaza el texto de ejemplo por una
contraseña nueva y segura:

```sql
CREATE USER 'antony'@'127.0.0.1' IDENTIFIED BY 'REEMPLAZAR_POR_UNA_CLAVE_SEGURA';
GRANT ALL PRIVILEGES ON edifiq.* TO 'antony'@'127.0.0.1';
FLUSH PRIVILEGES;
```

Si ya existe ese usuario, no repitas `CREATE USER`: cambia su contraseña con
`ALTER USER` o configura `.env` para usar otra cuenta. El usuario de aplicación
solo necesita permisos sobre `edifiq`; no uses la cuenta administrativa de
MySQL en `.env`.

## 3. Crear el entorno de Python

Abre PowerShell en la carpeta que contiene `manage.py` y ejecuta:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Si PowerShell no permite activar el entorno, puedes llamar directamente a sus
ejecutables:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 4. Configurar `.env`

Copia la plantilla y edita el archivo `.env` que queda junto a `manage.py`:

```powershell
Copy-Item .env.example .env
```

Configura al menos los valores de la base de datos. El puerto debe coincidir
con el que está usando el servicio MySQL:

```dotenv
DB_NAME=edifiq
DB_USER=antony
DB_PASSWORD=REEMPLAZAR_POR_LA_CLAVE_DE_MYSQL
DB_HOST=127.0.0.1
DB_PORT=3308
```

La plantilla `.env.example` usa inicialmente el backend de consola: **no envía
correos por Internet**, solo los imprime en la terminal. Para activar el envío
real, cambia en `.env` el backend y completa todos los datos SMTP. Ejemplo
para Brevo:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp-relay.brevo.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=USUARIO_SMTP
EMAIL_HOST_PASSWORD=CLAVE_O_LLAVE_SMTP
DEFAULT_FROM_EMAIL="EDIFIQ <CORREO_REMITENTE_VERIFICADO>"
EMAIL_TIMEOUT=15
```

Usa las **credenciales SMTP** del proveedor: en Brevo, el usuario SMTP y la
llave SMTP son distintos de la clave de acceso a la cuenta y de la API key. El
remitente (`DEFAULT_FROM_EMAIL`) debe estar verificado/autorizado en el
proveedor. Para el puerto 587 usa TLS y deja SSL desactivado; si tu proveedor
requiere el puerto 465, normalmente se usa `EMAIL_USE_TLS=False` y
`EMAIL_USE_SSL=True`. No actives TLS y SSL al mismo tiempo.

Después de guardar `.env`, detén y vuelve a iniciar `runserver`. Las variables
de entorno que ya estén definidas en Windows tienen prioridad sobre `.env` y
pueden reemplazar sus valores; abre una terminal nueva si acabas de cambiarlas.
Para ver solo los nombres de las variables de correo activas en PowerShell (sin
mostrar sus valores ni contraseñas), ejecuta:

```powershell
Get-ChildItem Env: | Where-Object { $_.Name -match '^(EMAIL_|DEFAULT_FROM_EMAIL)' } | Select-Object -ExpandProperty Name
```

Si aparece una variable vieja, quítala de las variables de entorno de Windows
o elimínala de la sesión actual con `Remove-Item Env:NOMBRE_DE_VARIABLE` y
vuelve a ejecutar el comando de prueba.
No muestres ni compartas `EMAIL_HOST_PASSWORD`.

Antes de probar las notificaciones desde la aplicación, envía un correo de
prueba a una dirección que puedas revisar:

```powershell
python manage.py probar_correo antonymercadobet56@gmail.com
```

El comando muestra backend, servidor, puerto, cifrado, remitente y si hay
autenticación configurada; nunca muestra la contraseña. Con backend SMTP,
confirma que el servidor aceptó un correo de prueba. Esto no garantiza que el
destinatario lo vea en la bandeja de entrada: revisa también spam y el panel
del proveedor. Con backend de consola, el comando avisa que solo imprimió el
mensaje y no lo entregó.

Las notificaciones de recibos, visitas, reservas, paquetes y recuperación se
procesan después de guardar el registro. Si el comando de prueba funciona pero
una notificación no llega, revisa que la persona tenga el correo correcto y
que la terminal de `runserver` no muestre un error SMTP. En desarrollo el
envío de notificaciones se ejecuta en segundo plano; mantén el servidor activo
mientras se procesa.

No compartas ni subas `.env`: contiene contraseñas y credenciales. El archivo
está excluido por `.gitignore`; comparte únicamente `.env.example`, que sirve
como plantilla sin secretos. Las variables ya definidas en Windows tienen
prioridad sobre los valores del archivo.

## 5. Comprobar y ejecutar el proyecto

Con el entorno virtual activo, ejecuta:

```powershell
python manage.py check
python manage.py check --database default
python manage.py runserver 127.0.0.1:8000
```

Abre <http://127.0.0.1:8000/> en el navegador. Mantén abierta la terminal
mientras uses el sistema; `Ctrl+C` detiene el servidor.

### Carga masiva de personas

Entra con una cuenta de Administrador y abre el módulo **Personas**. Usa
**Subida masiva** para descargar la plantilla `.xlsx`, completarla y cargarla.
La carga acepta hasta 5.000 filas y archivos de hasta 5 MB. Si una fila
contiene errores, no se guarda ningún registro; corrige las filas indicadas y
vuelve a cargar el archivo. Los registros existentes se actualizan por tipo y
número de documento. La plantilla también permite vincular cada persona a un
apartamento existente.

La base de datos principal ya se crea con el volcado SQL. Las tablas de negocio
se consideran externas a las migraciones de Django; por eso `migrate` no
sustituye la importación del SQL ni debe usarse para reconstruir ese esquema.

### Validaciones de formularios

- Los nombres y apellidos admiten hasta 35 caracteres. Los campos de texto
  tienen límites de longitud y validaciones acordes con su tipo. Los documentos
  CC, CE y TI admiten entre 6 y 10 dígitos; el NIT, entre 9 y 10 dígitos; y el
  pasaporte, entre 6 y 20 caracteres alfanuméricos. Teléfonos, correos y
  periodos también se validan según su formato.
- La búsqueda para recuperar cuentas no solicita tipo de documento y por ello
  admite únicamente números de 6 a 10 dígitos.
- La descripción de un paquete admite hasta 255 caracteres. En una base
  existente, ejecuta `sql\upgrade_paquete_descripcion.sql` en MySQL Workbench
  para ampliar la columna antes de guardar descripciones más largas.
- La fecha de llegada de recibos admite desde 14 días atrás hasta 2 meses
  adelante. La recepción de paquetes admite desde hace 7 días hasta el momento
  actual. Ambos límites se validan en el formulario y en el servidor.
- Las horas deben tener un formato válido; las reservas no permiten horas de
  inicio y fin iguales. Se conserva el comportamiento existente que permite
  reservas que terminan al día siguiente.
- Los reportes PDF identifican al usuario y el rol que los generaron, usan una
  paleta de colores más contrastada y ajustan el ancho de las columnas según
  los encabezados y el contenido.

## 6. Datos de prueba y seguridad

- El SQL incluye datos y cuentas de demostración. Revisa los comentarios del
  propio script para las credenciales de prueba y cámbialas antes de usar
  información real.
- `edifiq_legado.sqlite3` es una base SQLite distinta de la base MySQL
  `edifiq`. Si se requiere el módulo legado, copia el archivo original a la
  raíz del proyecto; no lo reemplaces por `db.sqlite3` ni por `db_prueba.sqlite3`.
- La configuración actual de Django está preparada para desarrollo local
  (`DEBUG=True`, clave de desarrollo y hosts locales). No expongas el servidor
  a una red pública con esos valores; un despliegue real requiere configuración
  de producción y secretos propios.

## 7. Problemas frecuentes

- **No conecta con MySQL:** confirma que el servicio está iniciado y que
  `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` y `DB_PASSWORD` coinciden con la
  instalación y los permisos del usuario.
- **Acceso denegado:** comprueba que la cuenta MySQL fue creada para
  `127.0.0.1` y que tiene permisos sobre `edifiq`.
- **El comando dice que usa consola:** configura el backend SMTP en `.env` y
  reinicia `runserver`; la consola nunca entrega mensajes.
- **Error de autenticación SMTP (por ejemplo, 535):** verifica usuario y llave
  SMTP en el panel del proveedor; no uses la contraseña de la cuenta ni la API
  key salvo que el proveedor indique explícitamente que sirven para SMTP.
- **Tiempo de espera o no conecta:** confirma internet, host y puerto SMTP, y
  que el firewall/antivirus o la red no bloqueen la salida por el puerto 587.
  En PowerShell puedes comprobar la conexión con
  `Test-NetConnection smtp-relay.brevo.com -Port 587`.
- **El servidor acepta el correo, pero no aparece:** revisa spam, el remitente
  autorizado y el registro de entregas/rechazos del proveedor.
- **No llegan notificaciones de un residente:** confirma que su correo esté
  actualizado en la persona vinculada al apartamento y mira los errores que
  imprime la terminal donde corre Django.
- **Falta `edifiq_legado.sqlite3`:** copia ese archivo desde el computador
  original si la funcionalidad que consulta datos legados está en uso.
