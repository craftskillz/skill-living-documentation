#!/usr/bin/env python3
"""Vérifie les directives Living Documentation des documents Markdown donnés.

Le Module ignore sans erreur une directive mal écrite : ce script rend visible ce
que la vue de lecture laisserait tomber. Il lit les commentaires `<!-- ... -->`
placés avant les blocs, les colonnes `layout-columns`, les cartes `card`, les blocs `:::compare`,
le HTML brut et les balises qui deviendraient des Tag markers.

Sortie : `fichier:ligne: niveau: message`. Code de retour 1 si une erreur est
trouvée ; les avertissements et les infos n'échouent pas.

Le catalogue ci-dessous est la copie de `src/lib/directives.ts` du Module
(tessello-living-documentation) : le modifier avec lui.
"""
import argparse
import re
import sys
from pathlib import Path

# ---- Catalogue (src/lib/directives.ts) ----

WIDTHS = ('full', '3/4', '2/3', '1/2', '1/3', '1/4')
ALIGNS = ('left', 'center', 'right')
TABLE_DENSITIES = ('compact', 'intermediate')
TABLE_FILLS = ('striped', 'full', 'header')
LEGACY_FILLS = ('striped', 'full')  # aussi lus dans table-style (anciens documents) ; header est seulement un table-fill
TABLE_BORDERS = ('bordered', 'soft-bordered', 'borderless')
TABLE_COLORS = ('info', 'success', 'warning', 'danger', 'note')
QUOTE_TYPES = ('neutral', 'info', 'success', 'warning', 'error')
QUOTE_ALIASES = {'note': 'info', 'tip': 'success', 'caution': 'warning', 'danger': 'error'}
VERTICAL_ALIGNS = ('top', 'center', 'bottom', 'stretch')
HORIZONTAL_ALIGNS = ('left', 'center', 'right', 'stretch')
GAPS = ('sm', 'md', 'lg')
COLUMN_BORDERS = ('soft', 'normal')
CARD_STYLES = ('plain', 'bristol', 'deck')
CARD_COLORS = ('white', 'cream', 'lemon', 'peach', 'rose', 'lavender', 'sky', 'mint', 'sage', 'slate', 'navy', 'forest')

# Directive -> (bloc visé, valeurs admises ; None = drapeau sans valeur ; '*' = texte libre)
DIRECTIVES = {
    'table-style': ('table', TABLE_DENSITIES + LEGACY_FILLS + TABLE_BORDERS),
    'table-fill': ('table', TABLE_FILLS),
    'table-border': ('table', TABLE_BORDERS),
    'table-rounded': ('table', None),
    'table-color': ('table', TABLE_COLORS),
    'table-checkboxes': ('table', None),
    'image-width': ('image', WIDTHS),
    'image-align': ('image', ALIGNS),
    'code-width': ('code', WIDTHS),
    'code-align': ('code', ALIGNS),
    'mermaid-width': ('mermaid', WIDTHS),
    'mermaid-align': ('mermaid', ALIGNS),
    'quote-type': ('quote', QUOTE_TYPES + tuple(QUOTE_ALIASES)),
    'quote-title': ('quote', '*'),
    'quote-icon': ('quote', None),
    'quote-rounded': ('quote', None),
}
FAMILIES = ('table-', 'image-', 'code-', 'quote-', 'mermaid-')
BLOCK_NAMES = {'table': 'un tableau', 'image': 'une image', 'code': 'un bloc de code', 'mermaid': 'un diagramme Mermaid',
               'quote': 'une citation', 'paragraph': 'un paragraphe', 'list': 'une liste',
               'heading': 'un titre', 'compare': 'un bloc :::compare', 'html': 'du HTML',
               'columns': 'une mise en colonnes', 'other': 'un autre bloc', 'end': 'la fin du conteneur'}

