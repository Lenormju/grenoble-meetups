# Newsletter LinkedIn

Préparer la newsletter LinkedIn pour les meetups de Grenoble, au choix **mensuelle** ou **hebdomadaire** : sanity check du contenu, texte du post, carousel, texte Slack.

---

## 1. Quelle plage ?

Deux modes ; **tout le reste du skill est identique, seule la plage change.**

| Mode | Plage | Par défaut |
|---|---|---|
| Mensuel | Un mois `YYYY-MM` | Le mois **suivant** (publié en début de mois, préparé avant) |
| Hebdomadaire | Une semaine ISO `YYYY-Www`, du lundi au dimanche | La semaine **en cours** (publiée le lundi) |

L'utilisateur parle de « la semaine » / « hebdo » ou donne une semaine → mode hebdo. Sinon → mensuel.

Contenu du mois cible : `content/meetups/YYYY-MM/`. En mode hebdo, une semaine peut chevaucher
deux dossiers (`2026-W49` = 30 novembre → 6 décembre) : lire les deux, et ne garder que les
événements dont les dates touchent la plage (un multi-jours commencé avant la plage compte).

```bash
# numéro de semaine ISO d'aujourd'hui
date +%G-W%V
# fichiers de la semaine (adapter la date du lundi) — ne liste pas un multi-jours commencé avant
for i in 0 1 2 3 4 5 6; do ls content/meetups/*/$(date -d "2026-12-07 +$i day" +%F)-*.md 2>/dev/null; done
```

---

## 2. Sanity check

