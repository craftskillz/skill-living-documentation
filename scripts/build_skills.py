#!/usr/bin/env python3
"""Génère les bundles installables de skills/ à partir des sources d'authoring/.

Chaque dossier authoring/<skill>/ contient un entrypoint.md, publié sous le nom
SKILL.md, et ses ressources éventuelles (references/, scripts/, assets/, agents/).
Le générateur valide le frontmatter, refuse les liens locaux qui sortiraient du
bundle et réécrit les liens vers entrypoint.md.
"""
import argparse
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'authoring'
OUTPUT = ROOT / 'skills'
ENTRYPOINT = 'entrypoint.md'
LINK = re.compile(r'(\[[^\]]*\]\()([^)\s]+)(\))')
# Une clôture de code se ferme par une clôture du même caractère, au moins aussi longue (CommonMark).
CODE = re.compile(r'^(`{3,}|~{3,}).*?^\1[`~]*[ \t]*$|`[^`\n]*`', re.S | re.M)
NAME = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
IGNORED_PARTS = {'__pycache__', '.DS_Store'}


def is_published(path):
    return path.is_file() and not (IGNORED_PARTS & set(path.parts)) and path.suffix != '.pyc'


def frontmatter(text, path):
    """Return the simple top-level `key: value` pairs of a SKILL frontmatter."""
    if not text.startswith('---\n'):
        raise ValueError(f'Frontmatter manquant : {path}')
    end = text.find('\n---\n', 4)
    if end == -1:
        raise ValueError(f'Frontmatter non fermé : {path}')
    fields = {}
    for line in text[4:end].splitlines():
        if line and not line[0].isspace() and ':' in line:
            key, _, value = line.partition(':')
            fields[key.strip()] = value.strip()
    return fields


def validate_entrypoint(text, path):
    fields = frontmatter(text, path)
    skill = path.parent.name
    name = fields.get('name', '')
    if name != skill:
        raise ValueError(f'name "{name}" différent du dossier "{skill}" : {path}')
    if not NAME.match(name) or len(name) > 64:
        raise ValueError(f'name invalide (minuscules, chiffres, tirets, 64 caractères max) : {path}')
    for key, value in fields.items():
        if value[:1] not in ('"', "'") and (': ' in value or ' #' in value):
            raise ValueError(f'{key} : « : » ou « #» dans une valeur YAML sans guillemets, illisible par le CLI skills : {path}')
    description = fields.get('description', '')
    if not description or len(description) > 1024:
        raise ValueError(f'description absente ou trop longue (1024 caractères max) : {path}')
    return fields


def rewrite_links(content, path, skill_dir):
    """Rewrite local Markdown links; links shown inside code are examples, not dependencies."""
    def rewrite(match):
        link = match[2]
        if '://' in link or link.startswith(('#', 'mailto:')):
            return match[0]
        base, separator, anchor = link.partition('#')
        target = (path.parent / base).resolve()
        if not target.is_relative_to(skill_dir.resolve()) or not is_published(target):
            raise ValueError(f'Lien hors du bundle ou introuvable dans {path} : {link}')
        if target.name == ENTRYPOINT and target.parent == skill_dir.resolve():
            new = Path(os.path.relpath(skill_dir / 'SKILL.md', path.parent)).as_posix()
            return match[1] + new + separator + anchor + match[3]
        return match[0]

    pieces, last = [], 0
    for code in CODE.finditer(content):
        pieces.append(LINK.sub(rewrite, content[last:code.start()]))
        pieces.append(code[0])
        last = code.end()
    pieces.append(LINK.sub(rewrite, content[last:]))
    return ''.join(pieces)


def planned_files(source=SOURCE):
    entries = sorted(source.glob(f'*/{ENTRYPOINT}'))
    if not entries:
        raise ValueError(f'Aucun {ENTRYPOINT} trouvé sous {source}')
    result = {}
    for entry in entries:
        skill_dir = entry.parent
        for path in sorted(p for p in skill_dir.rglob('*') if is_published(p)):
            relative = path.relative_to(skill_dir)
            if path != entry and path.name in (ENTRYPOINT, 'SKILL.md'):
                raise ValueError(f'Un seul point d\'entrée par skill : {path}')
            destination = Path('SKILL.md') if path == entry else relative
            data = path.read_bytes()
            if path.suffix == '.md':
                content = data.decode('utf-8')
                if path == entry:
                    validate_entrypoint(content, path)
                data = rewrite_links(content, path, skill_dir).encode('utf-8')
            result[Path(skill_dir.name) / destination] = data
    return result


def synchronize(output, files, check=False):
    existing = {p.relative_to(output) for p in output.rglob('*') if is_published(p)} if output.exists() else set()
    changed = [path for path, content in files.items()
               if not (output / path).is_file() or (output / path).read_bytes() != content]
    obsolete = existing - files.keys()
    if check:
        for path in sorted(set(changed) | obsolete):
            print(f'Pas à jour : {path}', file=sys.stderr)
        return not (changed or obsolete)
    for path in obsolete:
        (output / path).unlink()
    for path in changed:
        (output / path).parent.mkdir(parents=True, exist_ok=True)
        (output / path).write_bytes(files[path])
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--check', action='store_true', help='Échoue si les bundles commités doivent être régénérés')
    args = parser.parse_args()
    try:
        files = planned_files()
        success = synchronize(OUTPUT, files, args.check)
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    if success:
        skills = sorted({path.parts[0] for path in files})
        print(f'Bundles à jour : {", ".join(skills)}.')
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())