# Éléments HTML standard (src/lib/tagMarkers.ts) : une balise de ce nom n'est jamais un Tag marker.
HTML_ELEMENTS = set((
    'a abbr address area article aside audio b base bdi bdo blockquote body br button canvas caption cite code col '
    'colgroup data datalist dd del details dfn dialog div dl dt em embed fieldset figcaption figure footer form h1 h2 '
    'h3 h4 h5 h6 head header hgroup hr html i iframe img input ins kbd label legend li link main map mark menu meta '
    'meter nav noscript object ol optgroup option output p param picture pre progress q rp rt ruby s samp script '
    'search section select slot small source span strong style sub summary sup table tbody td template textarea '
    'tfoot th thead time title tr track u ul var video wbr acronym applet basefont big blink center dir font frame '
    'frameset marquee nobr noembed noframes plaintext strike tt xmp svg math').split())
KEPT_HTML = {'details', 'summary', 'div', 'span', 'a'}
# Un `<br>` nu (`<br/>`, `<br />`) est un saut de ligne ; avec des attributs, il est écarté.
BARE_BR = re.compile(r'^<br\s*/?>$', re.I)

COMMENT = re.compile(r'^<!--(.*?)-->$')
DIRECTIVE = re.compile(r'^\s*(/?[a-z][a-z0-9-]*)\s*(?::\s*(.*?))?\s*$', re.I | re.S)
FENCE = re.compile(r'^(`{3,}|~{3,})')
TAG = re.compile(r'<([A-Za-z][A-Za-z0-9-]*)(?:[ \t]+([^<>=\n]*?))?[ \t]*>')
HTML_TAG = re.compile(r'</?([A-Za-z][A-Za-z0-9]*)\b[^>]*>')
INLINE_CODE = re.compile(r'(`+)(?:(?!\1).)+?\1')
TABLE_DELIMITER = re.compile(r'^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$')
LIST_ITEM = re.compile(r'^(?:[-*+]|\d+[.)])\s')


class Report:
    def __init__(self, path):
        self.path = path
        self.items = []

    def add(self, line, level, message):
        self.items.append((line, level, message))

    def lines(self):
        return [f'{self.path}:{line}: {level}: {message}' for line, level, message in sorted(self.items)]

    @property
    def errors(self):
        return sum(1 for _, level, _ in self.items if level == 'erreur')


def comment_of(text):
    match = COMMENT.match(text.strip())
    return match[1] if match else None


def block_kind(lines, at):
    """Le genre du bloc qui commence à `lines[at]` (texte déjà dépouillé des `>` du conteneur)."""
    first = lines[at][1].strip()
    fence = FENCE.match(first)
    if fence:
        return 'mermaid' if first[len(fence[1]):].strip().lower() == 'mermaid' else 'code'
    if first.startswith('>'):
        return 'quote'
    if first.startswith(':::compare'):
        return 'compare'
    if first.startswith('#'):
        return 'heading'
    if LIST_ITEM.match(first):
        return 'list'
    if first.startswith('<'):
        return 'html'
    if '|' in first and at + 1 < len(lines) and TABLE_DELIMITER.match(lines[at + 1][1].strip()):
        return 'table'
    paragraph = []
    for _, text in lines[at:]:
        if not text.strip():
            break
        paragraph.append(text)
    return 'image' if '![' in ' '.join(paragraph) else 'paragraph'


def check_value(report, number, name, value):
    """Valide une directive de bloc ; renvoie le bloc visé, ou None si elle sera ignorée."""
    target, allowed = DIRECTIVES[name]
    if allowed is None:
        if value is not None and name in ('table-rounded', 'table-checkboxes', 'quote-rounded'):  # quote-icon prend toute valeur
            report.add(number, 'erreur', f'`{name}` s\'écrit sans valeur : `<!-- {name} -->`.')
            return None
        return target
    if value is None or value.strip() == '':
        report.add(number, 'erreur', f'`{name}` demande une valeur.')
        return None
    word = value.strip()
    if '|' in word:
        report.add(number, 'erreur', f'`{name}: {word}` : une directive par commentaire ; `|` ne combine des options que dans `layout-columns`.')
        return None
    if allowed != '*' and word not in allowed:
        hint = f' (en minuscules : `{word.lower()}`)' if word.lower() in allowed else ''
        report.add(number, 'erreur', f'`{name}: {word}` sera ignorée{hint}. Valeurs admises : {", ".join(allowed)}.')
        return None
    if name == 'table-style' and word not in TABLE_DENSITIES:
        report.add(number, 'info', f'`table-style: {word}` est la forme ancienne : préférer `table-{"fill" if word in TABLE_FILLS else "border"}: {word}`.')
    return target


