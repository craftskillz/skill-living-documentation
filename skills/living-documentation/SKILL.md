---
name: living-documentation
description: Écrire des documents Markdown pour Living Documentation (module Tessello) et leurs marqueurs de mise en forme, les directives en commentaires HTML (`<!-- image-width -->`, colonnes, encadrés, tableaux stylés). Utiliser pour rédiger ou modifier un document d'un dossier contenant `.living-doc.json` ou `liv-doc-main.md`, ou pour régler la largeur, l'alignement ou le style d'un bloc d'un tel document.
---

# Living Documentation

Un projet Living Documentation est un dossier de documents Markdown, lus et édités par l'utilisateur dans le module Tessello, et par les agents directement sur disque. On le reconnaît à `.living-doc.json` à sa racine et à un `liv-doc-main.md` dans chaque dossier : ce fichier réservé donne l'ordre des entrées du dossier, ce n'est pas un document à rédiger.

Le Module ajoute à Markdown une présentation que Markdown ne sait pas exprimer. Il la lit dans des **directives** : des commentaires HTML écrits juste avant un bloc. GitHub et les éditeurs ne les affichent pas : hors du Module, le document reste propre et perd seulement sa mise en forme.

## Écrire une directive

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
- **Bloc visé** : une directive `image-*` précède un paragraphe contenant l'image, `code-*` un bloc de code, `table-*` un tableau, `quote-*` une citation `>`.
- **Dans une citation**, la directive porte aussi le préfixe `> ` et vise un bloc de la citation.
- **Échec silencieux** : le Module ignore sans message une valeur hors catalogue, une directive séparée de son bloc par un autre bloc, ou un nom mal orthographié. Une directive est juste quand son nom et sa valeur figurent tels quels dans le catalogue.

Une directive écrite dans un bloc de code reste du texte : c'est ainsi qu'on en montre un exemple.

## Chevrons dans le texte

Une balise ouvrante isolée dont le nom n'est pas un élément HTML et qui n'est fermée nulle part dans le document (`<add-footnote>`, `<T>`) s'affiche comme un **Tag marker** : une pastille jaune, consigne laissée par l'utilisateur à un LLM. Écrire en code inline tout chevron destiné au lecteur (`` `List<T>` ``). Les Tag markers déjà présents sont des consignes de l'utilisateur : les laisser en place, sauf demande de les traiter.

## Vérifier

Après chaque modification, lancer le vérificateur de cette skill sur les documents touchés :

```sh
python3 <dossier de cette skill>/scripts/check_directives.py docs/guide.md docs/archi.md
```

Il signale chaque directive que le Module ignorerait, les colonnes non fermées, le HTML brut écarté par le rendu et les chevrons qui deviendront des Tag markers. Le travail est fini quand il ne rapporte aucune erreur et que chaque avertissement ou info est corrigé ou voulu. Sans Python, relire chaque directive écrite contre le catalogue.
