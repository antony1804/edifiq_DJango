"""Carga variables de entorno desde un archivo .env, sin dependencias extra.

Precedencia por variable:
  1. Variables ya definidas en el proceso.
  2. La ruta indicada por EDIFIQ_ENV_FILE, si existe.
  3. .env junto a manage.py.
  4. .edifiq.env en la carpeta del usuario.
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
        valor = valor.strip()
        if clave and valor:
            yield clave, valor


def cargar_env(base_dir):
    candidatos = []
    ruta_configurada = os.environ.get('EDIFIQ_ENV_FILE')
    if ruta_configurada:
        candidatos.append(Path(ruta_configurada))
    candidatos.extend([
        Path(base_dir) / '.env',
        Path.home() / '.edifiq.env',
    ])
    for ruta in candidatos:
        if ruta.is_file():
            for clave, valor in _leer(ruta):
                os.environ.setdefault(clave, valor)
