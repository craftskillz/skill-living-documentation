---
name: living-documentation
description: Travailler dans un projet Living Documentation (module Tessello), dossier contenant `.annotations.json`, `.living-doc.json` ou `liv-doc-main.md` - traiter les annotations comme des tâches (lire `.annotations.json`, faire le travail, répondre, clore, ré-ancrer), et écrire les documents Markdown avec leurs marqueurs de mise en forme, les directives en commentaires HTML (`<!-- image-width -->`, colonnes, cartes, encadrés, tableaux stylés). Utiliser pour traiter les annotations d'un tel projet, y rédiger ou modifier un document, ou régler la présentation d'un bloc.
---

# Living Documentation

Un projet Living Documentation est un dossier de documents Markdown, lus et édités par l'utilisateur dans le module Tessello, et par les agents directement sur disque. Son **dossier de projet** est celui que l'utilisateur a choisi dans le Module ; on le reconnaît à `.annotations.json` (dès la première annotation) ou à `.living-doc.json` (dès que le projet a des réglages), à sa racine. Un dépôt peut en contenir plusieurs, et un `.living-doc.json` plus haut dans le dépôt n'en fait pas le dossier de projet. Chaque dossier peut aussi contenir un `liv-doc-main.md` : ce fichier réservé donne l'ordre des entrées du dossier, ce n'est pas un document à rédiger.

Dans les commandes ci-dessous, `<skill>` est le dossier de cette skill, celui qui contient ce fichier ; les lancer depuis la racine du dépôt ou du projet.

## Annotations : les tâches de l'utilisateur

Dans la vue de lecture, l'utilisateur surligne un passage et y attache une note : une **annotation**. Chaque annotation est une tâche pour l'agent, **à traiter** (jaune) ou **traitée** (verte), suivie d'un fil de réponses. Elles vivent dans `.annotations.json`, à la racine du projet, jamais dans le texte des documents.

Quand l'utilisateur demande de traiter les annotations, d'un document ou de tout le projet :

1. **Lister** les tâches à traiter :

   ```sh
   python3 <skill>/scripts/annotations.py list docs/guide.md   # ou un dossier : tous ses documents
   ```

   Chaque tâche donne son `id`, la ligne du Markdown, son placement, le passage, la note et les réponses déjà échangées. La dernière réponse de l'utilisateur précise la note. La dernière ligne nomme le `.annotations.json` lu : le plus proche du document en remontant. Si ce n'est pas celui du projet de l'utilisateur, ajouter `--root <dossier de projet>` à chaque commande.
2. **Faire le travail** demandé, dans le document, en suivant les règles des directives ci-dessous.
3. **Ré-ancrer** l'annotation quand le passage annoté a été réécrit, sur quelques mots du nouveau texte tel qu'il s'affiche (sans syntaxe Markdown), présents une seule fois dans le document :

   ```sh
   python3 <skill>/scripts/annotations.py reanchor docs/guide.md <id> --passage "le renard roux"
   ```

4. **Répondre et clore** : la réponse dit ce qui a été fait, en une ou deux phrases que l'utilisateur lira dans le popup.

   ```sh
   python3 <skill>/scripts/annotations.py reply docs/guide.md <id> --done --text "Précisé : le renard roux, avec sa source en note."
   ```

   Une tâche ambiguë, impossible ou refusée reçoit une réponse qui pose la question ou explique, sans `--done` : elle reste à traiter.

Le script écrit au format du Module, avec ses dates et ses clés inconnues conservées : il est la seule façon de modifier `.annotations.json`. La note, l'`id` et les dates de l'utilisateur restent tels quels, et une annotation n'est jamais supprimée. Le traitement est fini quand `list` ne montre plus que des tâches dont la dernière réponse est une question de l'agent.

Pour le format du fichier, le fonctionnement de l'ancrage et les cas particuliers (annotation orpheline, tâche sans modification, consigne refusée), lire la [référence des annotations](references/annotations.md).

## Directives de mise en forme

Le Module ajoute à Markdown une présentation que Markdown ne sait pas exprimer. Il la lit dans des **directives** : des commentaires HTML écrits juste avant un bloc. GitHub et les éditeurs ne les affichent pas : hors du Module, le document reste propre et perd seulement sa mise en forme.

Lire le [catalogue des directives](references/directives.md) avant d'en écrire ou d'en corriger une : il donne chaque nom et ses valeurs admises.

- **Forme** : `<!-- famille-propriété: valeur -->`, ou `<!-- nom -->` pour un drapeau sans valeur. Une seule directive par commentaire, un commentaire par ligne ; pour deux propriétés, deux lignes :

  ````md
  <!-- code-width: 1/2 -->
  <!-- code-align: center -->
  ```js
  console.log("Hello");
  ```
  ````

- **Place** : sur les lignes juste avant le bloc visé ; une ligne vide entre elles et le bloc est tolérée. La directive vaut pour ce seul bloc : chaque bloc à mettre en forme porte les siennes.
- **Bloc visé** : une directive `image-*` précède un paragraphe contenant l'image, `code-*` un bloc de code ou un diagramme, `mermaid-*` un diagramme ```` ```mermaid ````, `table-*` un tableau, `quote-*` une citation `>`.
- **Conteneurs** : les colonnes (`<!-- layout-columns -->` … `<!-- /layout-columns -->`) et les cartes (`<!-- card: Titre | style: … | color: … -->` … `<!-- /card -->`) encadrent des blocs, au premier niveau du document ; leurs options se combinent par `|` dans leur seul commentaire d'ouverture.
- **Dans une citation**, la directive porte aussi le préfixe `> ` et vise un bloc de la citation.
- **Échec silencieux** : le Module ignore sans message une valeur hors catalogue, une directive séparée de son bloc par un autre bloc, ou un nom mal orthographié. Une directive est juste quand son nom et sa valeur figurent tels quels dans le catalogue.

Une directive écrite dans un bloc de code reste du texte : c'est ainsi qu'on en montre un exemple.

## Chevrons dans le texte

Une balise ouvrante isolée dont le nom n'est pas un élément HTML et qui n'est fermée nulle part dans le document (`<add-footnote>`, `<T>`) s'affiche comme un **Tag marker**, une pastille jaune : l'ancienne façon de laisser une consigne, remplacée par les annotations. Écrire en code inline tout chevron destiné au lecteur (`` `List<T>` ``). Les Tag markers déjà présents restent en place, sauf demande de les traiter.

## Vérifier

Après chaque modification d'un document, lancer le vérificateur sur les documents touchés :

```sh
python3 <skill>/scripts/check_directives.py docs/guide.md docs/archi.md
```

Il signale chaque directive que le Module ignorerait, les colonnes et les cartes non fermées, le HTML brut écarté par le rendu et les chevrons qui deviendront des Tag markers. Le document est fini quand il ne rapporte aucune erreur et que chaque avertissement ou info est corrigé ou voulu. Sans Python, relire chaque directive écrite contre le catalogue.
