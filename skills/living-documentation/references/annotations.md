# Annotations : format, ancrage et cas particuliers

Ce qu'il faut savoir pour traiter une annotation au-delà des étapes de `SKILL.md`.

## Le fichier

Toutes les annotations d'un projet sont dans `.annotations.json`, à la racine du dossier de projet, celui que l'utilisateur a choisi dans le Module. Ce dossier n'a pas toujours de `.living-doc.json` (le Module ne le crée qu'avec les réglages du projet), et un dépôt peut porter un `.living-doc.json` plus haut : seul compte le `.annotations.json` le plus proche du document, ou le dossier donné par `--root`. Chaque document a une liste, rangée sous son chemin relatif sans `.md` :

```json
{
  "guide/intro": [
    {
      "id": "8f0c…",
      "selectedText": "brown fox",
      "contextBefore": "Intro The quick",
      "contextAfter": "jumps over the lazy dog. A s",
      "note": "Quel renard ? Être précis.",
      "createdAt": "2026-03-05T12:00:00.000Z",
      "replies": [
        { "author": "agent", "text": "Précisé : le renard roux.", "createdAt": "2026-03-06T09:00:00.000Z" },
        { "author": "user", "text": "Plus court, s'il te plaît.", "createdAt": "2026-03-07T09:00:00.000Z" }
      ],
      "status": "todo"
    }
  ]
}
```

| Clé | Qui l'écrit | Sens |
| --- | --- | --- |
| `id`, `createdAt` | le Module | Identité de l'annotation ; ne changent jamais. |
| `note`, `updated` | l'utilisateur | La consigne, et la date de sa dernière modification. L'agent n'y touche pas. |
| `selectedText`, `contextBefore`, `contextAfter` | le Module, l'agent au ré-ancrage | Le passage annoté et jusqu'à 30 caractères avant et après. |
| `status` | l'utilisateur, l'agent | `todo` ou `done` ; absent, ou toute autre valeur, veut dire `todo`. |
| `replies` | l'utilisateur, l'agent | Le fil sous la note, dans l'ordre d'écriture. On y ajoute, on n'y retire rien. `author` vaut `agent` ou `user` : un rôle, jamais un nom. |

Le Module colore une annotation `done` en vert, une annotation `todo` en jaune, et affiche le fil dans son popup. Il relit le fichier dès qu'il change sur disque : ce qu'écrit l'agent apparaît sans rechargement. Le fichier peut contenir d'autres clés, venues de l'application d'origine : le script les garde à leur place.

## Lire le fil

La note est la consigne de départ ; les réponses la précisent. Une annotation rouverte après une réponse de l'agent porte en général, en dernière réponse `user`, ce qui manquait : c'est elle qui dit le travail à faire maintenant.

## L'ancrage

Le Module retrouve le passage dans le **texte affiché** par la vue de lecture, pas dans le Markdown : sans `**`, sans URL de lien, sans commentaire, sans le contenu des diagrammes Mermaid, une cellule de tableau après l'autre, un Tag marker réduit à son nom. Il cherche le passage entouré de ses deux contextes, mot à mot, les blancs étant libres :

- trouvé avec ses contextes : l'annotation est **placée** ;
- sinon, passage présent une seule fois : placée, avec la mention **contexte modifié** (bouton orange) ;
- sinon : **orpheline** (bouton rouge ⚠), jamais rattachée au hasard.

Réécrire le passage annoté rend l'annotation orpheline ; modifier seulement le texte voisin la marque « contexte modifié ». Après une réécriture, `reanchor` donne à l'annotation le nouveau passage et ses 30 caractères de contexte. Le passage s'écrit tel qu'il s'affiche, sans syntaxe Markdown, en quelques mots présents une seule fois dans le document (« le renard roux », pas « **le renard** roux »).

Le script reconstruit le texte affiché à partir du Markdown. Cette reconstruction est approchée sur trois points : la section des notes de bas de page (le Module l'affiche en fin de document, sous un titre), les blocs `:::compare` (le Module montre la source et le rendu) et les tableaux Kanban. Ancrer un passage hors de ces zones ; le placement annoncé par `list` y reste une estimation.

## Cas particuliers

- **Annotation orpheline à traiter** : la note, `selectedText` et les deux contextes disent encore de quoi il s'agit. Retrouver l'endroit voulu, faire le travail, puis `reanchor` sur le passage concerné. Si l'endroit n'existe plus (section supprimée), répondre en le disant et laisser la tâche à faire.
- **Tâche sans modification du document** (une question, une vérification) : la réponse porte le résultat, puis `--done`.
- **Tâche qui touche plusieurs documents** : faire le travail partout, répondre sur l'annotation, en nommant les autres documents modifiés.
- **Consigne refusée** (contraire au projet, risquée, hors de portée) : répondre en expliquant, sans `--done`.
- **Plusieurs annotations sur un même passage** : les traiter ensemble, puis répondre à chacune.
- **`.annotations.json` invalide** : le script refuse d'écrire. Le signaler à l'utilisateur plutôt que réparer le fichier à la main : ses annotations sont dedans.
