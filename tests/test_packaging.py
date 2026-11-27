"""Vérifie les bundles générés et, sur demande, une installation réelle par le CLI skills."""
import importlib.util
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('builder', ROOT / 'scripts/build_skills.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
NAMES = {'living-documentation'}
SKILL = '---\nname: {name}\ndescription: {description}\n---\n\n# Démo\n\n{body}\n'


def write_skill(root, name='demo', description='Une skill de démonstration.', body='Texte.', extra=None):
    folder = root / name
    folder.mkdir(parents=True)
    (folder / 'entrypoint.md').write_text(SKILL.format(name=name, description=description, body=body), encoding='utf-8')
    for relative, content in (extra or {}).items():
        (folder / relative).parent.mkdir(parents=True, exist_ok=True)
        (folder / relative).write_text(content, encoding='utf-8')
    return folder


def assert_bundle(test, folder):
    test.assertTrue((folder / 'SKILL.md').is_file())
    test.assertEqual(len(list(folder.rglob('SKILL.md'))), 1)
    for document in folder.rglob('*.md'):
        text = builder.CODE.sub('', document.read_text(encoding='utf-8'))
        for link in re.findall(r'\[[^\]]*\]\(([^)\s]+)\)', text):
            if '://' in link or link.startswith(('#', 'mailto:')):
                continue
            target = (document.parent / link.split('#')[0]).resolve()
            test.assertTrue(target.is_relative_to(folder.resolve()), f'Dépendance externe : {document} : {link}')
            test.assertTrue(target.is_file(), f'Ressource manquante : {document} : {link}')


class PackagingTests(unittest.TestCase):
    def test_committed_bundles_match_sources(self):
        self.assertTrue(builder.synchronize(ROOT / 'skills', builder.planned_files(), check=True),
                        'Lancer python3 scripts/build_skills.py')
        self.assertEqual({p.parent.name for p in (ROOT / 'skills').glob('*/SKILL.md')}, NAMES)

    def test_published_frontmatter_is_valid(self):
        for name in NAMES:
            path = ROOT / 'skills' / name / 'SKILL.md'
            fields = builder.frontmatter(path.read_text(encoding='utf-8'), path)
            self.assertEqual(fields['name'], name)
            self.assertTrue(fields['description'])

    def test_each_skill_works_without_sibling_files(self):
        with tempfile.TemporaryDirectory() as temp:
            for name in sorted(NAMES):
                target = Path(temp) / name
                shutil.copytree(ROOT / 'skills' / name, target)
                assert_bundle(self, target)

    def test_entrypoint_becomes_skill_and_links_are_rewritten(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            write_skill(source, body='Voir [le guide](references/guide.md).',
                        extra={'references/guide.md': 'Retour au [point d\'entrée](../entrypoint.md#démo).'})
            files = builder.planned_files(source)
            self.assertEqual(set(files), {Path('demo/SKILL.md'), Path('demo/references/guide.md')})
            self.assertIn(b'](../SKILL.md#d', files[Path('demo/references/guide.md')])

    def test_links_shown_as_code_are_not_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            write_skill(source, body='Format : `[^n]: [Titre](URL)`.\n\n```md\n[x](absent.md)\n```')
            self.assertIn(Path('demo/SKILL.md'), builder.planned_files(source))

    def test_rejects_link_outside_bundle(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            write_skill(source, body='Lire [AGENTS](../../AGENTS.md).')
            with self.assertRaisesRegex(ValueError, 'hors du bundle'):
                builder.planned_files(source)

    def test_rejects_invalid_frontmatter(self):
        cases = [dict(name='Demo'), dict(name='demo', description=''),
                 dict(name='demo', description='Par exemple `<!-- width: 1/2 -->`.')]
        for case in cases:
            with self.subTest(**case), tempfile.TemporaryDirectory() as temp:
                source = Path(temp)
                folder = write_skill(source, name='demo')
                (folder / 'entrypoint.md').write_text(
                    SKILL.format(name=case['name'], description=case.get('description', 'ok'), body='x'), encoding='utf-8')
                with self.assertRaises(ValueError):
                    builder.planned_files(source)

    def test_check_detects_drift_and_obsolete_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            files = {Path('demo/SKILL.md'): b'canonical'}
            builder.synchronize(target, files)
            self.assertTrue(builder.synchronize(target, files, check=True))
            (target / 'demo/SKILL.md').write_text('drift')
            self.assertFalse(builder.synchronize(target, files, check=True))
            builder.synchronize(target, files)
            (target / 'demo/obsolete.md').write_text('old')
            self.assertFalse(builder.synchronize(target, files, check=True))
            builder.synchronize(target, files)
            self.assertFalse((target / 'demo/obsolete.md').exists())


@unittest.skipUnless(os.environ.get('LIVING_DOCUMENTATION_SKILLS_COMMAND'),
                     'Définir LIVING_DOCUMENTATION_SKILLS_COMMAND pour tester le vrai CLI skills')
class SkillsCliTests(unittest.TestCase):
    def test_discovery_and_project_installs(self):
        command = shlex.split(os.environ['LIVING_DOCUMENTATION_SKILLS_COMMAND'])
        environment = dict(os.environ, DO_NOT_TRACK='1', DISABLE_TELEMETRY='1')
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            exported = temp / 'repository'
            shutil.copytree(ROOT / 'skills', exported / 'skills')
            shutil.copytree(ROOT / 'authoring', exported / 'authoring')
            listed = subprocess.run(command + ['add', str(exported), '--list'], cwd=temp, env=environment,
                                    text=True, capture_output=True, timeout=120)
            self.assertEqual(listed.returncode, 0, listed.stderr + listed.stdout)
            for name in NAMES:
                self.assertIn(name, listed.stdout)
            for mode in ('symlink', 'copy'):
                for name in sorted(NAMES):
                    with self.subTest(mode=mode, skill=name):
                        project = temp / f'{name}-{mode}'
                        (project / '.claude').mkdir(parents=True)
                        args = command + ['add', str(exported), '--skill', name,
                                          '--agent', 'codex', 'claude-code', '--yes']
                        if mode == 'copy':
                            args.append('--copy')
                        installed = subprocess.run(args, cwd=project, env=environment,
                                                   text=True, capture_output=True, timeout=120)
                        self.assertEqual(installed.returncode, 0, installed.stderr + installed.stdout)
                        for agent_dir in ('.agents', '.claude'):
                            folder = project / agent_dir / 'skills' / name
                            assert_bundle(self, folder)
                            for original in (exported / 'skills' / name).rglob('*'):
                                if original.is_file():
                                    relative = original.relative_to(exported / 'skills' / name)
                                    self.assertEqual((folder / relative).read_bytes(), original.read_bytes())
                        if mode == 'symlink':
                            self.assertTrue((project / '.claude/skills' / name).is_symlink())


if __name__ == '__main__':
    unittest.main()
