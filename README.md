# Skill living-documentation

Une skill qui apprend à un agent à écrire les documents Markdown de [Living Documentation](../../tessello-living-documentation), le module Tessello de documentation vivante. Ce premier volet couvre les **directives** : les commentaires HTML que le Module lit avant un bloc pour régler sa présentation, comme ici un bloc de code centré sur la moitié de la largeur :

````md
<!-- code-width: 1/2 -->
<!-- code-align: center -->
```js
console.log("Hello");
```
````

Le Module ignore sans message une directive mal écrite (`50%`, deux propriétés combinées par `|`, une majuscule, une directive qui précède le mauvais bloc). La skill donne donc à l'agent :

- les règles d'écriture et la façon de reconnaître un projet Living Documentation, dans [SKILL.md](skills/living-documentation/SKILL.md) ;
- le [catalogue](skills/living-documentation/references/directives.md) des directives et de leurs valeurs, chargé seulement quand l'agent écrit ou corrige une directive ;
- un vérificateur, [`check_directives.py`](skills/living-documentation/scripts/check_directives.py), qui rend visibles les échecs silencieux : directives ignorées, colonnes non fermées, HTML brut écarté, chevrons qui deviendront des Tag markers.

La skill grandira par d'autres références à côté du catalogue (frontmatter, Tag markers, tableaux Kanban…), chacune pointée depuis `SKILL.md`.

## Installer dans un projet

Lancer la commande depuis la racine du projet dont la documentation est gérée par Living Documentation, avec le [CLI skills](https://github.com/vercel-labs/skills) :

```sh
# Depuis ce dépôt local
npx skills@latest add /chemin/absolu/vers/skill-living-documentation --skill living-documentation --agent claude-code

# Une fois le dépôt publié sur GitHub
npx skills@latest add <compte>/skill-living-documentation --skill living-documentation --agent claude-code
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

Le catalogue des valeurs vit dans `check_directives.py` ; c'est une copie de `src/lib/directives.ts` du Module. Les tests vérifient que la référence montre chaque nom et chaque valeur du script, et que chaque exemple de la référence passe le vérificateur. Pour comparer aussi le script au code du Module, après une évolution des directives :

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
