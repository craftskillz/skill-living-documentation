# Skill living-documentation

Une skill qui apprend à un agent à travailler dans un projet [Living Documentation](https://github.com/craftskillz), le module Tessello de documentation vivante. Elle couvre deux sujets.

**Les annotations, tâches de l'utilisateur.** Dans la vue de lecture, l'utilisateur surligne un passage et y attache une note. Chaque annotation est une tâche pour l'agent, à traiter (jaune) ou traitée (verte), avec un fil de réponses, dans `.annotations.json`. La skill donne à l'agent la marche à suivre (lister, faire le travail, ré-ancrer, répondre, clore) et le script [`annotations.py`](skills/living-documentation/scripts/annotations.py), qui écrit au format du Module. Le ré-ancrage est le point délicat : une annotation s'ancre sur le texte *affiché*, pas sur le Markdown, et le script reconstruit ce texte.

**Les directives de mise en forme.** Les commentaires HTML que le Module lit avant un bloc pour régler sa présentation, comme ici un bloc de code centré sur la moitié de la largeur :

````md
<!-- code-width: 1/2 -->
<!-- code-align: center -->
```js
console.log("Hello");
```
````

Le Module ignore sans message une directive mal écrite (`50%`, deux propriétés combinées par `|`, une majuscule, une directive qui précède le mauvais bloc) : le vérificateur [`check_directives.py`](skills/living-documentation/scripts/check_directives.py) rend ces échecs visibles.

[SKILL.md](skills/living-documentation/SKILL.md) porte les étapes et les règles ; les références [annotations](skills/living-documentation/references/annotations.md) et [directives](skills/living-documentation/references/directives.md) ne sont lues que quand l'agent en a besoin.

## Installer dans un projet

Lancer la commande depuis la racine du projet dont la documentation est gérée par Living Documentation, avec le [CLI skills](https://github.com/vercel-labs/skills) :

```sh
# Depuis ce dépôt local
npx skills@latest add /chemin/absolu/vers/skill-living-documentation --skill living-documentation --agent claude-code

# Depuis GitHub
npx skills@latest add craftskillz/skill-living-documentation --skill living-documentation --agent claude-code
```

Ajouter `codex` après `--agent` pour installer aussi la skill pour Codex ; `--copy` remplace le lien symbolique par une copie ; `-g` installe pour l'utilisateur plutôt que pour le projet. Sans le CLI, copier `skills/living-documentation/` dans `.claude/skills/` du projet.

L'agent charge la skill seul lorsqu'il écrit dans un dossier contenant `.living-doc.json` ou `liv-doc-main.md`, ou qu'on lui demande de régler la présentation d'un bloc ; `/living-documentation` la charge à la main.

## Développer

`authoring/` est la source de référence : modifier `authoring/living-documentation/` et jamais `skills/`, que le générateur publie et qui est commité pour que l'installation ne demande aucune étape de build.

```sh
python3 scripts/build_skills.py          # régénère skills/
python3 scripts/build_skills.py --check  # échoue si skills/ n'est pas à jour
python3 -m unittest discover -s tests -v
```

Les scripts copient des règles du Module : le catalogue des directives (`src/lib/directives.ts`), le format et l'ancrage des annotations (`src/lib/annotations.ts`, `src/view/highlights.ts`). Les tests vérifient que la référence des directives montre chaque nom et chaque valeur du script, que chacun de ses exemples passe le vérificateur, et que le script des annotations écrit comme le Module. Pour comparer aussi les scripts au code du Module, y compris le texte affiché reconstruit face au vrai rendu (`tests/fixtures/rendered.md`, demande `node`), après une évolution du Module :

```sh
LIVING_DOCUMENTATION_SOURCE=/chemin/vers/tessello-living-documentation python3 -m unittest discover -s tests -v
```

Pour tester l'installation réelle par le CLI, en copie et en lien symbolique, pour Codex et Claude Code :

```sh
LIVING_DOCUMENTATION_SKILLS_COMMAND="npx --yes skills@latest" python3 -m unittest discover -s tests -v
```

La CI GitHub (`.github/workflows/validate.yml`) exécute ces vérifications à chaque push, sauf la comparaison au Module. `evals/evals.json` décrit les scénarios qui jugent le comportement de l'agent avec la skill ; les tests, eux, ne valident que le packaging et le vérificateur.

## Licence

MIT, voir [LICENSE](LICENSE).
