# Catalogue des directives

Toutes les directives que la vue de lecture du Module applique, avec leurs valeurs admises. Une valeur absente de ces listes est ignorée sans erreur. Les valeurs s'écrivent en minuscules, exactement comme ici. Dans chaque famille, l'ordre des lignes est celui qu'écrivent les formulaires du Module : le respecter permet à l'utilisateur de rouvrir le bloc dans son formulaire.

## Images

Avant un paragraphe qui contient l'image.

| Directive | Valeurs |
| --- | --- |
| `image-width` | `full`, `3/4`, `2/3`, `1/2`, `1/3`, `1/4` |
| `image-align` | `left`, `center`, `right` |

```md
<!-- image-width: 1/2 -->
<!-- image-align: center -->
![Schéma du flux](images/flux.png)
```

Les largeurs sont des fractions de la colonne de texte : `50%` ou `300px` sont ignorés.

## Blocs de code et diagrammes Mermaid

Avant la clôture ouvrante du bloc. Mêmes valeurs que les images.

| Directive | Valeurs |
| --- | --- |
| `code-width` | `full`, `3/4`, `2/3`, `1/2`, `1/3`, `1/4` |
| `code-align` | `left`, `center`, `right` |

````md
<!-- code-width: 1/2 -->
<!-- code-align: center -->
```js
const a = "Hello";
```
````

Un bloc ```` ```mermaid ```` est dessiné en diagramme. Le formulaire du Module écrit pour lui `mermaid-width` et `mermaid-align`, mêmes valeurs ; `code-width` et `code-align` le dimensionnent aussi. Devant un autre bloc de code, `mermaid-*` est ignorée.

| Directive | Valeurs |
| --- | --- |
| `mermaid-width` | `full`, `3/4`, `2/3`, `1/2`, `1/3`, `1/4` |
| `mermaid-align` | `left`, `center`, `right` |

````md
<!-- mermaid-width: 1/2 -->
<!-- mermaid-align: center -->
```mermaid
graph TD
  A --> B
```
````

## Tableaux

Avant le tableau. Chaque propriété sur sa ligne, seulement quand elle est voulue.

| Directive | Valeurs | Effet |
| --- | --- | --- |
| `table-style` | `compact`, `intermediate` | Densité ; sans directive, densité par défaut. |
| `table-fill` | `striped`, `full`, `header` | Lignes alternées, fond plein, ou ligne d'en-tête seule colorée. |
| `table-border` | `bordered`, `soft-bordered`, `borderless` | Bordures, bordures adoucies, aucune. |
| `table-rounded` | (aucune : drapeau) | Cadre extérieur arrondi, avec ou sans bordures. |
| `table-color` | `info`, `success`, `warning`, `danger`, `note` | Teinte du tableau. |
| `table-checkboxes` | (aucune : drapeau) | Une case à cocher par ligne, tirée de la première colonne. |

```md
<!-- table-style: compact -->
<!-- table-fill: striped -->
<!-- table-border: soft-bordered -->
<!-- table-rounded -->
<!-- table-color: info -->
| Étape | Durée |
| --- | --- |
| Build | 2 min |
```

Avec `table-checkboxes`, la première colonne porte les cases : en-tête vide, puis `[ ]` ou `[x]` dans chaque ligne. Le lecteur coche et décoche en cliquant, ce qui réécrit la cellule ; une ligne cochée est hachurée et estompée. Une première cellule vide vaut une case décochée ; tout autre texte s'affiche tel quel, sans case. Pour cocher une ligne, écrire `[x]` dans sa première cellule ; ne pas déplacer la colonne.

```md
<!-- table-checkboxes -->
|     | Tâche | Qui   |
| --- | ----- | ----- |
| [x] | Spec  | Alice |
| [ ] | Tests | Bob   |
```

Les anciens documents écrivent `table-style: striped`, `full`, `bordered`, `soft-bordered` ou `borderless` : toujours lus (`full` ajoute alors l'arrondi). Pour un nouveau tableau, écrire `table-fill` ou `table-border`.

## Encadrés (callouts)

Avant une citation `>` : la citation devient un encadré dès qu'une de ces directives est présente.

| Directive | Valeurs |
| --- | --- |
| `quote-type` | `neutral` (gris), `info`, `success`, `warning`, `error` ; alias `note` (info), `tip` (success), `caution` (warning), `danger` (error) |
| `quote-title` | texte libre sur une ligne ; affiché en en-tête |
| `quote-icon` | (aucune : drapeau) ; icône du type, dans l'en-tête s'il y a un titre, sinon en début de texte |
| `quote-rounded` | (aucune : drapeau) ; cadre fin arrondi, dans la teinte du type, à la place de la bande de gauche |

```md
<!-- quote-type: warning -->
<!-- quote-title: Avant de migrer -->
<!-- quote-icon -->
> Sauvegarder la base : la migration n'est pas réversible.
```

Un encadré gris au cadre arrondi, par exemple pour des notes de présentation :

```md
<!-- quote-type: neutral -->
<!-- quote-title: Explications pour le présentateur -->
<!-- quote-rounded -->
> Le message clé de la slide.
```

## Colonnes

Avec les cartes, l'un des deux cas où des commentaires en encadrent d'autres. Au premier niveau du document uniquement (pas dans une citation, une liste ou un `:::compare`). Chaque `<!-- col -->` ouvre une colonne ; une colonne peut contenir plusieurs blocs et leurs directives.

```md
<!-- layout-columns: 2/1 | vertical-align: top | gap: lg -->

<!-- col -->

Texte principal, sur deux tiers de la largeur.

<!-- col -->

<!-- image-width: full -->
![Capture](images/capture.png)

