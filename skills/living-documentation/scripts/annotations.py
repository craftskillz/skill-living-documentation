#!/usr/bin/env python3
"""Les annotations Living Documentation, tâches laissées par l'utilisateur : les lister, y répondre, les ré-ancrer.

  annotations.py list DOCUMENT.md|DOSSIER... [--all] [--root DOSSIER_DU_PROJET]
  annotations.py reply DOCUMENT.md ID --text "Ce que j'ai fait." [--done] [--root DOSSIER_DU_PROJET]
  annotations.py reanchor DOCUMENT.md ID --passage "nouveau passage, tel qu'affiché" [--root DOSSIER_DU_PROJET]

Les annotations vivent dans `.annotations.json`, à la racine du dossier de projet (le dossier choisi
dans le Module), rangées sous le chemin du document sans `.md`. Ce dossier n'est marqué que par ce
fichier ou par `.living-doc.json`, que le Module ne crée qu'avec les réglages du projet : le script
retient le dossier le plus proche du document qui contient l'un des deux, sauf `--root`. Ce script écrit comme le Module
(src/lib/annotations.ts, tessello-living-documentation) : JSON indenté de 2 espaces, sans saut de
ligne final, chaque clé inconnue conservée à sa place.

Une annotation s'ancre sur le texte affiché par la vue de lecture, pas sur le Markdown : son passage
et jusqu'à 30 caractères avant et après. Le script reconstruit ce texte de façon approchée à partir
du Markdown ; l'état de placement qu'il annonce est donc une estimation.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ANNOTATIONS_FILE = '.annotations.json'
PROJECT_FILE = '.living-doc.json'
CONTEXT_LENGTH = 30          # src/view/highlights.ts
STATUSES = ('todo', 'done')  # absent = todo (ADR 0012)
AUTHORS = ('agent', 'user')


class Failure(Exception):
    """Une erreur à montrer telle quelle, sans trace."""


# ---- Projet et fichier ----

def project_root(document, forced=None):
    """Le dossier du projet : `forced`, sinon le plus proche du document, en remontant, qui contient `.annotations.json`
    ou `.living-doc.json`. La proximité prime : un dépôt peut porter un `.living-doc.json` au-dessus du dossier de projet."""
    folders = [document.resolve().parent, *document.resolve().parent.parents]
    if forced is not None:
        root = forced.resolve()
        if root not in folders:
            raise Failure(f'{document} n\'est pas dans le dossier de projet {forced}.')
        return root
    for folder in folders:
        if (folder / ANNOTATIONS_FILE).is_file() or (folder / PROJECT_FILE).is_file():
            return folder
    raise Failure(f'{document} : aucun {ANNOTATIONS_FILE} ni {PROJECT_FILE} au-dessus. Sans annotation, rien à traiter ; '
                  'sinon, donner le dossier de projet choisi dans le Module avec --root.')


def key_of(document, root):
    relative = document.resolve().relative_to(root).as_posix()
    return relative[:-3] if relative.endswith('.md') else relative


def load(root):
    path = root / ANNOTATIONS_FILE
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise Failure(f'{path} n\'est pas du JSON valide ({error}) : le corriger avant tout.')
    if not isinstance(data, dict):
        raise Failure(f'{path} n\'est pas un objet JSON.')
    return data


def save(root, data):
    """Écrit d'un coup (fichier temporaire puis renommage) : le Module ne lit jamais un fichier à moitié écrit."""
    path = root / ANNOTATIONS_FILE
    descriptor, temporary = tempfile.mkstemp(dir=root, prefix='.annotations.', suffix='.tmp')
    with os.fdopen(descriptor, 'w', encoding='utf-8') as file:
        file.write(json.dumps(data, indent=2, ensure_ascii=False))
    os.replace(temporary, path)


