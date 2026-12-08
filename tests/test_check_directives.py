"""Vérifie le vérificateur de directives et l'accord de son catalogue avec la référence et le Module."""
import importlib.util
import os
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'authoring/living-documentation'
spec = importlib.util.spec_from_file_location('checker', SKILL / 'scripts/check_directives.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def findings(text):
    """Les constats du vérificateur : (ligne, niveau, message)."""
    return sorted(checker.check_text(text).items)


def levels(text):
    return [level for _, level, _ in findings(text)]


class ValidDocuments(unittest.TestCase):
    def test_every_example_of_the_reference_is_valid(self):
        reference = (SKILL / 'references/directives.md').read_text(encoding='utf-8')
        examples = re.findall(r'^(`{3,})md\n(.*?)^\1$', reference, re.M | re.S)
        self.assertGreaterEqual(len(examples), 6)
        for _, example in examples:
            with self.subTest(example=example[:40]):
                self.assertEqual(findings(example), [])

    def test_directives_before_their_block(self):
        text = ('<!-- code-width: 1/2 -->\n<!-- code-align: center -->\n```\n// code ici\n\nconst a="Hello";\n```\n\n'
                '<!-- image-width: 1/3 -->\n\n![x](a.png)\n\n> <!-- table-rounded -->\n> | a |\n> |---|\n')
        self.assertEqual(findings(text), [])

    def test_directives_shown_in_code_are_not_checked(self):
        self.assertEqual(findings('```md\n<!-- image-width: 50% -->\n```\n'), [])
        self.assertEqual(findings('Écrire `<!-- image-width: 50% -->` puis `List<T>`.\n'), [])

    def test_frontmatter_is_skipped_and_lines_keep_their_number(self):
        self.assertEqual(findings('---\ntitle: x\n---\n<!-- image-width: 50% -->\n![x](a.png)\n')[0][0], 4)

    def test_unknown_comments_are_free_text(self):
        self.assertEqual(findings('<!-- TODO relire -->\nTexte.\n'), [])


class SilentFailures(unittest.TestCase):
    def test_value_outside_the_catalogue(self):
        self.assertEqual(levels('<!-- image-width: 50% -->\n![x](a.png)\n'), ['erreur'])
        self.assertIn('minuscules', findings('<!-- quote-type: Tip -->\n> x\n')[0][2])

    def test_combined_directives(self):
        self.assertIn('une directive par commentaire',
                      findings('<!-- table-style: compact | table-border: bordered -->\n| a |\n|---|\n')[0][2])

    def test_directive_on_the_wrong_block(self):
        self.assertIn('paragraphe', findings('<!-- image-align: right -->\nUn paragraphe.\n')[0][2])
        self.assertIn('liste', findings('<!-- image-width: 1/2 -->\n- ![x](a.png)\n')[0][2])

    def test_directive_does_not_reach_the_second_block(self):
        self.assertEqual(levels('<!-- image-width: 1/2 -->\nTexte.\n\n![x](a.png)\n'), ['erreur'])

    def test_misspelled_name_and_flag_with_value(self):
        self.assertEqual(levels('<!-- image-size: 1/2 -->\n![x](a.png)\n'), ['erreur'])
        self.assertEqual(levels('<!-- table-rounded: yes -->\n| a |\n|---|\n'), ['erreur'])
        self.assertEqual(levels('<!-- table-checkboxes: yes -->\n| | a |\n|---|---|\n'), ['erreur'])

    def test_table_checkboxes(self):
        self.assertEqual(findings('<!-- table-checkboxes -->\n|     | a |\n|---|---|\n| [x] | 1 |\n'), [])
        self.assertEqual(levels('<!-- table-checkboxes -->\nTexte.\n'), ['erreur'])

    def test_neutral_rounded_callout(self):
        self.assertEqual(findings('<!-- quote-type: neutral -->\n<!-- quote-rounded -->\n> x\n'), [])
        self.assertEqual(levels('<!-- quote-rounded: yes -->\n> x\n'), ['erreur'])
        self.assertEqual(levels('<!-- quote-rounded -->\nTexte.\n'), ['erreur'])

    def test_header_fill_is_a_table_fill_only(self):
        self.assertEqual(findings('<!-- table-fill: header -->\n| a |\n|---|\n'), [])
        self.assertEqual(levels('<!-- table-style: header -->\n| a |\n|---|\n'), ['erreur'])

    def test_mermaid_size_before_a_diagram_only(self):
        self.assertEqual(findings('<!-- mermaid-width: 1/2 -->\n<!-- mermaid-align: center -->\n```mermaid\ngraph TD\n```\n'), [])
        self.assertEqual(findings('<!-- code-width: 1/2 -->\n```mermaid\ngraph TD\n```\n'), [])
        self.assertIn('diagramme Mermaid', findings('<!-- mermaid-width: 1/2 -->\n```js\nx\n```\n')[0][2])
        self.assertEqual(levels('<!-- mermaid-width: 50% -->\n```mermaid\ngraph TD\n```\n'), ['erreur'])

    def test_unclosed_compare_and_code(self):
        self.assertEqual(levels(':::compare\nx\n'), ['erreur'])
        self.assertEqual(levels('```js\nx\n'), ['erreur'])


class Columns(unittest.TestCase):
    LAYOUT = '<!-- layout-columns: {} -->\n<!-- col -->\nA\n<!-- col -->\nB\n<!-- /layout-columns -->\n'

    def test_valid_layout_even_without_blank_lines(self):
        self.assertEqual(findings(self.LAYOUT.format('1/2 | gap: lg | horizontal-align: stretch')), [])

    def test_border_and_rounded(self):
        self.assertEqual(findings(self.LAYOUT.format('border: normal | rounded')), [])
        self.assertEqual(levels(self.LAYOUT.format('rounded')), ['avertissement'])
        self.assertEqual(levels(self.LAYOUT.format('border: thick')), ['erreur'])

    def test_former_text_align_is_a_warning(self):
        self.assertEqual(levels(self.LAYOUT.format('text-align: center')), ['avertissement'])

    def test_invalid_option_and_ratio_mismatch(self):
        self.assertEqual(levels(self.LAYOUT.format('2/1/1 | gap: xl')), ['avertissement', 'erreur'])

    def test_unclosed_and_nested_layouts(self):
        self.assertEqual(levels('<!-- layout-columns -->\n<!-- col -->\nA\n'), ['erreur'])
        self.assertIn('premier niveau', findings('> <!-- layout-columns -->\n> <!-- col -->\n> A\n')[0][2])

    def test_directive_before_a_column_mark_is_lost(self):
        self.assertEqual(levels(self.LAYOUT.format('1/1').replace('A\n', 'A\n<!-- image-width: 1/2 -->\n')), ['avertissement'])


class Cards(unittest.TestCase):
    def test_valid_cards(self):
        self.assertEqual(findings('<!-- card: Recette | style: bristol | width: 1/2 | align: right -->\n\nTexte.\n\n<!-- /card -->\n'), [])
        self.assertEqual(findings('<!-- card -->\nTexte.\n<!-- /card -->\n'), [])
        self.assertEqual(findings('<!-- card | style: deck -->\nTexte.\n<!-- /card -->\n'), [])
        self.assertEqual(findings('<!-- card: Note : à lire -->\nTexte.\n<!-- /card -->\n'), [])
        self.assertEqual(findings('<!-- card: T | style: deck | color: navy | width: 1/3 -->\nTexte.\n<!-- /card -->\n'), [])

    def test_cards_nest_and_go_in_and_around_columns(self):
        self.assertEqual(findings('<!-- card: A -->\n<!-- card: B -->\nX\n<!-- /card -->\nY\n<!-- /card -->\n'), [])
        self.assertEqual(findings('<!-- layout-columns -->\n<!-- col -->\n<!-- card: A -->\nA\n<!-- /card -->\n<!-- col -->\nB\n<!-- /layout-columns -->\n'), [])
        self.assertEqual(findings('<!-- card: C -->\n<!-- layout-columns -->\n<!-- col -->\nA\n<!-- col -->\nB\n<!-- /layout-columns -->\n<!-- /card -->\n'), [])

    def test_directives_apply_inside_a_card(self):
        self.assertEqual(findings('<!-- card: T -->\n<!-- table-rounded -->\n| a |\n|---|\n<!-- /card -->\n'), [])

    def test_invalid_options(self):
        self.assertEqual(levels('<!-- card: T | style: neon -->\nX\n<!-- /card -->\n'), ['erreur'])
        self.assertEqual(levels('<!-- card: T | color: #ff0000 -->\nX\n<!-- /card -->\n'), ['erreur'])
        self.assertEqual(levels('<!-- card: T | width: 50% -->\nX\n<!-- /card -->\n'), ['erreur'])
        self.assertEqual(levels('<!-- card: T | colour: red -->\nX\n<!-- /card -->\n'), ['erreur'])
        self.assertEqual(findings('<!-- card: T | style: Deck -->\nX\n<!-- /card -->\n'), [])  # le Module lit les options en minuscules

    def test_unclosed_stray_and_nested_in_a_quote(self):
        self.assertEqual(levels('<!-- card: T -->\nX\n'), ['erreur'])
        self.assertEqual(levels('X\n<!-- /card -->\n'), ['avertissement'])
        self.assertIn('premier niveau', findings('> <!-- card: T -->\n> X\n> <!-- /card -->\n')[0][2])

    def test_directive_before_a_card_mark_is_lost(self):
        self.assertEqual(levels('<!-- image-width: 1/2 -->\n<!-- card: T -->\n![x](a.png)\n<!-- /card -->\n'), ['avertissement'])


class Html(unittest.TestCase):
    def test_kept_html_shapes(self):
        text = ('<details>\n<summary>Plus</summary>\n\nCorps\n\n</details>\n\n'
                '<div style="background:#eff6ff;border-left:4px solid #3b82f6;color:#1e3a5f;">\n\nTexte\n\n</div>\n\n'
                'Un <span style="color:#3b82f6;">mot</span> et <a href="https://x.dev" target="_blank">lien</a>.\n')
        self.assertEqual(findings(text), [])

    def test_a_bare_line_break_is_kept(self):
        self.assertEqual(findings('| a |\n|---|\n| ligne 1<br>ligne 2 |\n\nUn<br/>deux<br />trois<BR>quatre\n'), [])

    def test_dropped_html(self):
        self.assertEqual(levels('Ligne<br class="x">suite\n'), ['avertissement'])
        self.assertEqual(levels('<div class="x">\n\nTexte\n\n</div>\n'), ['avertissement'])

    def test_chevrons_outside_code_are_dropped_html(self):
        self.assertEqual(levels('Une List<T> et <add-footnote cite la source>.\n'), ['avertissement', 'avertissement'])
        self.assertEqual(levels('<custom>x</custom>\n'), ['avertissement'])
        self.assertEqual(findings('Une `List<T>`, un lien <https://x.dev>, une adresse <a@b.fr> et <# une directive #>.\n'), [])


class CatalogueAgreement(unittest.TestCase):
    """Le catalogue du script est la source des valeurs : la référence doit toutes les montrer."""

    def test_reference_lists_every_name_and_value(self):
        reference = (SKILL / 'references/directives.md').read_text(encoding='utf-8')
        prose = re.sub(r'^(`{3,}).*?^\1[ \t]*$', '', reference, flags=re.S | re.M)
        words = {match[2].strip() for match in re.finditer(r'(`+)(.+?)\1', prose)}
        for name, (_, allowed) in checker.DIRECTIVES.items():
            self.assertIn(name, words)
            for value in allowed if isinstance(allowed, tuple) else ():
                self.assertIn(value, words, f'{name}: {value}')
        for value in checker.VERTICAL_ALIGNS + checker.HORIZONTAL_ALIGNS + checker.GAPS + checker.COLUMN_BORDERS + checker.CARD_STYLES + checker.CARD_COLORS:
            self.assertIn(value, words)

    @unittest.skipUnless(os.environ.get('LIVING_DOCUMENTATION_SOURCE'),
                         'Définir LIVING_DOCUMENTATION_SOURCE (dépôt tessello-living-documentation) pour comparer au Module')
    def test_catalogue_matches_the_module(self):
        source = (Path(os.environ['LIVING_DOCUMENTATION_SOURCE']) / 'src/lib/directives.ts').read_text(encoding='utf-8')

        def constant(name):
            match = re.search(rf'const {name}\s*=\s*\[([^\]]*)\]', source)
            self.assertIsNotNone(match, f'{name} absent de directives.ts')
            return tuple(re.findall(r'"([^"]+)"', match[1]))

        for name in ('WIDTHS', 'ALIGNS', 'TABLE_DENSITIES', 'TABLE_FILLS', 'TABLE_BORDERS', 'TABLE_COLORS',
                     'VERTICAL_ALIGNS', 'HORIZONTAL_ALIGNS', 'GAPS', 'COLUMN_BORDERS', 'CARD_STYLES', 'CARD_COLORS'):
            with self.subTest(constant=name):
                self.assertEqual(constant(name), getattr(checker, name))
        aliases = dict(re.findall(r'(\w+): "(\w+)"', re.search(r'CALLOUT_ALIASES[^{]*\{([^}]*)\}', source)[1]))
        self.assertEqual(aliases, checker.QUOTE_ALIASES)
        self.assertEqual(constant('CALLOUT_TYPES'), checker.QUOTE_TYPES)  # les alias y sont ajoutés par un spread
        for name in checker.DIRECTIVES:
            family, _, _ = name.partition('-')
            if family == 'mermaid':  # read by render.ts as code-* before a Mermaid block
                renderer = (Path(os.environ['LIVING_DOCUMENTATION_SOURCE']) / 'src/lib/render.ts').read_text(encoding='utf-8')
                self.assertIn('/^mermaid-/, "code-"', renderer)
                continue
            self.assertRegex(source, rf'"{re.escape(name)}"|`\$\{{kind\}}-{re.escape(name.split("-", 1)[1])}`'
                             if family in ('image', 'code') else rf'"{re.escape(name)}"')


if __name__ == '__main__':
    unittest.main()