def check_container(report, lines, root):
    """`lines` : liste de (numéro, texte) d'un conteneur, préfixes de citation retirés."""
    pending = []          # directives en attente : (numéro, nom, bloc visé)
    layout = None         # (numéro, options) de la mise en colonnes ouverte
    cards = []            # numéros des cartes ouvertes, la plus intérieure en dernier
    columns = 0
    at = 0
    while at < len(lines):
        number, text = lines[at]
        stripped = text.strip()
        if not stripped:
            at += 1
            continue
        comment = comment_of(stripped)
        if comment is not None:
            at += 1
            column = re.match(r'^\s*(/?layout-columns\b|col\s*$)', comment, re.I)
            if column:
                keyword = column[1].strip().lower()
                if not root:
                    report.add(number, 'erreur', 'Les colonnes ne s\'ouvrent qu\'au premier niveau du document, hors citation, liste ou :::compare.')
                elif keyword == 'layout-columns':
                    if layout:
                        report.add(number, 'erreur', f'Colonnes déjà ouvertes ligne {layout[0]} : fermer avec `<!-- /layout-columns -->` avant d\'en ouvrir d\'autres.')
                    layout, columns = (number, comment), 0
                    check_layout_options(report, number, comment)
                elif keyword == 'col':
                    if not layout:
                        report.add(number, 'avertissement', '`<!-- col -->` hors d\'une mise en colonnes : ignoré.')
                    columns += 1
                elif keyword == '/layout-columns':
                    if not layout:
                        report.add(number, 'avertissement', '`<!-- /layout-columns -->` sans ouverture : ignoré.')
                    else:
                        check_layout_count(report, layout, columns)
                    layout = None
                for directive in pending:
                    report.add(directive[0], 'avertissement', f'`{directive[1]}` est suivie d\'un repère de colonnes, pas d\'un bloc : ignorée.')
                pending = []
                continue
            card = re.match(r'^\s*(/card\s*$|card(?![\w-]))', comment, re.I)
            if card:
                if not root:
                    report.add(number, 'erreur', 'Les cartes ne s\'ouvrent qu\'au premier niveau du document, hors citation, liste ou :::compare.')
                elif card[1].strip().lower() == '/card':
                    if not cards:
                        report.add(number, 'avertissement', '`<!-- /card -->` sans ouverture : ignoré.')
                    else:
                        cards.pop()
                else:
                    cards.append(number)
                    check_card_options(report, number, comment)
                for directive in pending:
                    report.add(directive[0], 'avertissement', f'`{directive[1]}` est suivie d\'un repère de carte, pas d\'un bloc : ignorée.')
                pending = []
                continue
            match = DIRECTIVE.match(comment)
            if not match:
                continue
            name, value = match[1].lower(), match[2]
            if name in DIRECTIVES:
                target = check_value(report, number, name, value)
                if target:
                    pending.append((number, name, target))
            elif name.startswith(FAMILIES):
                report.add(number, 'erreur', f'Directive inconnue `{name}` : ignorée. Voir le catalogue.')
            continue
        kind = block_kind(lines, at)
        for directive_line, name, target in pending:
            # Un diagramme Mermaid est un bloc de code : `code-*` le dimensionne aussi.
            if target != kind and not (target == 'code' and kind == 'mermaid'):
                report.add(directive_line, 'erreur', f'`{name}` vise {BLOCK_NAMES[target]} mais le bloc suivant est {BLOCK_NAMES[kind]} : ignorée.')
        pending = []
        at = consume_block(report, lines, at, kind)
    for directive_line, name, _ in pending:
        report.add(directive_line, 'erreur', f'`{name}` n\'est suivie d\'aucun bloc : ignorée.')
    if layout:
        report.add(layout[0], 'erreur', 'Colonnes jamais fermées par `<!-- /layout-columns -->` : les blocs s\'affichent l\'un sous l\'autre.')
    for number in cards:
        report.add(number, 'erreur', 'Carte jamais fermée par `<!-- /card -->` : ses blocs s\'affichent sans cadre.')