def entries_of(data, key):
    entries = data.get(key, [])
    if not isinstance(entries, list):
        raise Failure(f'L\'entrée « {key} » de {ANNOTATIONS_FILE} n\'est pas une liste.')
    return entries


def find_entry(entries, identifier, key):
    for entry in entries:
        if isinstance(entry, dict) and entry.get('id') == identifier:
            return entry
    raise Failure(f'Aucune annotation « {identifier} » pour {key} : relancer `list`.')


def now():
    """L'heure au format de JavaScript `toISOString()` : 2026-11-27T10:00:00.000Z."""
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def status_of(entry):
    return 'done' if entry.get('status') == 'done' else 'todo'


def replies_of(entry):
    replies = entry.get('replies')
    if not isinstance(replies, list):
        return []
    return [each for each in replies
            if isinstance(each, dict) and each.get('author') in AUTHORS and isinstance(each.get('text'), str)]


# ---- Le texte affiché, reconstruit depuis le Markdown ----

def normalize(text):
    return re.sub(r'\s+', ' ', text).strip()


def words_pattern(text):
    """Le motif du Module : mot à mot, tout blanc entre deux mots accepté (src/lib/annotations.ts)."""
    return r'\s+'.join(re.escape(word) for word in normalize(text).split(' ') if word)


INLINE = [
    (re.compile(r'!\[[^\]]*\]\([^)]*\)'), ''),                       # image : aucun texte
    (re.compile(r'\[\^([^\]]+)\](?!:)'), r'\1'),                     # appel de note
    (re.compile(r'\[([^\]]*)\]\([^)]*\)'), r'\1'),                   # lien
    (re.compile(r'<(https?://[^>\s]+)>'), r'\1'),                    # lien automatique
    (re.compile(r'`+([^`]+?)`+'), r'\1'),                            # code inline
    (re.compile(r'(\*\*|__|~~)(.+?)\1'), r'\2'),                     # gras, barré
    (re.compile(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])'), r'\1'),
    (re.compile(r'(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])'), r'\1'),
    (re.compile(r'</?[A-Za-z][^>]*>'), ''),                          # autre HTML : ses balises
    (re.compile(r'\\([\\`*_{}\[\]()#+\-.!|>~])'), r'\1'),            # échappements
]


MARKER = re.compile(r'(?<!\\)<#([^\n]*?)#>')
SPAN_OF_CODE = re.compile(r'(`+)[^`]*?\1')


def pill_label(text):
    """Le libellé d'une pastille `<# … #>` du Module (src/lib/tagMarkers.ts, pillLabel) : 20 caractères au plus."""
    return f'{text[:19].rstrip()}…' if len(text) > 20 else text


def pills(line):
    """La ligne avec chaque `<# texte #>` hors code remplacé par le libellé que le Module affiche à sa place."""
    def outside(segment):
        return MARKER.sub(lambda m: pill_label(m[1].strip()) if m[1].strip() else m[0], segment)
    pieces, last = [], 0
    for code in SPAN_OF_CODE.finditer(line):
        pieces += [outside(line[last:code.start()]), code[0]]
        last = code.end()
    return ''.join(pieces) + outside(line[last:])