Lire tous les fichiers de la plage (le mois entier en mode mensuel ; les événements de la semaine en
mode hebdo, l'événement étant alors à quelques jours — une heure provisoire y est plus urgente).
Vérifier pour chaque événement **actif** (non `cancelled: true`) :

| Champ | Règle |
|---|---|
| `description` | Présente et non vide (jamais de placeholder générique partagé) |
| `description` | **Distincte** de celle des autres événements — voir ci-dessous |
| `links` | Au moins un lien — ou note explicite que c'est intentionnel |
| Chaque lien | A un `label` (sinon le site l'affiche mal) |
| `startTime` | Renseigné — absent, l'événement sort en « toute la journée » dans l'agenda |
| `startTime` | **`HH:MM` attendu.** Une valeur floue (`midi` / `après-midi` / `soir`) est *provisoire*, pas *renseignée* : la signaler comme « heure à confirmer » — voir ci-dessous |
| `title` | Se termine par un emoji |
| `location.address` | Présente si `location.name` est renseigné |
| Fichier | Nom = `YYYY-MM-DD-slug.md`, date cohérente avec le front matter |

Signaler également :
- **Les heures provisoires à confirmer.** Une valeur floue sur un événement *à venir* est une
  promesse en attente : quelqu'un a écrit `soir` parce que l'horaire n'était pas publié, avec
  l'intention de le corriger. Rien dans les données ne distingue cette promesse d'un `soir`
  définitif sur un événement passé — et ce skill tourne toujours sur une plage à venir (mois ou semaine), donc **toute
  valeur floue qu'il rencontre est provisoire par construction**. C'est aussi le moment le moins
  coûteux pour poser la question : on est déjà en contact avec les organisateurs pour le post.

  ```bash
  # heures encore provisoires sur le mois cible (adapter YYYY-MM)
  # en mode hebdo : même grep sur les fichiers de la semaine listés en section 1
  grep -rlE '^startTime: "(midi|après-midi|soir)"' content/meetups/YYYY-MM/
  ```

  À signaler, pas à corriger soi-même : si l'horaire réel n'est toujours pas annoncé, `soir` reste
  la bonne valeur — l'omettre produirait un événement « toute la journée », ce qui est pire.
- Les événements multi-jours sans `endDate`
- Les doublons potentiels (même titre, même date)
- Mode mensuel : le `_index.md` du mois (doit exister avec `title` et `date`)
- **Les `description` dupliquées**, y compris avec les mois passés — une même phrase sur plusieurs
  pages est un signal de contenu dupliqué, et c'est le champ qui devrait justement les distinguer
  dans les résultats de recherche. Les séries récurrentes (Human Talks, Game Dev, SICP…) sont les
  premières concernées : chaque occurrence mérite sa propre description (cf. skill `add-meetup`).
  ```bash
  grep -rh '^description:' content/meetups --include='*.md' | sort | uniq -c | awk '$1>1'
  ```

Présenter les résultats sous forme de tableau : OK / ⚠️ à vérifier / ❌ bloquant.

---

## 3. Texte du post LinkedIn

### Format par événement

```
📅 [jour] [DD] [à HH:MM | midi | soir] : [Titre sans emoji] [emoji]
[Une ligne de contexte si l'event le mérite — facultatif]
[URL principale]
```

Règles :
- **Ordre chronologique**, annulés exclus
- `à` entre le numéro de jour et une heure numérique (`mercredi 01 à 19h`)
- Pas de `à` avant `midi` / `soir` (`jeudi 02 midi`)
- Si un workshop se répète plusieurs fois dans la plage, lister chaque occurrence séparément (sans mentionner "2ème session" ou numérotation)
- URL = premier lien **non-LinkedIn** du front matter. Si le seul lien disponible est un post
  LinkedIn, le prendre quand même — en dernier recours c'est mieux que rien. Si l'événement n'a
  aucun lien, **omettre la ligne d'URL** : ne jamais se replier sur la page de l'événement sur
  grenoble-meetups.fr, la ligne de clôture du post y renvoie déjà
- Pas de `hashtag#`, juste `#grenoble_meetups`
- **Mentions : une ligne `@Prénom Nom` sous l'URL** (intervenants, organisateurs), plusieurs noms
  séparés par un espace sur la même ligne (`@Emmanuel Hugonnet @Horacio Gonzalez`). Omettre la
  ligne si aucun nom n'est connu.

  Pourquoi un `@` en texte brut : LinkedIn ne crée une vraie mention que lorsqu'on tape `@` dans
  son éditeur et qu'on choisit la personne dans la liste déroulante. Un nom collé reste du texte.
  Le marqueur sert donc de repère : après collage, effacer la dernière lettre du nom puis la
  retaper ouvre la liste, et on clique sur la bonne personne.

  Source des noms : deux champs optionnels `people: ["Prénom Nom", …]`.
  - dans `content/groups/<slug>/_index.md` : les personnes à mentionner pour **chaque** événement
    du groupe (organisateurs récurrents) ;
  - dans le front matter de l'événement : les personnes en plus pour cet événement (intervenant…).

  La ligne d'un événement = noms de ses groupes (dans l'ordre de `groups`), puis noms de
  l'événement, **sans doublon**. Les deux champs s'additionnent, rien n'est remplacé.

  Ne jamais inventer un nom. Si les deux champs sont vides mais que la `description` ou le corps
  nomment un intervenant, le **proposer** à l'utilisateur (« à ajouter dans `people` ? ») au
  lieu de le mettre silencieusement dans le post.
  ```bash
  # people d'un groupe
  grep -h '^people:' content/groups/<slug>/_index.md
  ```

### Structure du post

Identique en mode hebdo : seule la liste d'événements (la semaine) et l'intro changent.

```
[Intro contextuelle — ton décontracté, référence à la saison ou à l'actualité]

📅 ...
[URL]

📅 ...
...

Retrouvez tous les détails sur https://grenoble-meetups.fr

#grenoble_meetups
```

### Exemples d'intros

- Juillet : *"Juillet démarre, voici les meetups tech à Grenoble avant la trêve estivale 🌞"*
- Septembre : *"La rentrée approche, les meetups aussi 👇"*
- Janvier : *"Bonne année ! Voici les premiers meetups tech grenoblois de 2027 👇"*
- Hebdo : *"Cette semaine à Grenoble 👇"* — court, sans référence au mois ; varier selon la saison ou l'actualité

---

## 4. Carousel

Le visuel du post est un **carousel PDF** uploadé sur LinkedIn : une slide de vue d'ensemble de la plage (mois ou semaine), puis une slide par jour ayant des événements.

### Lancement

Il n'y a **rien à éditer** — tout est lu depuis `content/meetups/`. La plage est un argument (`--month` ou `--week`). Pour un mois :

```bash
cd calendar_generators
uv run --with playwright --with pyyaml --with img2pdf python3 gen_carousel.py --month 2026-10
```

Une semaine ISO au lieu d'un mois :

```bash
cd calendar_generators
uv run --with playwright --with pyyaml --with img2pdf python3 gen_carousel.py --week 2026-W50
```

Sorties dans `calendar_generators/2026-W50/` (`carousel_semaine_2026_W50_NN.png` et `.pdf`), gitignorées comme celles des mois.

Premier lancement sur une machine neuve, une seule fois (~115 Mo) :

```bash
uv run --with playwright python3 -m playwright install chromium
```

### Sorties

Dans `calendar_generators/YYYY-MM/` (un dossier par mois ou par semaine, créé au besoin), toutes gitignorées (ce sont des artefacts, régénérables en quelques secondes) :

- `carousel_<mois>_<année>_NN.png` — les slides
- `carousel_<mois>_<année>.pdf` — **c'est ce fichier qu'on uploade sur LinkedIn**

### Ce qu'il faut savoir

- **Relancer le script après toute modification du contenu de la plage.** Le carousel est un instantané ; un événement ajouté après coup n'y sera pas.
- Un événement **multi-jours** (`endDate`) s'étale sur toutes ses journées dans la grille de la slide 1, mais n'a **qu'une seule carte**, avec sa plage (`1 → 3 octobre`) dans la ligne meta — pas N slides quasi identiques.
- Un événement **sans `location`** affiche « Lieu annoncé prochainement » (constante `LOCATION_TBA`). Sans danger, puisqu'on ne génère un carousel que pour une plage à venir.
- **Mode hebdo** : la slide 1 est une liste des 7 jours (lundi → dimanche) au lieu de la grille du mois, puis une slide par jour ayant des événements. Un multi-jours commencé avant la semaine a sa carte au premier jour de la semaine, avec sa plage complète dans la ligne meta.
- Une semaine **sans événement** ne produit rien (message d'erreur) : c'est un signal pour sauter le post, pas un bug.
- Si une journée est trop chargée, le script s'arrête avec `overflows its slide` plutôt que de publier une slide tronquée.
- Le rendu passe par Chromium (Playwright), donc les emojis sont en couleur et le CSS est du vrai CSS — contrairement à l'image calendrier, qui passe par Pillow.

### Image calendrier (optionnelle)

`gen_calendar.py --month YYYY-MM` produit encore le PNG carré mono-image, même source de données. Il ne fait plus partie de la newsletter, mais reste utile pour un usage ponctuel. Notes techniques si tu y touches :

- Pillow seul ne rend pas les emojis → `pilmoji` obligatoire (via `uv run --with pilmoji`)
- `pilmoji` doit envelopper **tout** le rendu texte dans `with Pilmoji(img) as p:` ; les formes (rectangles) restent avec `draw`
- La mesure du texte pour le word-wrap utilise toujours `draw.textbbox()` (pas `pilmoji`) — c'est correct car les dimensions de texte sans emoji suffisent pour l'estimation
- `SHORT_LABELS` permet de raccourcir à la main un titre qui déborde de sa cellule
- L'erreur Pyright sur `Image.new('RGB', ..., "#ffffff")` est un faux positif — ignorer

---

## 5. Texte Slack

À générer **après** la publication du post LinkedIn : le texte cite son URL, qui doit d'abord être renseignée dans `linkedinPost` du `_index.md` du mois. Si `linkedinPost` est absent, le signaler et laisser la ligne en placeholder.

**Mode hebdo.** Le texte est identique, avec deux différences :

- l'en-tête devient `Meetups de Grenoble de la semaine du [D] au [D] [mois] :` (ex. `semaine du 7 au 13 décembre` ; à cheval sur deux mois : `du 30 novembre au 6 décembre`) ;
- une semaine n'a pas de `_index.md` où stocker l'URL du post : **l'utilisateur la fournit au moment de générer le texte**. Sans URL, laisser la ligne `post LinkedIn :` en placeholder et le signaler, comme pour un `linkedinPost` absent.

### Template

```
Meetups de Grenoble du mois de [Mois] :

site https://grenoble-meetups.fr/
post LinkedIn : [URL de linkedinPost]
sinon voici la liste complète (à date) :
[jour] [DD] [à HH:MM | midi | soir] : [Titre sans emoji] [:code_slack:]
[jour] [DD] ...
```

Règles :
- Mois **capitalisé et sans l'année** (`Juillet`, `Septembre`)
- `site` sans deux-points ; `post LinkedIn :` avec deux-points entourés d'espaces
- Une ligne par événement, **aucune ligne vide entre les événements** (bloc compact)
- **Ordre chronologique, y compris à l'intérieur d'une même journée** (`jeudi 09 à 12h` avant `jeudi 09 à 19h`)
- Mêmes règles de date/heure que le post LinkedIn : `à 19h`, `à 18h30`, pas de `à` avant `midi` / `soir`
- Titre **complet** (pas la version courte du calendrier), sans son emoji, suivi du **code court Slack** de cet emoji
- Ni URL par événement, ni ligne de contexte, ni hashtag — contrairement au post LinkedIn

### Conversion des emojis en codes Slack

| Emoji | Code Slack |
|---|---|
| 🤖 | `:robot_face:` |
| 🎤 | `:microphone:` |
| 🎮 | `:video_game:` |
| 🛡️ | `:shield:` |
| 💬 | `:speech_balloon:` |
| 📖 | `:book:` |
| 🐟 | `:fish:` |
| 🌍 | `:earth_africa:` |
| 🔧 | `:wrench:` |
| 📱 | `:iphone:` |
| 🧪 | `:test_tube:` |
| 🍽️ | `:knife_fork_plate:` |
| 🧍 | `:standing_person:` |

Attention aux pièges : `:robot_face:` (pas `:robot:`), `:iphone:` pour 📱, `:knife_fork_plate:` pour 🍽️. Pour un emoji absent de cette table, vérifier son nom Slack sur emojipedia plutôt que de le deviner — un code invalide s'affiche en texte brut dans Slack.
