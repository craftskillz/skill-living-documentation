"""Vérifie le script des annotations : lecture, réponse, clôture, ré-ancrage, et fidélité au Module."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'authoring/living-documentation/scripts/annotations.py'
spec = importlib.util.spec_from_file_location('annotations', SCRIPT)
annotations = importlib.util.module_from_spec(spec)
spec.loader.exec_module(annotations)

DOCUMENT = '# Intro\n\nThe quick **brown fox** jumps over the lazy dog.\n\nA second lazy sentence here.\n'
NOTE = {'id': 'n1', 'selectedText': 'brown fox', 'contextBefore': 'Intro The quick',
        'contextAfter': 'jumps over the lazy dog. A sec', 'note': 'Which fox?', 'createdAt': '2026-03-05T12:00:00.000Z'}
AGENT = {'author': 'agent', 'text': 'Done before.', 'createdAt': '2026-03-06T09:00:00.000Z'}


class Project:
    """Un projet temporaire : docs/.living-doc.json, docs/guide/a.md et ses annotations."""

    def __init__(self, entries=None, document=DOCUMENT, extra=None):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'docs'
        (self.root / 'guide').mkdir(parents=True)
        (self.root / '.living-doc.json').write_text('{}', encoding='utf-8')
        self.document = self.root / 'guide/a.md'
        self.document.write_text(document, encoding='utf-8')
        if entries is not None:
            data = {'guide/a': entries, **(extra or {})}
            (self.root / '.annotations.json').write_text(json.dumps(data, indent=2), encoding='utf-8')

    def run(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = annotations.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def raw(self):
        return (self.root / '.annotations.json').read_text(encoding='utf-8')

    def data(self):
        return json.loads(self.raw())

    def close(self):
        self.temp.cleanup()


class ProjectTest(unittest.TestCase):
    def project(self, *args, **kwargs):
        project = Project(*args, **kwargs)
        self.addCleanup(project.close)
        return project


class Listing(ProjectTest):
    def test_lists_tasks_to_do_with_line_placement_note_and_replies(self):
        project = self.project([{**NOTE, 'replies': [AGENT]}, {**NOTE, 'id': 'n2', 'status': 'done'}])
        code, out, _ = project.run('list', project.document)
        self.assertEqual(code, 0)
        self.assertIn('n1 [à traiter] ligne 3, placée', out)
        self.assertIn('note : Which fox?', out)
        self.assertIn('réponse (agent, 2026-03-06) : Done before.', out)
        self.assertNotIn('n2', out)
        self.assertIn('n2 [traitée]', project.run('list', project.document, '--all')[1])

    def test_a_folder_lists_the_tasks_of_its_documents_but_not_its_manifests(self):
        project = self.project([NOTE], extra={'guide/liv-doc-main': [{**NOTE, 'id': 'manifest'}], 'b': [{**NOTE, 'id': 'nb'}]})
        (project.root / 'b.md').write_text(DOCUMENT, encoding='utf-8')
        (project.root / 'guide/liv-doc-main.md').write_text('---\norder: []\n---\n', encoding='utf-8')
        out = project.run('list', project.root)[1]
        self.assertIn('n1 [à traiter]', out)
        self.assertIn('nb [à traiter]', out)
        self.assertNotIn('manifest', out)

    def test_no_file_or_no_task(self):
        project = self.project()
        self.assertIn('Aucune annotation à traiter. Fichier lu : ', project.run('list', project.document)[1])

    def test_placement_states(self):
        project = self.project([{**NOTE, 'contextBefore': 'Something else'},
                                {**NOTE, 'id': 'n2', 'selectedText': 'purple cat', 'contextBefore': '', 'contextAfter': ''},
                                {**NOTE, 'id': 'n3', 'selectedText': 'lazy', 'contextBefore': 'nothing', 'contextAfter': ''}])
        out = project.run('list', project.document)[1]
        self.assertIn('n1 [à traiter] ligne 3, contexte modifié', out)
        self.assertIn('n2 [à traiter] ligne inconnue, orpheline', out)
        self.assertIn('n3 [à traiter] ligne 3, orpheline', out)

    def test_the_nearest_folder_holding_the_annotations_wins_over_a_project_file_higher_up(self):
        # Le cas d'un dépôt : arolla/.living-doc.json, et le projet du Module dans arolla/MISSIONS/IGN, sans .living-doc.json.
        project = self.project()
        nested = project.root / 'MISSIONS/IGN'
        nested.mkdir(parents=True)
        document = nested / 'mission.md'
        document.write_text(DOCUMENT, encoding='utf-8')
        (nested / '.annotations.json').write_text(json.dumps({'mission': [NOTE]}, indent=2), encoding='utf-8')
        code, out, _ = project.run('list', document)
        self.assertEqual(code, 0)
        self.assertIn('n1 [à traiter]', out)
        self.assertIn(f'Fichier lu : {nested.resolve() / ".annotations.json"}', out)
        project.run('reply', document, 'n1', '--text', 'Fait.', '--done')
        self.assertEqual(json.loads((nested / '.annotations.json').read_text())['mission'][0]['status'], 'done')
        self.assertFalse((project.root / '.annotations.json').exists())

    def test_root_can_be_forced_and_must_contain_the_document(self):
        project = self.project([NOTE])
        sub = project.root / 'guide'
        (sub / '.annotations.json').write_text(json.dumps({'a': [{**NOTE, 'id': 'stale'}]}), encoding='utf-8')
        self.assertIn('stale', project.run('list', project.document)[1])
        out = project.run('list', project.document, '--root', project.root)[1]
        self.assertIn('n1 [à traiter]', out)
        self.assertNotIn('stale', out)
        code, _, err = project.run('list', project.document, '--root', project.root / 'ailleurs')
        self.assertEqual(code, 1)
        self.assertIn("n'est pas dans le dossier de projet", err)

    def test_outside_a_project(self):
        with tempfile.TemporaryDirectory() as temp:
            document = Path(temp) / 'a.md'
            document.write_text('x', encoding='utf-8')
            code, _, err = Project.run(None, 'list', document)
            self.assertEqual(code, 1)
            self.assertIn('--root', err)


class Replying(ProjectTest):
    def test_reply_done_appends_an_agent_reply_and_sets_the_status_last_keeping_everything_else(self):
        project = self.project([{**NOTE, 'extra': {'deep': 1}}, {**NOTE, 'id': 'n2'}], extra={'other': [NOTE]})
        code, out, _ = project.run('reply', project.document, 'n1', '--text', '  Nommé : le renard roux. ', '--done')
        self.assertEqual(code, 0)
        self.assertIn('annotation traitée', out)
        data = project.data()
        entry = data['guide/a'][0]
        self.assertEqual(list(entry), [*NOTE, 'extra', 'replies', 'status'])
        self.assertEqual(entry['status'], 'done')
        self.assertEqual((entry['replies'][0]['author'], entry['replies'][0]['text']), ('agent', 'Nommé : le renard roux.'))
        self.assertRegex(entry['replies'][0]['createdAt'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$')
        self.assertEqual(data['guide/a'][1], {**NOTE, 'id': 'n2'})
        self.assertEqual(data['other'], [NOTE])

    def test_written_like_the_module(self):
        project = self.project([NOTE])
        project.run('reply', project.document, 'n1', '--text', 'é', '--done')
        raw = project.raw()
        self.assertFalse(raw.endswith('\n'))
        self.assertIn('"text": "é"', raw)
        self.assertEqual(raw, json.dumps(json.loads(raw), indent=2, ensure_ascii=False))

    def test_a_question_leaves_the_task_to_do_and_appends_to_the_thread(self):
        project = self.project([{**NOTE, 'status': 'todo', 'replies': [AGENT]}])
        project.run('reply', project.document, 'n1', '--text', 'Lequel ?')
        entry = project.data()['guide/a'][0]
        self.assertEqual(entry['status'], 'todo')
        self.assertEqual([each['text'] for each in entry['replies']], ['Done before.', 'Lequel ?'])
        self.assertEqual(list(entry)[-2:], ['status', 'replies'])

    def test_refusals_write_nothing(self):
        project = self.project([{**NOTE, 'replies': 'keep me'}])
        before = project.raw()
        for args, message in ((('n1', '--text', ' '), 'vide'), (('nope', '--text', 'x'), 'Aucune annotation'),
                              (('n1', '--text', 'x'), 'pas une liste')):
            with self.subTest(args=args):
                code, _, err = project.run('reply', project.document, *args)
                self.assertEqual(code, 1)
                self.assertIn(message, err)
        self.assertEqual(project.raw(), before)

    def test_invalid_json_is_never_overwritten(self):
        project = self.project([NOTE])
        (project.root / '.annotations.json').write_text('{oops', encoding='utf-8')
        code, _, err = project.run('reply', project.document, 'n1', '--text', 'x')
        self.assertEqual(code, 1)
        self.assertIn('JSON valide', err)
        self.assertEqual(project.raw(), '{oops')


class Reanchoring(ProjectTest):
    def test_reanchors_on_a_rewritten_passage_with_30_characters_of_rendered_context(self):
        rewritten = '# Intro\n\nThe quick **red fox** leaps over the lazy dog.\n\nA second lazy sentence here.\n'
        project = self.project([NOTE], document=rewritten)
        self.assertIn('orpheline', project.run('list', project.document)[1])
        code, out, _ = project.run('reanchor', project.document, 'n1', '--passage', 'red  fox')
        self.assertEqual(code, 0)
        self.assertIn('(placée)', out)
        entry = project.data()['guide/a'][0]
        self.assertEqual(entry['selectedText'], 'red fox')
        self.assertEqual(entry['contextBefore'], 'Intro The quick')
        self.assertEqual(entry['contextAfter'], 'leaps over the lazy dog. A s')
        self.assertIn('placée', project.run('list', project.document)[1])

    def test_refuses_a_passage_absent_or_repeated(self):
        project = self.project([NOTE])
        before = project.raw()
        self.assertIn('introuvable', project.run('reanchor', project.document, 'n1', '--passage', 'purple cat')[2])
        self.assertIn('présent 2 fois', project.run('reanchor', project.document, 'n1', '--passage', 'lazy')[2])
        self.assertIn('introuvable', project.run('reanchor', project.document, 'n1', '--passage', '**brown fox**')[2])
        self.assertEqual(project.raw(), before)


class ModuleAgreement(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('LIVING_DOCUMENTATION_SOURCE'), 'Définir LIVING_DOCUMENTATION_SOURCE pour comparer au Module')
    def test_format_constants_match_the_module(self):
        source = Path(os.environ['LIVING_DOCUMENTATION_SOURCE'])
        highlights = (source / 'src/view/highlights.ts').read_text(encoding='utf-8')
        self.assertIn(f'CONTEXT_LENGTH = {annotations.CONTEXT_LENGTH};', highlights)
        model = (source / 'src/lib/annotations.ts').read_text(encoding='utf-8')
        self.assertIn('export type AnnotationStatus = "todo" | "done";', model)
        self.assertIn('author: "agent" | "user";', model)
        self.assertIn('export const ANNOTATIONS_FILE', (source / 'src/lib/annotationKeys.ts').read_text(encoding='utf-8'))
        self.assertIn(f'"{annotations.ANNOTATIONS_FILE}"', (source / 'src/lib/annotationKeys.ts').read_text(encoding='utf-8'))


class RenderedText(unittest.TestCase):
    def test_markdown_syntax_comments_and_mermaid_are_left_out(self):
        markdown = ('---\ntitle: x\n---\n# Titre **gras**\n\n<!-- quote-type: tip -->\n> Lire la *doc* et [le guide](g.md).\n\n'
                    '- [x] Fait\n\n| A | `B` |\n|---|---|\n| 1 | 2 |\n\n```mermaid\ngraph TD\n```\n\n```js\nconst a = 1;\n```\n\n'
                    'Voir <# add footnote avec la source #> et <# todo #>, `<# en code #>`, <old-tag> et snake_case_name.\n')
        self.assertEqual(annotations.normalize(annotations.rendered_text(markdown)),
                         'Titre gras Lire la doc et le guide. Fait A B 1 2 const a = 1; '
                         'Voir add footnote avec l… et todo, <# en code #>, et snake_case_name.')

    @unittest.skipUnless(os.environ.get('LIVING_DOCUMENTATION_SOURCE') and shutil.which('node'),
                         'Définir LIVING_DOCUMENTATION_SOURCE (et avoir node) pour comparer au rendu du Module')
    def test_matches_the_module_rendering(self):
        source = Path(os.environ['LIVING_DOCUMENTATION_SOURCE']).resolve()
        markdown = (ROOT / 'tests/fixtures/rendered.md').read_text(encoding='utf-8')
        script = f'''
import {{ parseDocument }} from "{(source / 'src/lib/document.ts').as_posix()}";
import {{ renderDocument }} from "{(source / 'src/lib/render.ts').as_posix()}";
const text = require("node:fs").readFileSync(0, "utf8");
const html = renderDocument(parseDocument(text, "a.md"), "a.md", {{}}, {{ softBreaks: false }});
process.stdout.write(html);
'''.replace('require("node:fs")', '(await import("node:fs"))')
        with tempfile.TemporaryDirectory() as temp:
            runner = Path(temp) / 'render.mts'
            runner.write_text(script, encoding='utf-8')
            html = subprocess.run(['node', str(runner)], input=markdown, text=True, capture_output=True, check=True).stdout
        html = re.sub(r'<div class="ld-mermaid.*?</div>', '', html, flags=re.S)
        # Une pastille affiche son libellé ; son title (le marqueur tel qu'écrit) contient des chevrons.
        html = re.sub(r'<mark class="ld-tag-marker".*?data-src="[^"]*">(.*?)</mark>', r'\1', html, flags=re.S)
        text = re.sub(r'<[^>]+>', '', html)
        for entity, character in (('&#x3C;', '<'), ('&lt;', '<'), ('&gt;', '>'), ('&quot;', '"'), ('&amp;', '&')):
            text = text.replace(entity, character)
        self.assertEqual(annotations.normalize(annotations.rendered_text(markdown)), annotations.normalize(text))


if __name__ == '__main__':
    unittest.main()