<!-- /layout-columns -->
```

Options de l'ouverture, séparées par `|`, toutes facultatives :

| Option | Valeurs |
| --- | --- |
| ratio (en premier, sans nom) | fractions `2/1`, `1/2/1`… une par colonne ; ou un nombre seul, le nombre de colonnes égales |
| `vertical-align` | `top`, `center` (défaut), `bottom`, `stretch` |
| `horizontal-align` | `left` (défaut), `center`, `right`, `stretch` |
| `gap` | `sm`, `md` (défaut), `lg` |
| `border` | `soft`, `normal` ; sans elle, pas de cadre (défaut) |
| `rounded` (sans valeur) | arrondit les coins du cadre ; n'a d'effet qu'avec `border` |

`horizontal-align` place tout le contenu des colonnes, pas seulement le texte : avec `center` ou `right`, le texte et les images se déplacent, et les autres blocs (encadré, carte, tableau, diagramme) se réduisent à leur contenu pour se déplacer aussi ; un bloc qui a sa propre largeur ou son propre alignement les garde. `stretch` élargit blocs et images à toute la colonne. `border` encadre chaque colonne d'un trait gris, plus clair avec `soft`, et lui donne une marge intérieure. L'ancienne option `text-align` est encore lue (`left`, `center`, `right`) mais ne s'écrit plus.

Sans `<!-- /layout-columns -->`, les blocs s'affichent l'un sous l'autre. Un ratio dont le nombre de parts diffère du nombre de colonnes donne des colonnes égales. Le formulaire propose de 2 à 4 colonnes ; jusqu'à 6 s'affichent.

## Cartes

Un cadre autour de Markdown libre, avec un titre, un style, un fond, une largeur et un alignement. Comme les colonnes, au premier niveau du document uniquement (pas dans une citation, une liste ou un `:::compare`) ; une carte peut contenir tous les blocs, leurs directives et même des colonnes, et se placer dans une colonne. Les cartes s'imbriquent : chaque `<!-- card … -->` est fermé par son propre `<!-- /card -->`.

```md
<!-- card: Recette du build | style: bristol | color: sky | width: 1/2 | align: right -->

1. `npm install`
2. `npm run build`

<!-- /card -->
```

L'ouverture s'écrit `card`, puis `:` et le titre s'il y en a un, puis les options séparées par `|`, toutes facultatives, dans cet ordre :

| Option | Valeurs |
| --- | --- |
| titre (en premier, après `card:`) | texte libre sur une ligne, sans `\|` ni `--` ; deux-points admis |
| `style` | `plain` (défaut : un cadre sobre avec bandeau de titre), `bristol` (fiche bristol : papier crème à petits carreaux, trous perforés en haut, titre rouge souligné d'un filet), `deck` (carte à jouer) |
| `color` | le fond : `white`, `cream`, `lemon`, `peach`, `rose`, `lavender`, `sky`, `mint`, `sage`, `slate`, `navy`, `forest` (les deux derniers foncés) ; sans `color`, celui du style. Les couleurs du texte et du titre suivent le fond : ne pas en écrire d'autres |
| `width` | `full` (défaut), `3/4`, `2/3`, `1/2`, `1/3`, `1/4`, comme les images |
| `align` | `left` (défaut), `center`, `right` |

Sans titre : `<!-- card -->` ou `<!-- card | style: deck -->`. N'écrire que les options qui diffèrent du défaut. Une carte plus étroite que la page reste seule sur sa ligne : le texte ne l'entoure pas ; pour deux cartes côte à côte, les mettre dans des colonnes. Le titre n'entre ni dans la table des matières ni dans les sections : pour un titre de section, écrire un `##` hors de la carte. Sans `<!-- /card -->`, les blocs s'affichent sans cadre.

## Avant / après (`:::compare`)

Montre une source Markdown à côté de son rendu. Les deux lignes `:::compare` et `:::` commencent en colonne 0 ; le contenu est rendu à part, ses directives s'y appliquent, celles d'avant le bloc ne le traversent pas.

```md
:::compare
<!-- quote-type: tip -->
> Un encadré, vu en source et en rendu.
:::
```

## HTML reconnu

Le rendu écarte tout HTML brut, sauf ces formes, celles qu'écrivent les formulaires du Module :

| Forme | Markdown |
| --- | --- |
| Section repliable | `<details>` puis `<summary>Titre</summary>`, une ligne vide, le contenu Markdown, une ligne vide, `</details>` |
| Section colorée | `<div style="background:#eff6ff;border-left:4px solid #3b82f6;color:#1e3a5f;padding:1rem 1.25rem;border-radius:0.375rem;margin:1rem 0;">`, une ligne vide, le contenu, une ligne vide, `</div>` |
| Texte coloré | `<span style="color:#3b82f6;">texte</span>` |
| Lien externe | `<a href="https://…" target="_blank">texte</a>` |
| Saut de ligne | `<br>` (ou `<br/>`, `<br />`), sans attribut : la seule façon de passer à la ligne dans une cellule de tableau, dont chaque ligne tient sur une ligne du fichier |

Une section colorée exige `border-left` ; seules ses trois couleurs (fond, bordure, texte) sont conservées. Teintes du Module (fond, bordure, texte) :

| Teinte | Fond | Bordure | Texte |
| --- | --- | --- | --- |
| info | `#eff6ff` | `#3b82f6` | `#1e3a5f` |
| success | `#f0fdf4` | `#22c55e` | `#14532d` |
| warning | `#fffbeb` | `#f59e0b` | `#451a03` |
| danger | `#fef2f2` | `#ef4444` | `#450a0a` |
| note | `#f5f3ff` | `#8b5cf6` | `#2e1065` |
| neutral | `#f9fafb` | `#6b7280` | `#111827` |

Pour une simple mise en valeur, préférer un encadré (`quote-type`) : il reste une citation lisible partout ailleurs.
