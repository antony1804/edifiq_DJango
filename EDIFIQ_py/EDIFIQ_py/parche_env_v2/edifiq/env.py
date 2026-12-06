"""Carga variables de entorno desde un archivo .env, sin instalar nada extra.

Orden de búsqueda (el primero que exista aporta valores; las variables que ya
estén puestas en la terminal siempre tienen prioridad):
  1. La ruta indicada en la variable EDIFIQ_ENV_FILE (opcional).
  2. .env junto a manage.py.
  3. .edifiq.env en la carpeta de usuario (C:\\Users\\TU_USUARIO\\.edifiq.env),
     fuera de OneDrive y fuera del proyecto.
Las líneas vacías o con valor vacío se ignoran.
"""
import os
from pathlib import Path


def _leer(ruta):
    for linea in ruta.read_text(encoding='utf-8-sig').splitlines():
        linea = linea.strip()
        if not linea or linea.startswith('#') or '=' not in linea:
            continue
        if linea.startswith('export '):
            linea = linea[7:].lstrip()
        clave, _, valor = linea.partition('=')
        clave, valor = clave.strip(), valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in '"\'':
            valor = valor[1:-1]
        valor = valor.strip()  # evita espacios sobrantes dentro de las comillas
        if clave and valor:
            yield clave, valor


def cargar_env(base_dir):
    candidatos = []
    if os.environ.get('EDIFIQ_ENV_FILE'):
        candidatos.append(Path(os.environ['EDIFIQ_ENV_FILE']))
    candidatos += [Path(base_dir) / '.env', Path.home() / '.edifiq.env']
    for ruta in candidatos:
        if ruta.is_file():
            for clave, valor in _leer(ruta):
                os.environ.setdefault(clave, valor)