def rendered_text(markdown):
    """Approximation du texte de la vue de lecture : sans syntaxe Markdown, ni diagramme Mermaid, ni commentaire."""
    text = re.sub(r'\A---\n.*?\n---[ \t]*\n', '', markdown, flags=re.S)
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    lines, fence, mermaid = [], None, False
    for line in text.split('\n'):
        stripped = re.sub(r'^(\s*>)+\s?', '', line)
        opening = re.match(r'^\s*(`{3,}|~{3,})(.*)$', stripped)
        if fence:
            if opening and opening[1][0] == fence[0] and len(opening[1]) >= len(fence) and not opening[2].strip():
                fence = None
            elif not mermaid:
                lines.append(stripped)
            continue
        if opening:
            fence, mermaid = opening[1], opening[2].strip().lower() == 'mermaid'
            continue
        if re.match(r'^\s*:::', stripped) or re.match(r'^\s*<div\s+data-ld-kanban\b', stripped):
            continue
        if re.match(r'^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-+:?\s*)*\|?\s*$', stripped) and '|' in stripped:
            continue  # ligne de séparation d'un tableau
        stripped = re.sub(r'^\s*#{1,6}\s+', '', stripped)
        stripped = re.sub(r'^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?', '', stripped)
        stripped = re.sub(r'^\s*\[\^[^\]]+\]:\s*', '', stripped)
        if stripped.strip().startswith('|'):
            stripped = '\n'.join(cell.strip() for cell in re.split(r'(?<!\\)\|', stripped.strip().strip('|')))
        stripped = pills(stripped)
        for pattern, replacement in INLINE:
            stripped = pattern.sub(replacement, stripped)
        lines.append(stripped)
    return '\n'.join(lines)


def placement(text, entry):
    """placée, contexte modifié ou orpheline, comme `placeAnnotations` ; avec la position du passage."""
    passage = words_pattern(entry.get('selectedText', ''))
    if not passage:
        return 'orpheline', None
    before = words_pattern(entry.get('contextBefore', '') or '')
    after = words_pattern(entry.get('contextAfter', '') or '')
    pattern = (before + r'\s*' if before else '') + f'({passage})' + (r'\s*' + after if after else '')
    found = re.search(pattern, text)
    if found:
        return 'placée', found.span(1)
    alone = list(re.finditer(passage, text))
    if len(alone) == 1:
        return 'contexte modifié', alone[0].span()
    return 'orpheline', None


def source_line(markdown, passage):
    """La ligne du Markdown où commence le passage, si on l'y retrouve (mots séparés par n'importe quelle syntaxe)."""
    words = normalize(passage).split(' ')
    for count in (len(words), 3, 1):
        pattern = r'[\s*_`~\[\]()]+'.join(re.escape(word) for word in words[:count] if word)
        found = pattern and re.search(pattern, markdown)
        if found:
            return markdown[:found.start()].count('\n') + 1
    return None


# ---- Commandes ----

FOLDER_MANIFEST = 'liv-doc-main.md'


def documents_in(paths):
    """Les documents donnés, et ceux de chaque dossier donné (sans les manifestes de dossier ni les dossiers cachés)."""
    for path in paths:
        if path.is_dir():
            yield from sorted(each for each in path.rglob('*.md') if each.name != FOLDER_MANIFEST
                              and not any(part.startswith('.') for part in each.relative_to(path).parts))
        else:
            yield path


def command_list(paths, everything, forced=None):
    shown = 0
    read = []
    for document in documents_in(paths):
        root = project_root(document, forced)
        if root not in read:
            read.append(root)
        key = key_of(document, root)
        markdown = document.read_text(encoding='utf-8')
        text = rendered_text(markdown)
        for entry in entries_of(load(root), key):
            if not isinstance(entry, dict) or not isinstance(entry.get('id'), str):
                continue
            status = status_of(entry)
            if status == 'done' and not everything:
                continue
            shown += 1
            state, _ = placement(text, entry)
            line = source_line(markdown, entry.get('selectedText', ''))
            where = f'ligne {line}' if line else 'ligne inconnue'
            label = 'à traiter' if status == 'todo' else 'traitée'
            print(f'{document} — {entry["id"]} [{label}] {where}, {state}')
            print(f'  passage : « {normalize(entry.get("selectedText", ""))} »')
            print(f'  contexte : « {normalize(entry.get("contextBefore", "") or "")} » [passage] « {normalize(entry.get("contextAfter", "") or "")} »')
            print('  note : ' + str(entry.get('note', '')).replace('\n', '\n        '))
            for reply in replies_of(entry):
                print(f'  réponse ({reply["author"]}, {str(reply.get("createdAt", ""))[:10]}) : ' + reply['text'].replace('\n', '\n        '))
            print()
    files = ', '.join(str(root / ANNOTATIONS_FILE) for root in read)
    if shown == 0:
        print(('Aucune annotation à traiter.' if not everything else 'Aucune annotation.') + f' Fichier lu : {files}')
    else:
        print(f'Fichier lu : {files}')