def check_card_options(report, number, comment):
    """`card: Titre | style: … | color: … | width: … | align: …` : avec `:`, la première partie est le titre, deux-points compris."""
    opening = re.match(r'^\s*card\s*(:?)(.*)$', comment, re.I | re.S)
    parts = opening[2].split('|')
    if opening[1] == ':':
        parts = parts[1:]
    allowed = {'style': CARD_STYLES, 'color': CARD_COLORS, 'width': WIDTHS, 'align': ALIGNS}
    for part in filter(None, (each.strip() for each in parts)):
        pair = re.match(r'^([\w-]+)\s*:\s*(.+)$', part)
        if not pair or pair[1].lower() not in allowed:
            report.add(number, 'erreur', f'Option de carte inconnue `{part}` : ignorée. Options : style, color, width, align.')
            continue
        key, word = pair[1].lower(), pair[2].strip()
        if word.lower() not in allowed[key]:
            report.add(number, 'erreur', f'`{key}: {word}` ignorée. Valeurs admises : {", ".join(allowed[key])}.')


def check_layout_options(report, number, comment):
    body = re.sub(r'^\s*layout-columns\s*:?\s*', '', comment, flags=re.I)
    allowed = {'vertical-align': VERTICAL_ALIGNS, 'horizontal-align': HORIZONTAL_ALIGNS, 'gap': GAPS, 'border': COLUMN_BORDERS}
    for part in filter(None, (each.strip() for each in body.split('|'))):
        pair = re.match(r'^([\w-]+)\s*:\s*(.+)$', part)
        if pair and pair[1].lower() == 'text-align':
            report.add(number, 'avertissement', f'`{part}` est l\'ancienne forme : écrire `horizontal-align` ({", ".join(HORIZONTAL_ALIGNS)}) ; `justify` est ignoré.')
        elif pair and pair[1].lower() in allowed:
            if pair[2].strip().lower() not in allowed[pair[1].lower()]:
                report.add(number, 'erreur', f'`{part}` ignorée. Valeurs admises : {", ".join(allowed[pair[1].lower()])}.')
        elif pair and pair[1].lower() == 'ratio':
            continue
        elif not pair and re.match(r'^\d+(\s*/\s*\d+)*$', part):
            continue
        elif not pair and part.lower() == 'rounded':
            if not re.search(r'(^|\|)\s*border\s*:\s*(soft|normal)\s*($|\|)', body, flags=re.I):
                report.add(number, 'avertissement', '`rounded` sans `border: soft` ou `border: normal` : sans cadre, rien ne s\'arrondit.')
            continue
        else:
            report.add(number, 'erreur', f'Option de colonnes inconnue `{part}` : ignorée.')


def check_layout_count(report, layout, columns):
    number, comment = layout
    if columns == 0:
        report.add(number, 'erreur', 'Mise en colonnes sans `<!-- col -->` : rien ne s\'affiche entre l\'ouverture et la fermeture.')
        return
    ratio = re.search(r'(?:^|[:|])\s*(\d+(?:\s*/\s*\d+)+)\s*(?:\||$)', comment)
    if ratio and len(ratio[1].split('/')) != columns:
        report.add(number, 'avertissement', f'Ratio `{ratio[1].strip()}` pour {columns} colonnes : colonnes égales à la place.')


