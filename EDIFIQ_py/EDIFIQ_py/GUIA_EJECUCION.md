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

Para enviar correos, completa la configuración SMTP con las credenciales
proporcionadas por tu servicio de correo. La plantilla usa Brevo como ejemplo:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp-relay.brevo.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=USUARIO_SMTP
EMAIL_HOST_PASSWORD=CLAVE_SMTP
DEFAULT_FROM_EMAIL=CORREO_REMITENTE_VERIFICADO
EMAIL_TIMEOUT=15
```

`EMAIL_HOST_USER` y `EMAIL_HOST_PASSWORD` deben corresponder a credenciales
SMTP válidas del proveedor; `DEFAULT_FROM_EMAIL` debe ser un remitente
autorizado por ese proveedor. Si todavía no configuras SMTP, el proyecto usa
el backend de consola y muestra los mensajes de correo en la terminal, pero no
los entrega por Internet.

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

### Carga masiva de personas y apartamentos

Entra con una cuenta de Administrador y abre el módulo **Personas** o
**Apartamentos**. Usa **Subida masiva** para descargar la plantilla `.xlsx`,
completarla y cargarla. La carga acepta hasta 5.000 filas y archivos de hasta
5 MB. Si una fila contiene errores, no se guarda ningún registro; corrige las
filas indicadas y vuelve a cargar el archivo. Los registros existentes se
actualizan por tipo y número de documento (personas) o por torre y número de
apartamento. La plantilla de personas también permite vincular cada persona a
un apartamento existente.

La base de datos principal ya se crea con el volcado SQL. Las tablas de negocio
se consideran externas a las migraciones de Django; por eso `migrate` no
sustituye la importación del SQL ni debe usarse para reconstruir ese esquema.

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
- **No llegan correos:** revisa las credenciales SMTP, el remitente autorizado
  y que `EMAIL_BACKEND` apunte al backend SMTP. El backend de consola solo
  imprime los mensajes en la terminal.
- **Falta `edifiq_legado.sqlite3`:** copia ese archivo desde el computador
  original si la funcionalidad que consulta datos legados está en uso.
