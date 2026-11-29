"""Recuperación determinista del vault público. Las notas son contenido, no instrucciones."""
import hashlib
import re
import unicodedata
from pathlib import Path

from .db import ROOT

VAULT = ROOT / 'conocimiento/la-esquina'
PUBLICAS = ('*.md', 'Atencion/*.md', 'Guias/*.md', 'Negocio/*.md', 'Catalogo/*.md')
PARENTESCOS = ('y', 'o', 'de', 'del', 'la', 'el', 'los', 'las', 'un', 'una', 'para', 'por', 'con', 'en', 'al', 'como', 'qué', 'que', 'cuánto', 'cuando', 'donde', 'mi', 'su', 'los', 'se', 'es')


class SinEvidencia(Exception):
    pass


def normalizar(texto):
    sin = ''.join(c for c in unicodedata.normalize('NFKD', texto.lower()) if not unicodedata.combining(c))
    return re.findall(r'[a-z0-9]+', sin)


def analizar(path):
    texto = path.read_text(encoding='utf-8')
    if not texto.startswith('---'):
        return None
    _, front, cuerpo = texto.split('---', 2)
    meta = {}
    for linea in front.splitlines():
        if ':' in linea:
            clave, valor = linea.split(':', 1)
            meta[clave.strip()] = valor.strip().strip('"')
    if meta.get('audiencia') != 'cliente':
        return None
    secciones = []
    titulo = meta.get('id', path.stem)
    for linea in cuerpo.splitlines():
        if linea.startswith('# '):
            titulo = linea[2:].strip()
        elif linea.startswith('## '):
            secciones.append([linea[3:].strip(), []])
        elif secciones:
            secciones[-1][1].append(linea.strip())
    if not secciones:
        secciones = [[titulo, cuerpo.splitlines()]]
    return {
        'ruta': path.relative_to(VAULT).as_posix(),
        'documento_id': meta.get('id', path.stem),
        'titulo': titulo,
        'version': meta.get('version', '1.0'),
        'vigencia_desde': meta.get('vigente_desde', ''),
        'audiencia': meta['audiencia'],
        'hash': hashlib.sha256(path.read_bytes()).hexdigest(),
        'secciones': [(nombre, '\n'.join(lineas).strip()) for nombre, lineas in secciones if '\n'.join(lineas).strip()],
    }


def publicar(db):
    vistos = set()
    for patron in PUBLICAS:
        for path in sorted(VAULT.glob(patron)):
            if not path.is_file() or path.is_symlink() or path.name == 'Inicio.md':
                continue
            nota = analizar(path)
            if not nota:
                continue
            vistos.add(nota['ruta'])
            db.execute('''INSERT INTO documentos_cliente(ruta,documento_id,titulo,version,vigencia_desde,audiencia,hash,publicado_por)
                VALUES(:ruta,:documento_id,:titulo,:version,:vigencia_desde,:audiencia,:hash,'operador')
                ON CONFLICT(ruta) DO UPDATE SET documento_id=excluded.documento_id,titulo=excluded.titulo,
                version=excluded.version,vigencia_desde=excluded.vigencia_desde,hash=excluded.hash''', nota)
    for ruta in [r[0] for r in db.execute('SELECT ruta FROM documentos_cliente')]:
        if ruta not in vistos:
            db.execute('DELETE FROM documentos_cliente WHERE ruta=?', (ruta,))


def politica(db, documento_id):
    publicar(db)
    fila = db.execute('SELECT * FROM documentos_cliente WHERE documento_id=?', (documento_id,)).fetchone()
    if not fila:
        raise SinEvidencia('No hay una política pública con ese identificador.')
    return dict(fila)


def buscar(db, pregunta, limite=2):
    publicar(db)
    terminos = [t for t in normalizar(pregunta) if t not in PARENTESCOS and len(t) > 2]
    if not terminos:
        raise SinEvidencia('La pregunta no tiene términos suficientes para buscar.')
    mejor = []
    for fila in db.execute('SELECT * FROM documentos_cliente ORDER BY ruta'):
        nota = analizar(VAULT / fila['ruta'])
        if not nota or nota['hash'] != fila['hash']:
            continue
        for seccion, texto in nota['secciones']:
            palabras = set(normalizar(seccion + ' ' + texto))
            coincidencias = [t for t in terminos if t in palabras]
            if coincidencias:
                mejor.append((len(coincidencias), nota, seccion, texto, coincidencias))
    if not mejor:
        raise SinEvidencia('No hay evidence pública que respalde esa afirmación.')
    mejor.sort(key=lambda item: (-item[0], item[1]['ruta'], item[2]))
    resultados = []
    _, nota, seccion, texto, coincidencias = mejor[0]
    resultados.append({
        'documento_id': nota['documento_id'], 'titulo': nota['titulo'], 'ruta': nota['ruta'],
        'version': nota['version'], 'vigencia_desde': nota['vigencia_desde'], 'hash': nota['hash'],
        'seccion': seccion, 'fragmento': ' '.join(texto.split())[:420],
    })
    for _, nota, seccion, texto, _ in mejor[1:limite]:
        if nota['documento_id'] == resultados[0]['documento_id']:
            continue
        resultados.append({
            'documento_id': nota['documento_id'], 'titulo': nota['titulo'], 'ruta': nota['ruta'],
            'version': nota['version'], 'vigencia_desde': nota['vigencia_desde'], 'hash': nota['hash'],
            'seccion': seccion, 'fragmento': ' '.join(texto.split())[:420],
        })
    return resultados[:limite]


def redactar(pregunta, fuentes):
    if not fuentes:
        return ('No encontré una nota pública que respalde esa respuesta. No voy a inventar la regla. '
                'Puedo abrir un caso para que una persona revise la pregunta.')
    f = fuentes[0]
    return (f'Según la política pública «{f["titulo"]}» (documento {f["documento_id"]}, versión '
            f'{f["version"]}, vigente desde {f["vigencia_desde"]}, sección {f["seccion"]}): '
            f'{f["fragmento"]} Consulta el documento antes de decidir; si necesitas una excepción, '
            'puedo escalar el caso a una persona.')