def consume_block(report, lines, at, kind):
    """Avance au-delà du bloc qui commence à `at`, en vérifiant ce qu'il contient."""
    number, text = lines[at]
    stripped = text.strip()
    if kind in ('code', 'mermaid'):
        fence = FENCE.match(stripped)[1]
        end = next((j for j in range(at + 1, len(lines))
                    if re.match(rf'^{re.escape(fence[0])}{{{len(fence)},}}[ \t]*$', lines[j][1].strip())), None)
        if end is None:
            report.add(number, 'erreur', 'Bloc de code jamais fermé : tout le reste du document devient du code.')
            return len(lines)
        return end + 1
    if kind == 'quote':
        inner = []
        while at < len(lines) and lines[at][1].strip().startswith('>'):
            inner.append((lines[at][0], re.sub(r'^\s*>\s?', '', lines[at][1])))
            at += 1
        check_container(report, inner, root=False)
        return at
    if kind == 'compare':
        end = next((j for j in range(at + 1, len(lines)) if re.match(r'^:::[ \t]*$', lines[j][1])), None)
        if end is None:
            report.add(number, 'erreur', '`:::compare` jamais fermé par `:::` : affiché comme du texte.')
            return at + 1
        check_container(report, lines[at + 1:end], root=False)
        return end + 1
    start = at
    while at < len(lines) and lines[at][1].strip():
        line = lines[at][1].strip()
        # Un commentaire HTML interrompt un paragraphe (CommonMark, bloc HTML de type 2), une clôture de code aussi.
        if at > start and (comment_of(line) is not None or (kind != 'html' and FENCE.match(line))):
            return at
        check_inline(report, *lines[at])
        at += 1
    return at


def check_inline(report, number, text):
    visible = INLINE_CODE.sub(lambda m: ' ' * len(m[0]), text)
    visible = re.sub(r'<!--.*?-->', '', visible)
    for match in HTML_TAG.finditer(visible):
        name = match[1].lower()
        if name == 'br' and BARE_BR.match(match[0]):
            continue
        if name in HTML_ELEMENTS and name not in KEPT_HTML:
            report.add(number, 'avertissement', f'HTML brut `<{name}>` écarté par le rendu : utiliser la syntaxe Markdown.')
        elif name == 'div' and not match[0].startswith('</') and 'border-left' not in match[0] and 'data-ld-kanban' not in match[0]:
            report.add(number, 'avertissement', '`<div>` sans `border-left` ni `data-ld-kanban` : écarté par le rendu.')
    report.markers.extend((number, match[0], match[1]) for match in TAG.finditer(visible)
                          if match[1].lower() not in HTML_ELEMENTS)


def check_text(text, path='document.md'):
    report = Report(path)
    report.markers = []
    body = text
    offset = 0
    if text.startswith('---\n'):
        end = text.find('\n---', 4)
        if end != -1:
            offset = text[:end + 4].count('\n') + 1
            body = text[end + 4:].split('\n', 1)[1] if '\n' in text[end + 4:] else ''
    lines = list(enumerate(body.split('\n'), start=offset + 1))
    check_container(report, lines, root=True)
    for number, tag, name in report.markers:
        if not re.search(rf'</{re.escape(name)}\s*>', text, re.I):
            report.add(number, 'info', f'`{tag}` s\'affichera comme un Tag marker (pastille jaune, consigne pour un LLM). '
                                       'Pour montrer des chevrons, écrire le passage en code inline.')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('files', nargs='+', type=Path, help='Documents Markdown à vérifier')
    args = parser.parse_args(argv)
    errors = 0
    for path in args.files:
        report = check_text(path.read_text(encoding='utf-8'), str(path))
        for line in report.lines():
            print(line)
        errors += report.errors
    if errors == 0:
        print(f'Directives valides dans {len(args.files)} document(s).')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