def command_reply(document, identifier, text, done, forced=None):
    message = text.strip()
    if not message:
        raise Failure('La réponse est vide : dire ce qui a été fait, ou la question posée.')
    root = project_root(document, forced)
    key = key_of(document, root)
    data = load(root)
    entry = find_entry(entries_of(data, key), identifier, key)
    if 'replies' in entry and not isinstance(entry['replies'], list):
        raise Failure(f'Les réponses de « {identifier} » ne sont pas une liste : corriger {ANNOTATIONS_FILE} à la main.')
    entry.setdefault('replies', []).append({'author': 'agent', 'text': message, 'createdAt': now()})
    if done:
        entry['status'] = 'done'  # en place si la clé existe, sinon en dernier, comme le Module
    save(root, data)
    print(f'{identifier} : réponse ajoutée' + (', annotation traitée.' if done else ', annotation toujours à traiter.'))


def command_reanchor(document, identifier, passage, forced=None):
    root = project_root(document, forced)
    key = key_of(document, root)
    text = rendered_text(document.read_text(encoding='utf-8'))
    wanted = normalize(passage)
    if not wanted:
        raise Failure('Le passage est vide.')
    found = list(re.finditer(words_pattern(wanted), text))
    if len(found) != 1:
        problem = 'introuvable dans le texte affiché' if not found else f'présent {len(found)} fois'
        raise Failure(f'Passage {problem} : choisir quelques mots consécutifs du texte affiché (sans syntaxe Markdown), présents une seule fois.')
    start, end = found[0].span()
    data = load(root)
    entry = find_entry(entries_of(data, key), identifier, key)
    entry['selectedText'] = wanted
    entry['contextBefore'] = normalize(text[max(0, start - CONTEXT_LENGTH):start])
    entry['contextAfter'] = normalize(text[end:end + CONTEXT_LENGTH])
    state, _ = placement(text, entry)
    save(root, data)
    print(f'{identifier} : ré-ancrée sur « {wanted} » ({state}).')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest='command', required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--root', type=Path, help='Le dossier de projet choisi dans le Module, quand la détection se trompe')
    listing = commands.add_parser('list', parents=[common], help='Les annotations à traiter des documents donnés')
    listing.add_argument('documents', nargs='+', type=Path, help='Documents, ou dossiers dont lister tous les documents')
    listing.add_argument('--all', action='store_true', help='Aussi les annotations traitées')
    replying = commands.add_parser('reply', parents=[common], help='Ajouter une réponse de l\'agent, et clore la tâche avec --done')
    replying.add_argument('document', type=Path)
    replying.add_argument('id')
    replying.add_argument('--text', required=True)
    replying.add_argument('--done', action='store_true', help='Passer l\'annotation à « traitée »')
    anchoring = commands.add_parser('reanchor', parents=[common], help='Ancrer l\'annotation sur un passage réécrit')
    anchoring.add_argument('document', type=Path)
    anchoring.add_argument('id')
    anchoring.add_argument('--passage', required=True)
    args = parser.parse_args(argv)
    try:
        for document in ([args.document] if hasattr(args, 'document') else args.documents):
            if not document.is_file() and not (args.command == 'list' and document.is_dir()):
                raise Failure(f'{document} : fichier introuvable.')
        if args.command == 'list':
            command_list(args.documents, args.all, args.root)
        elif args.command == 'reply':
            command_reply(args.document, args.id, args.text, args.done, args.root)
        else:
            command_reanchor(args.document, args.id, args.passage, args.root)
    except Failure as failure:
        print(failure, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
