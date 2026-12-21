# Référence d'ion-repo

> **kiln s'appelle désormais ion-repo** (31 octobre 2026), l'outil des repos de la famille Ion : la commande est `ion-repo`, tapée `ion repo …` ; l'outil uv `ion-repo`, installé depuis GitHub (ni PyPI, ni Homebrew) ; le plugin Claude Code `repo` (skills `/repo:merge`…) dans le catalogue `ion-repo`. La commande `kiln` n'existe plus depuis v0.4.13 ; le dernier `kiln-cli` (v0.4.11) fait passer un testeur en retard à `ion-repo` à son premier lancement. `ion repo update` déplace les anciens noms d'un projet : règles dans `.claude/rules/ion-repo/`, skills `/repo:…`, `[REPORT-TO-ION-REPO]`, variables `ION_REPO_…` (`KILN_…` encore lues), plugins `repo@ion-repo`, dérogations dans `waivers.toml` (`git mv` de `kiln-waivers.toml`, encore lu tant qu'il est seul ; les deux présents, `charter` échoue) ; `ion repo install --machine` passe le catalogue kiln de la machine à `ion-repo`.

Tout ce qu'ion-repo offre, à la version qu'il est : chaque commande et chaque option, chaque
réglage, les workflows réutilisables, les plugins Claude Code, le moteur de charte et la façon
dont ion-repo sort ses versions. Le [README](../README.fr.md) montre à quoi sert ion-repo ; cette page
est celle où l'on cherche. `tests/test_docs.py` échoue quand une commande, une option, un
réglage, un plugin, une skill, un hook ou un workflow y manque.

*[English](reference.md) · Français*

## Un projet généré

Un projet généré contient :

- la stack choisie, conseillée selon le type de projet (voir ci-dessous) ;
- les consignes d'ion-repo pour Claude dans `.claude/rules/ion-repo/` : celles du projet et de la
  charte toujours chargées, celles de chaque stack seulement quand Claude touche ses fichiers ;
  les règles contrôlables sont décrites dans `charter.toml` et vérifiées par la commande
  `charter`. Le `CLAUDE.md` racine appartient au projet ;
- un `.claude/` rangé partout de la même façon : `settings.json`, `skills/`, `rules/`, `hooks/`
  (leurs scripts) et `plans/` (les plans du mode plan, `plansDirectory`) commités ;
  `settings.local.json`, `worktrees/`, `memory/` et `sessions/` propres à chaque machine,
  ignorés par git ;
- l'outillage partagé : `.claude/` (plugins et variables `KILN_*`), `.vscode/`, `.editorconfig`,
  `.gitattributes`, `.gitignore`, modèle de PR, `CODEOWNERS`, pre-commit (ruff, ESLint, charte,
  refus de commiter sur `main` et `develop`) ;
- des tests rapides et stricts : le pytest d'un backend Django tourne dans un ordre aléatoire
  (pytest-randomly : la graine est affichée, `--randomly-seed=N` la rejoue), sous un délai de 60 s,
  avec `--strict-markers` et une base de test construite depuis les modèles (`--nomigrations` ; la CI
  applique les migrations à une base vide, un test de migration tourne avec `--migrations`). Les
  marqueurs déclarés : `quarantine` (test instable connu, rejoué deux fois, listé par `-rR`) et
  `money` (jamais rejoué, même en quarantaine). Ses migrations sont rendues en PostgreSQL sans base
  et contrôlées par squawk (`charter migrations`, crochet pre-commit `migrations-squawk` sur les
  migrations changées ; les règles écartées sont dans `.squawk.toml`, généré une fois puis propre au
  projet). Un front Nuxt a Vitest, un seul `vitest.config.ts` et deux projets, `unit` (Node) et
  `nuxt` (`*.nuxt.spec.ts`) ; les tests Vitest de chaque front sont mélangés
  (`--sequence.seed=N` rejoue un ordre) ;
- la CI (`.github/workflows/ci.yml`), qui appelle les workflows réutilisables d'ion-repo, épinglés au SHA du
  commit de la version (son tag en commentaire), avec un jeton qui ne fait que lire le dépôt : sur GitHub à chaque
  push pour un dépôt public (gratuit et illimité), sur le poste par `ion repo ci` pour un dépôt privé
  (`ci_runner: local` : aucune minute GitHub, dont le plan gratuit ne donne que 2 000 par mois) ;
  `ion repo update` choisit d'après la visibilité du dépôt, `ion repo set ci_runner=github` ou `local` change ;
- le suivi du travail, d'office : `docs/backlog/` (un fichier par ticket dans `tickets/`, sa priorité en
  champ ; un fichier par version prévue dans `releases/`, chaque ligne de ticket finie par la commande
  qui ouvre sa session ; `README.md` l'index avec le prochain identifiant libre ; `how-to.md` le format ;
  `done.md` (le mois en cours) et `done/AAAA-MM.md` (les mois passés), `rejected.md`, `urgent.md` ; en anglais, skill `repo:backlog`), que la status line de
  Claude Code compte ; `ion repo update` y éclate un ancien `backlog.md` unique, sans perdre une ligne ;
- les réglages de la status line propres au repo (`statusline_ci`, `prod_health_url`), posés en
  `git config statusline.*` par `ion repo install`, `ion repo new` et `ion repo set` ;
- d'office (`--no-github` pour s'en passer) : le dépôt GitHub privé, avec `main` verrouillée (seul le commit initial)
  et `develop` protégée (ni suppression ni réécriture), et les correctifs de sécurité Dependabot ;
- un repo qui passe le standard d'ion-repo : `ion repo score` donne 100 à un projet neuf (une fois ses
  dépendances verrouillées par `ion repo new` ; un front sans backend n'a pas encore de test).
  Dependabot pour chaque écosystème, chaque semaine, après 7 jours de quarantaine ;
- en option : les conteneurs podman, sur Debian 13, épinglés par empreinte, en lecture seule,
  sans aucune capacité, avec leurs sondes de santé.

Les plugins Claude Code vivent dans [`plugins/`](../plugins/), catalogue `ion-repo`
([`.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json)) :

- `repo` (kiln avant la famille Ion), pour tous les projets, installé au niveau utilisateur : skills `worktree` (crée et prépare le worktree via `ion repo worktree`, caches mypy et ruff du tronc principal copiés si le verrou et la config sont identiques), `merge`
  (fusion dans `develop`, le code dupliqué neuf de la branche jugé d'abord (`ion repo clones`) ; dans un repo qui fournit un plugin Claude Code, le plugin installé mis à jour
  après le push, dans les seules portées où il l'est, et Claude Code à redémarrer), `release` (release/vX.Y.Z, contrôle complet, annonce, main tagué,
  déploiement), `cleanup` (ménage des worktrees), `review` (commits et diff d'une branche relus
  et rangés avant la fusion, dépôt entier avant une version), `backlog`, `update` (l'outil ion-repo
  et ses plugins, puis le repo ouvert), `adopt` (`ion repo adopt` dans un repo existant, passif de la
  charte trié avec l'utilisateur), `resize` (un repo monté ou descendu d'une taille d'ion-repo, ce que la nouvelle taille apporte ou retire montré avant la fusion), `modernize` (les écarts de `ion repo score --roadmap` comblés un à un, tests d'abord, chacun prouvé par `ion repo score --rule`), `tidy` (la structure et les noms d'un dépôt entier refaits, back, front ou tout, sans changer le comportement : inventaire, plan approuvé par toi, un commit par groupe de déplacements, ce qui se voit de l'extérieur laissé tel quel sauf accord), `dedupe` (les doublons d'un dépôt entier fusionnés, d'apparence, de comportement et de logique : inventaire avec `ion repo clones --all`, plan approuvé par toi qui dit ce qui changera à l'écran, un commit par groupe), `split` (les fichiers et fonctions au-delà des tailles maximales découpés par responsabilité, sans changer le comportement, sur un plan approuvé par toi), `safeguard`, `prune`, `tighten` et `document` (les quatre autres passes d'un refactor de dépôt entier, dans l'ordre safeguard, prune, dedupe, split, tidy, tighten, document, aucune ne changeant le comportement, chacune sur un plan approuvé par toi : `safeguard` fige par des tests ce que fait le code aujourd'hui sur les parcours principaux, `prune` retire le code mort, fichiers, exports, dépendances et routes inutilisés, les scripts d'abord avec `ion repo fix --rule DEAD-CODE` et `UNUSED-DEPENDENCIES`, `tighten` resserre lint, typage, gestion des erreurs et constantes au-delà des écarts du standard que `modernize` comble, `document` remet le README, la carte du repo et les commentaires à jour, prouvé par une installation depuis zéro ; aucune comparaison de captures d'écran), `report` (un défaut d'ion-repo remonté en issue ou en PR, avec l'accord de l'utilisateur), `contribution` (la PR d'un contributeur extérieur : code relu avant d'en rien lancer, tri, revue, fusion qui le crédite, rien publié sans accord), `upstream-pr` (le sens inverse : un ticket envoyé en PR au mainteneur du dépôt dont on a fait un fork, sur une branche à la structure du sien avec les seuls commits du sujet, un titre et un corps écrits pour un lecteur qui ne voit pas le fork et selon ses conventions, montrés d'abord, ouverte seulement sur ton accord), `good-first-issues` (un petit stock d'issues `good first issue` tiré du backlog et réservé aux contributeurs extérieurs, regarni à chaque fusion), `token` (le jeton d'un service collé une fois dans un dossier `.<service>/` ignoré par git, jamais affiché), `prompt` (un prompt propre, prêt à coller, pour une session Claude Code, un sous-agent, un prompt système ou un autre modèle : le but et sa raison, le contexte que la session détient, les contraintes, quand c'est fini, la forme attendue ; pour une session Claude Code, la commande entière `cd <repo> && claude --model sonnet --effort low --name "…" "…"`, prête à coller, l'effort choisi selon le travail (`high` seulement pour l'argent, la concurrence ou les données de prod) ; pour des tickets du backlog, la ligne qu'imprime `ion repo session`, plusieurs sessions groupées pour que deux ne touchent jamais les mêmes fichiers, comme toute commande qui ouvre une session pour l'utilisateur), `skill` (un skill du plugin d'un outil Ion écrit ou affûté, d'après le skill-creator d'Anthropic : par défaut un chemin léger, l'intention tirée de la conversation, le `SKILL.md` dans le plugin du bon métier, un cas de déclenchement non lancé, les docs, aucune session lancée ; seulement sur demande ou pour un skill qui rate, la boucle de test de `references/eval.md`, des cas de déclenchement et des quasi-ratés plus des cas de comportement à graders `llm` dans `plugins/<outil>/evals/`, lancés par l'utilisateur seul via `ion repo eval-skills` ou la même ligne `claude plugin eval` verrouillée, le rapport lu échec par échec, la description réécrite jusqu'à ce que les cas passent), `detail` (le détail du dernier compte rendu, ou d'une ligne de son « Fait » avec `/repo:detail 2`), `pause` (la place de la session gardée avant de la quitter : son nom, où elle s'est arrêtée, la prochaine étape, listée au-dessus du premier message de la session suivante, dans n'importe quel repo, avec `claude --resume <id>`, jusqu'à sa reprise ou la suppression de sa branche, par `session_start.py` via `paused.py`), `color` (une autre couleur pour ta barre dans le chat, choisie dans une palette, d'autres sur demande ou toute couleur nommée, écrite en thème personnalisé de Claude Code ; et pour la barre grise de ce qui vient d'ailleurs, dans `~/.claude/chat-colors.json`, le thème n'ayant pas de clé à elle ; et vos messages à droite, comme une messagerie, par `"person_side": "right"` dans le même fichier), `names` (les noms que le chat affiche au-dessus des messages, le tien, celui de ton Claude et ceux de ce qui vient d'ailleurs, par défaut ton nom git, `Claude` et le nom propre de chacun, écrits dans `~/.claude/chat-names.json`), `statusline` (un autre aspect pour la ligne d'état, son style et sa palette, `chat` et celles d'une seule teinte proposées d'abord, chacun prévisualisé avant d'être choisi, une palette proposée par ses quatre couleurs et ce que chacune veut dire plutôt que par son nom, réglés par `ion repo set`), `look` (les trois d'un coup, dans un seul formulaire où chacun est gardé par défaut ; proposé à l'ouverture de session, dans n'importe quel dossier, une fois, puis seulement quand il offre du nouveau, quelle que soit la réponse, « jamais » le coupant, par `session_start.py` via `look.py`) ; le style de sortie `debrief` (`output-styles/debrief.md`, affiché `repo:debrief`), le style des repos qu'ion-repo génère (`"outputStyle": "repo:debrief"` dans leur `.claude/settings.json`), proposé par `/output-style` partout ailleurs, jamais imposé : le message qui clôt un travail s'ouvre sur une phrase en gras qui dit le résultat, puis l'état git en quelques mots (fusionné, ou commité sur la branche, pas fusionné ; les étapes de routine seulement si elles sortent de l'ordinaire), puis, chaque fait dit une seule fois, **· Fait** (seulement ce qui ajoute à cette phrase : un écart à la demande, ce qui n'est pas fait ou n'a pas vraiment tourné), **! Critique** (seulement ce qui changerait la réponse de l'utilisateur, deux lignes courtes au plus), **› À faire** (la seule suite qu'un `ok` lance ; les longues vérifications, suites de tests complètes, `ion repo ci` et bout en bout, reviennent à `/repo:release` seul, jamais un À faire après une fusion) et **× Bloqué :** (seulement ce que Claude ne peut pas faire, sa commande dans un seul bloc `bash` ; le travail d'une session dans un autre repo donné comme la commande qui l'ouvre avec son prompt), une partie vide n'étant pas affichée, le mot `détail` fermant le compte rendu (`détail 2` pour une ligne de Fait), titres dans la langue de l'utilisateur, chaque ligne ouverte par son mot-clé, ni diff ni liste de fichiers ; Claude rédige librement quand le format ne suffit pas, souvent pour une longue sortie ; les skills qui résumaient chacune à sa façon (`merge`, `release`, `cleanup`, `review`, `update`, `adopt`, `/host:deploy` d'ion-host) y renvoient ; non imposé, il laisse en place le style que vous avez choisi : hors des repos générés votre `outputStyle` reste, et dans ces repos `/output-style` écrit votre choix dans `.claude/settings.local.json`, qui l'emporte sur celui du repo ; hooks garde de branche (`pre_bash.py`, qui réunit `branch_guard.py` et `rtk.py` en un seul processus et lit la config git une fois : il juge un commit dans le dossier où il s'exécute, après les `cd`, `pushd`, `git -C` ou changements de branche de la commande, y refuse l'ajout en bloc, `git add -A`, `--all` ou `.`, `git commit -a` ou `--all`, les fichiers étant à nommer, `git add -p` et `git add -u <chemin>` restant permis (`bulk_staging.py`, la commande découpée en sous-commandes hors des guillemets et des heredocs par `shell_parts.py`), et refuse aussi une ligne `Claude-Session:` dans un message de commit, et un `Co-Authored-By: Claude` sur un poste réglé `ai_trailers=never`), fichiers protégés (`protect_files.py`), contrôle du fichier
  modifié (`check_file.py`, qui laisse au commit les noms inutilisés ou non définis : entre deux éditions d'un même changement ils sont faux), une barre de couleur à gauche de chaque message du chat (`chat.tsx`, un mod Claude Code : bleu pour la personne, couleur de Claude pour Claude, chacun sous son nom (`/repo:names`) avec l'heure à droite, `HH:MM`, ou `2 nov. 21:11` un autre jour, heure du premier affichage du message car Claude Code ne donne pas aux mods l'heure des messages, si bien qu'une session reprise montre l'heure de reprise sur les anciens, gris avec son propre nom pour une autre session ou une tâche, nom que `/repo:names` et couleur que `/repo:color` changent, couleurs du thème que `/theme` change ; un compte rendu debrief dessiné pour être parcouru, le résultat sur un bandeau vert, le titre de chaque partie dans une pastille de sa couleur avec des puces assorties, le code en ligne à part ; vos messages à droite quand `person_side` vaut `right` dans `~/.claude/chat-colors.json`, barre à droite et chaque ligne poussée à droite, ceux de Claude et les gris restant à gauche), questions à l'ouverture de session (`session_start.py`, logo et nouveautés au premier message par `first_prompt.py`, une session lancée hors de tout repo, dans `~` ou `~/code`, qui donne à Claude les repos en dessous, Claude disant en une ligne, avec la commande qui relance là-bas, quand une tâche relève de l'un d'eux, car le `.claude/settings.json` d'un repo (ses plugins, permissions et variables) ne se charge que depuis le dossier de lancement, par `place.py`, une autre session encore ouverte et au travail sur le même repo depuis moins de dix minutes, worktrees compris, signalée à Claude au démarrage et à la reprise, en nommant celles qui partagent le même worktree pour que Claude ouvre le sien avant d'éditer, et sinon continue dans son propre worktree, ne demandant que s'il lui faut l'une de ces branches, par `others.py`, après une mise à jour, les règles ajoutées ou modifiées d'après les notes de version et le `since` de la grille dites une fois à Claude en trois lignes au plus, la note du repo en une ligne au-dessus de la première invite et dans la status line, gardée en cache et redemandée en arrière-plan passé un quart d'heure et après une édition, une fois par minute au plus et seulement dans un repo qu'ion-repo suit (`score_cache.py`), et CI rouge de la branche d'intégration signalée à Claude, une exécution que GitHub n'a jamais démarrée distinguée d'un échec du code ; l'ouverture n'attend pas GitHub : elle donne le verdict gardé d'une ouverture précédente, vieux d'une heure au plus, et le redemande dans un processus détaché pour la suivante, la première ouverture depuis un moment pouvant donc ne rien dire) : une seule question pour toutes les mises à jour en attente,
  « Tout mettre à jour » ou « Pas maintenant », faites dans l'ordre : l'outil ion-repo s'il est en
  retard (`/repo:update tool`, dans un repo ion-repo), les autres outils Ion en retard sur leur
  source, dans n'importe quel dossier (`ion outdated` d'`ion` : un outil installé depuis GitHub en
  retard sur son `develop`, un outil de PyPI sur sa dernière version, jamais un outil installé en
  `--editable` ; ion-repo parmi eux hors de ses repos) par `ion upgrade`, puis le repo
  (`/repo:update repo`, qui pose aussi leurs pièces), et un redémarrage de Claude Code ; un « non »
  repousse chacune de 5, 10, 30 puis 50 sessions, après quoi désinstaller ion-repo, délier le repo
  ou ne plus demander pour les outils est proposé (`ion_tools.py`) ; dans
  un repo à soi qui ne suit pas ion-repo, son adoption (« Oui », « Plus tard », « Jamais pour ce
  repo »), dès la 3e session, au plus une fois toutes les 10 sessions du poste. Toutes passent
  par `reminders.py` : une note de bienveillance du poste monte à chaque « oui » et baisse à
  chaque « non », et étire ou raccourcit tous les délais (doublés au plus méfiant, de moitié au
  plus enthousiaste) ; `git config ion-repo.update-check false` pour s'en passer, sorties de commandes condensées par [rtk](https://github.com/rtk-ai/rtk) (`rtk.py`) quand il
  est installé (`mise use -g github:rtk-ai/rtk`, sans `rtk init` : le hook est fourni ici ; Claude Code seulement, et pas en mode auto ni en mode plan, où une commande réécrite ne recevrait pas de verdict du classifieur d'auto mode et ne s'exécuterait pas) ; Codex et agy exécutent les mêmes hooks Python quand le plugin y est installé (`agent_io.py` lit le format de chacun et répond dans le sien) : chez les deux, les protections de commit et de fichiers refusent, les fichiers modifiés sont vérifiés (chaque fichier d'un `apply_patch` de Codex) et le contexte de début de session arrive ; rtk s'y tait, car une commande réécrite échappe aux règles de Codex (une règle qui interdit `git log` a laissé passer `rtk git log`) ; la barre du chat (`chat.tsx`) reste propre à Claude Code ; MCP context7 ; status line commune (`plugins/repo/scripts/statusline.py`,
  en anglais, aux couleurs d'ion-repo), qui montre l'id de la session (celui de `claude --resume`) et le contexte en jetons, d'autant plus coloré qu'un message
  coûte cher, et en rouge une fois le cache expiré (le message suivant réécrit tout), posée par `ion repo install` dans `~/.claude/settings.json`, relancée toutes les 5 secondes (`refreshInterval`) ; son
  style se choisit par poste : `ion repo set statusline=plain|band|classic|classic-band`,
  `none` (retirée) ou `custom` (ion-repo ne touche plus à la `statusLine` de l'utilisateur, choix
  automatique s'il en a déjà une) ; sa palette aussi, proposée au premier `ion repo install` :
  `ion repo set statusline_palette=…`, vingt-huit palettes dont huit d'une seule teinte (`blue`, `pink`…, un gris puis la teinte de la moins à la plus frappante ; `rose` d'avant 0.4.14 lu comme `pink`) et `chat` (les couleurs de la personne et de Claude dans le chat, selon le thème et `/repo:color`) (pierre et feu par défaut), sombres ou claires selon `/theme` de Claude Code ;
- `nuxt` (skills `nuxt`, `vue-best-practices`, `vue-testing-best-practices`, `vitest`,
  `preview` — captures sur trois téléphones et un ordinateur, ou `--sweep` sur plusieurs routes et tailles jusqu'à la 4K listant débordements et erreurs console, sans MCP ; `polish` renvoie
  à `/design:polish` d'ion-design, où vit désormais l'audit visuel d'une page) et `django` (skills
  `migration`, `regen-api`, `postgres-read`), activés par le `.claude/settings.json` généré
  selon la stack ;
- `playwright` (MCP playwright, désactivé par défaut car il garde node et un Chromium ouverts toute
  la session ; `"playwright@ion-repo": true` dans `.claude/settings.local.json` pour l'activer) ;
- `stripe` (MCP en mode test), activé à la main par le repo qui en a besoin.
- un repo déployé sur son propre serveur (`deploy=vps`) active `host@ion-host`, du catalogue
  d'ion-host, l'outil d'hébergement de la famille (`antoine-tena/ion-host`) : skills
  `/host:deploy`, `/host:prod-logs` (diagnostic en lecture seule), `/host:prod-dump` (la
  production copiée dans une base jetable). Le plugin `vps` d'où ils viennent n'existe plus :
  `ion repo update` active `host@ion-host` à la place de `vps@ion-repo` et réécrit `/vps:deploy`
  et ses voisins là où le projet les cite.
- `serena` (MCP [Serena](https://github.com/oraios/serena) en lecture seule : plan d'un
  fichier, définition et références d'un symbole), activé par `ion repo set serena=true` sur un gros
  repo ; les éditions restent aux outils de Claude Code, où sont branchés les hooks de `ion-repo`.

- `debrief` (le style de sortie `debrief` de `repo` seul, choisi par `/output-style` (`debrief:debrief`), sans ses
  skills, ses hooks ni sa status line : pour un poste qui veut le compte rendu de fin de travail
  et garde ses propres habitudes git, `claude plugin install debrief@ion-repo`).

- `kiln` (le plugin `repo` sous son ancien nom, gardé pour les machines qui viennent de kiln : la
  commande de mise à jour de kiln 0.4.10 installe `kiln@kiln` ; `ion repo install --machine` le
  remplace par `repo@ion-repo`). Installer `repo`.

Installation : `ion repo install` hors d'un repo, ou à la main `claude plugin marketplace add antoine-tena/ion-repo`, puis
`claude plugin install repo@ion-repo --scope user`.

Le modèle vit dans [`template/`](../template/), servi par [Copier](https://copier.readthedocs.io) :
chaque projet garde dans `.copier-answers.yml` ses réponses et la version du modèle dont il
part, ce qui permet de lui rapporter les évolutions sans écraser ses modifications locales.

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) et git ; [pnpm](https://pnpm.io/) (Node 24) pour un
front JavaScript ; un JDK 25 et `unzip` pour un backend Java ; [podman](https://podman.io/)
pour les conteneurs ; [gh](https://cli.github.com)
pour le dépôt GitHub, que `ion repo new` crée d'office (si `gh` n'est pas connecté, ion-repo lance la
connexion et affiche le lien https://github.com/login/device).

```sh
uv tool install ion-sh && ion add repo
```

Installe `ion`, puis deux commandes, `ion-repo` et `charter` (`charte`, son nom d'avant 0.4.0, reste accepté),
à la dernière version, installée depuis GitHub (ion-repo n'est ni sur PyPI ni sur Homebrew). Pour suivre les candidates (canal `internal`) ou un commit précis :
`uv tool install git+https://github.com/antoine-tena/ion-repo@<tag>`. macOS, Linux, et Windows par
WSL. Quand une version sort, le hook de début de session propose de mettre à jour l'outil, puis
chaque repo ; à la main : `ion upgrade repo`, puis `ion repo update` dans le repo.
Complétion shell : `eval "$(ion-repo completion bash)"` dans `~/.bashrc`, `eval "$(ion-repo completion zsh)"` dans `~/.zshrc`, ou `ion-repo completion fish | source` dans `~/.config/fish/config.fish`.
Python 3.14 est requis ; uv le télécharge au besoin. Au premier `ion repo install`, ion-repo demande le
système du poste (Linux, WSL ou macOS) et le garde dans `~/.config/ion-repo/config.toml` (déplacé depuis `~/.config/kiln/` à la première lecture), avec
`owner` et `team` par défaut si on les y ajoute.

## Commandes

<p align="center">
  <img src="assets/ion-repo-home.svg" alt="L'écran d'accueil d'ion-repo : un four en pixel art au-dessus de ses commandes, rangées par projet, quotidien, standard Ion et tous les repos" width="620">
</p>
<p align="center"><i><code>ion-repo</code> seul : toutes les commandes, rangées selon ce que l'on fait.</i></p>

| Commande | Rôle |
|---|---|
| `ion repo new [dossier]` | Trois questions (ce qu'on construit, l'envergure, la langue de l'équipe ; `--all-questions` pour le questionnaire complet), puis au terminal les questions propres de chaque pièce qu'elle amène (`--defaults` ou sans terminal : valeurs par défaut ; `--data <outil>.<question>=…` répond sans demander), génération, pièces des autres outils Ion qu'amènent ses réponses ([Pièces des autres outils Ion](#pièces-des-autres-outils-ion)), verrous, installation, premier commit sur `main`, puis `develop` où tout le travail se fait. `--fleet` crée un seul dépôt pour plusieurs sites Astro ([Flotte de sites](#flotte-de-sites)). |
| `ion repo adopt` | Amène un repo existant qu'ion-repo n'a pas généré au niveau de `ion repo new` (`--template` pour une autre source), sur une branche de travail (`chore/ion-repo-adopt`, ouverte par ion-repo quand il est lancé sur `main`, `master` ou `develop`) : le modèle rendu avec ce qu'ion-repo trouve dans le repo (la stack, d'après les fichiers repères de `backend/` et `frontend/`, ou de la racine quand le code y vit : une app Vite ou un `manage.py` à la racine, notés `frontend_dir = "."` ou `backend_dir = "."` dans les réponses, que suivent la CI, les crochets, les règles, la charte, Dependabot, `ion repo check` et `ion repo dev` ; l'envergure par `--size` ; le propriétaire, d'après le remote `origin`) et chaque fichier qui manque au repo posé : `CLAUDE.md`, `.claude/rules/ion-repo/`, le `charter.toml` de l'envergure, les crochets pre-commit, la CI qui appelle les workflows d'ion-repo, `docs/backlog/`. N'écrase aucun fichier : ceux que le repo a, et ses dossiers de code, sont notés sous `kept` dans `.copier-answers.yml`, que `ion repo update` n'écrit jamais non plus ; le `.gitignore` reçoit les lignes du modèle qui lui manquent. Puis le passif que la charte relève. Ensuite `ion repo update` rejoue le modèle comme dans un repo généré ; un repo adopté avant la 0.4.6 se complète en relançant `ion repo adopt`. |
| `ion repo publish` | Crée le dépôt GitHub privé et protège ses branches, pour un projet généré sans `gh`. Sur un repo déjà sur GitHub (un repo adopté), crée `develop` depuis `main` s'il manque, en fait la branche par défaut, pose les rulesets de `main` et `develop` absents (et remet en état celui qui n'est pas appliqué ou dont le contournement ne suit pas `production`) et active les correctifs de sécurité de Dependabot. |
| `ion repo install` | Prépare un poste après un clone : outils (prek, ou pre-commit avec pre-commit-uv là où prek ne s'installe pas ; podman-compose), dépendances (`cargo fetch` pour une app Tauri, qui nomme les paquets WebKitGTK manquants sous Linux et WSL), `backend/.env`, migrations, crochets git. Hors d'un repo, ou avec `--machine`, ion-repo pour tout le poste : la commande `ion-repo` en outil uv, le catalogue de plugins et le plugin `ion-repo` au niveau utilisateur (chaque session Claude), les réglages du poste. Relançable : seul ce qui manque est fait. |
| `ion repo dev` | Fait tourner le projet sur le poste, en arrière-plan. Le code qu'on modifie y tourne, rechargé à chaque changement : les serveurs de la stack et les processus que liste le `Procfile.dev` d'un dossier (`worker: uv run celery -A core worker`, au format de foreman). Un dossier que la stack ne sert pas, comme un repo adopté avec Vite et Express à la racine, lance les scripts `dev`, `dev:*`, `server`, `serve` et `watch` de son `package.json` (`start` s'il n'y en a aucun), avec le gestionnaire de paquets que nomme son verrou, ses dépendances installées d'abord quand `node_modules/` manque ou date d'avant le verrou. Un dossier qui n'a ni l'un ni l'autre est reconnu à ce qu'il contient (d'après Railpack et Nixpacks) : la cible `dev`, `run`, `serve`, `start` ou `watch` de son Justfile ou de son Makefile, le serveur que démarre son devcontainer (jamais une commande qui prépare le conteneur), un `Procfile` Heroku (sans `release:`, et seulement là où rien d'autre ne fait tourner le dossier), puis son framework (Django, FastAPI, Flask, Streamlit, Deno, Express ou Hono, Go, Rust, Rails, Laravel, Spring Boot, Quarkus, Phoenix, HTML statique ; un programme Go ou Rust seulement avec une bibliothèque web). Les dossiers d'un monorepo sont regardés aussi (workspaces npm et pnpm, `apps/*`, `services/*`, `packages/*`, `api/`, `server/`, `web/`, `client/`, `app/`, `worker/`), sauf si la racine les lance elle-même (son script `dev`, son `Procfile` ou sa cible). Un repo qui n'a qu'un fichier compose faisant tourner ses propres services lance ceux-là. Le front de la stack passe aussi par le gestionnaire de son verrou : une app Nuxt adoptée restée sur npm lance `npm run dev`, pas `pnpm dev`. Ce qu'on ne modifie jamais tourne dans podman ou Docker (podman d'abord) : les services `db`, `postgres` et `redis` du fichier compose, relancés avec leurs données et attendus (sonde de santé) quand un processus hors du front en a besoin. Un serveur dont un autre processus tient déjà le port (le `ion repo dev` d'un autre projet) prend le prochain port libre, que lui donne sa commande ou son environnement (`runserver 8001`, `--port`, `NUXT_PORT`), affiché avec sa vraie URL ; `--port PORT` ou `--port SERVICE=PORT` choisit un port explicitement ; `runserver` tourne avec `DATABASE_CONN_MAX_AGE=0` pour que ses fils par requête ne saturent pas PostgreSQL ; les autres processus le suivent : une valeur de leur environnement qui nomme l'ancien port nomme le nouveau, et le front reçoit l'adresse réelle du backend (`NUXT_BACKEND_URL`, `BACKEND_URL`, `API_URL`, et une variable que sa config lit avec un défaut sur l'ancien port, comme `NUXT_PUBLIC_API_BASE`). Un serveur n'est prêt que quand son propre processus écoute sur son port, jamais un autre qui y répond. Un serveur à qui on ne peut pas donner son port (une ligne de `Procfile.dev`) ne démarre pas : ion-repo nomme le processus qui le tient, ou le worktree dont le `ion repo dev` le tient. Un petit projet lance tout d'un coup ; à partir de trois processus, ion-repo demande quoi lancer (tout, comme la dernière fois, le front seul, ou un par un ; le front seul lit le `.env` de son dossier et pas son `.env.dev`, les surcharges de la pile locale complète, pour tourner sur une API distante), et `--only django,nuxt` répond sans question. Quand chaque serveur répond, ion-repo montre où l'ouvrir et propose de suivre les journaux (Ctrl+C les quitte, les serveurs continuent). Ensuite `ion repo dev status` (`--all` affiche port, worktree, RAM et âge pour chaque worktree du repo), `ion repo dev logs [service]` (`-f`, `--follow`, pour continuer à lire) et `ion repo dev stop` (`--others` arrête uniquement les autres worktrees), bases comprises sauf si un autre worktree du repo tourne encore dessus ; `ion repo dev` relancé montre ce qui tourne. `--foreground` le garde dans le terminal, sorties entrelacées et préfixées par processus en couleur (`django │ …`), jusqu'à Ctrl+C. `--containers` lance plutôt toute la pile dans podman, comme en production. Dans un repo que la stack d'ion-repo ne sert pas, dont le fichier compose lance les services du projet lui-même alors qu'ion-repo lancerait ses scripts `package.json`, le terminal propose les services compose dans podman ou les scripts sur le poste, la dernière réponse gardée par défaut ; hors d'un terminal, les scripts tournent et le fichier compose est signalé. Hors d'un terminal (un script, une session Claude), rien n'est demandé. |
| `ion repo check` | Ruff et mypy pour chaque projet Python, ESLint et les types côté front, rustfmt et Clippy pour le cœur Rust d'une app Tauri, puis la charte ; les suites de tests (pytest, tests Maven, `cargo test`) seulement avec `--tests`, la release les joue toutes (`ion repo ci`), et sans lui une exécution verte finit sur « All checks pass (tests not run: --tests). ». Seulement ce que la branche a changé, sauf avec `--all` ou sur une branche `release/` ou `hotfix/`, qui part au niveau de la branche d'intégration. Avec `--tests`, pytest ne joue que les tests que ce changement atteint, une ligne disant lesquels et pourquoi : ceux de chaque paquet Python (le dossier de premier niveau, sous `src/` dans une disposition src) qui contient un fichier changé, un fichier de test changé seul, et les paquets dont les fichiers de test importent directement un module changé (les imports sont lus, pas suivis) ; un `conftest.py`, `pytest.ini`, `pyproject.toml`, fichier de verrou ou fichier Python à la racine du projet changé, les réglages, ou un paquet partagé `core/`, `common/` ou `shared/` joue toute la suite, comme `--all`, et aucun test ne tourne quand seuls des fichiers hors de tout paquet testé ont changé. Les suites du front, de Maven et `cargo test` ne sont pas réduites. Les bases du fichier compose ne sont plus démarrées quand `ci.yml` a un job Django : chaque lancement a ses PostgreSQL et Redis jetables, deux worktrees qui vérifient en même temps ne partagent jamais une base. mypy contrôle ce que sa configuration nomme (`files`, `packages` ou `modules`), le dossier si elle ne nomme rien. Le typage passe par `charter types` quand la charte déclare `[types]` ; les tests d'un backend Django tournent sur les PostgreSQL et Redis jetables du job Django de `ci.yml`, avec ses variables, comme `ion repo ci` les rejoue. Un `backend/.env` absent est écrit depuis `.env.example` ; quand cette exécution ne démarre pas les bases du fichier compose, une ligne dit comment le faire. Des `node_modules` absents ou en retard sur le lockfile sont d'abord installés, un venv déplacé avec son repo réinstallé. Les scripts d'un front passent par le gestionnaire de paquets qui a écrit son lock (`npm run lint` dans un repo npm adopté, que pnpm réinstallerait par-dessus) ; un contrôle dont le repo n'a pas les moyens (un script `lint` ou `typecheck` absent de son `package.json`, mypy ni dans son venv ni dans son `pyproject.toml`) est nommé et sauté, pas compté en échec. Chaque contrôle affiche sa durée, puis un total. Avec `--all` (ou sur une branche `release/`), une note nomme un ruleset GitHub manquant, comme `ion repo doctor`, sans faire échouer le contrôle. Une exécution complète avec `--tests` (`--all`, ou une branche `release/`) ajoute au registre de tests du dépôt, s'il a `docs/exploitation/test-ledger.md`, la durée de chaque contrôle, les 30 tests les plus lents (pytest `--durations`) et les tests échoués puis passés au nouvel essai. Un test marqué `@pytest.mark.quarantine(until="AAAA-MM-JJ")` est un test instable connu : le contrôle échoue une fois cette date passée, ou si elle est à plus de 14 jours, une quarantaine ne devient jamais permanente. Dans une flotte, chaque site modifié par la branche est contrôlé ([Flotte de sites](#flotte-de-sites)) ; `--site <slug>` en contrôle un seul, `--site <slug> --json` n’affichant que son rapport. |
| `ion repo preview --site <slug>` | Dans une flotte (ou un de ses worktrees) : construit le site comme `pnpm build <slug>`, puis l’envoie comme version d’aperçu de son Worker, jamais en production ([Flotte de sites](#flotte-de-sites)) ; `--json` n’écrit que `{"slug": …, "address": …}`. |
| `ion repo clones [--base REF \| --all]` | Le code dupliqué que la branche a apporté, une ligne par doublon : la copie, puis l'original à réutiliser (`fichier:lignes ← fichier:lignes`), `(renamed)` quand seuls ses noms ont changé, `(similar)` pour une fonction de structure voisine écrite à part (`--similarity` de jscpd, fonctions de moins de 80 nœuds de syntaxe écartées : celles déjà réduites à un appel commun se ressemblent par leur seule forme). jscpd (MIT, moteur Rust, lancé par `uvx`, version figée) parcourt tout le repo en quelques secondes sans Claude et le compare au commit où la branche a quitté la branche d'intégration (`--base` : une autre référence), si bien que seuls les nouveaux doublons sortent. Les lockfiles, `migrations/` et les fichiers JSON sont écartés ; le `.jscpd.json` d'un repo ajoute ses propres motifs `ignore`. Un rapport, jamais un échec : `/repo:merge` le lance après les linters et Claude juge chaque doublon (réutiliser l'original, l'adapter ou garder la copie). `--all` liste plutôt chaque doublon du dépôt, pour `/repo:dedupe`. |
| `ion repo ci [commit]` | Rejoue sur le poste la CI du `ci.yml` pour ce commit (défaut `HEAD`) et pose le verdict en note git sur origin, que le script de déploiement accepte comme une CI verte. `--cold` : ignore les caches d'outils gardés entre deux rejeux (mypy, ruff, ESLint). `--status` : le verdict seul, ou où un rejeu interrompu s'est arrêté. Un job d'un workflow d'ion-repo qui ne peut pas être rejoué rend le verdict négatif ; les jobs d'`infra.yml` sont rejoués étape par étape (builds podman sous une étiquette propre au rejeu, supprimée ensuite, actionlint, shellcheck, Caddyfile, `config` du compose) ; seul un workflow tiers peut rester non rejoué. Voir « CI rejouée sur le poste ». |
| `ion repo contract` | Django + Nuxt : exporte `openapi.json` depuis le code (`export_openapi` d'ion-repo, sinon `spectacular` de drf-spectacular dans un dépôt DRF qu'ion-repo n’a pas généré), puis régénère les types du front (`app/types/api.d.ts`, par `pnpm generate:api` ; sauté, et dit, quand le front n’a pas ce script). `ion repo update` le fait aussi. |
| `ion repo waive [RÈGLE\|fichier]` | Déroge à une règle d'ion-repo (`--paths`, `--reason`, `--upstream`), ou fige un fichier généré que `ion repo update` ne touchera plus ; `--renew` passe au palier suivant (une semaine, un mois, trois mois, six mois) et garde les chemins de la dérogation, sauf si `--paths` désigne l'entrée, `--permanent` sans échéance. Sans argument : liste les dérogations. Voir [Moteur de charte](#moteur-de-charte). |
| `ion repo set` | Dans un repo : sans argument, affiche ses paramètres ; `ion repo set clé=valeur…` les change : le repo est régénéré (sur la branche `chore/ion-repo-set`, ouverte par ion-repo sur `main`, `master` ou `develop`), un framework retiré emporte ses fichiers ; `<outil>.<question>=<valeur>` écrit la réponse dans `.copier-answers.<outil>.yml` (validée par le `validator` propre de la pièce) et relance la mise à jour de cette pièce. Clés : `name`, `title`, `description`, `project_type`, `size`, `backend`, `frontend`, `backend_dir` et `frontend_dir` (les dossiers du back et du front, `backend` et `frontend` par défaut ; `.` pour la racine), `podman`, `claude_plugin` (le propre plugin Claude Code du repo : `plugins/<plugin_name>/` avec son manifeste et un premier skill `run` à remplacer, son catalogue `.claude-plugin/marketplace.json`, un contrôle que Claude Code le chargerait, et le plugin activé dans les sessions du repo depuis son repo GitHub à `main` ; ailleurs : `claude plugin marketplace add <compte>/<nom>`. Il accompagne un outil en ligne de commande (le contrôle est un test du backend), ou vit seul : `backend=none` et `frontend=none` ne sont valides qu'avec `claude_plugin=true`, pour un repo de skills et de ressources en texte, sans code (ni dossier backend, ni job, crochet ou règle de langage ; le contrôle est le ban `claude-plugin` de la charte, [PLUGIN-LOADS] : catalogue, manifestes et en-tête de chaque skill, lancé par `ion repo check`, pre-commit et la CI) ; `ion repo new --backend none --frontend none` en crée un, avec `plugin_root`, `ion repo set backend=none` y fait passer un outil qui a déjà son plugin ; sans code, la charte ne porte aucune règle de code (données personnelles, secrets, IA ; git dans `project.md`) et `ion repo ci` rejoue la charte et la recherche de secrets même sans `ci.yml`), `plugin_root` (un plugin sans code qui est le repo lui-même : `.claude-plugin/` (catalogue de source `./`, manifeste) et `skills/` à la racine, sans dossier `plugins/` ; avec `ci_runner=local`, pas de `.github/` : pre-commit lance gitleaks à chaque commit, `ion repo ci` relit l'historique ; activé par défaut par `ion repo new` sans code ; un repo existant remonte d'abord `plugins/<plugin_name>/` à sa racine (`git mv`, commit), puis `ion repo set plugin_root=true` (refusé avant), et supprime les fichiers de `.github/` restés ; son README appartient ensuite au projet), `plugin_name` (le nom de ce plugin, celui avec lequel ses skills se tapent, `/<plugin_name>:…` ; par défaut le nom du projet sans le préfixe `ion-` de la famille Ion : `ion-host` livre le plugin `host`, `/host:domain`, dans le catalogue `ion-host` ; un nouveau `name` ou `plugin_name` déplace le dossier du paquet (`backend/<paquet>/`) et celui du plugin, chaque fichier fusionné à son nouveau chemin : ce que le projet a retiré reste retiré, ses propres fichiers suivent, et ce qui cite les anciens noms (imports, chemins, skills, le nom dans le code et le texte) est réécrit ; un `pypi_name` conservé, les chemins de dossiers, les URL et les noms de fichiers (`ion-host.toml`, que les projets qui utilisent l'outil peuvent avoir : la mise à jour les liste, à renommer à la main en lisant l'ancien nom en repli) restent, et un nom d'un seul mot ne suit qu'entre guillemets ou dans un bloc de code), `pypi_name`, `pypi_publish` (le nom du paquet d'un outil en ligne de commande sur PyPI, la commande gardant le nom du projet, et l'accord explicite pour le publier — `false` par défaut pour qu'un outil privé ayant `pypi_name` ne publie pas à un tag : quand `pypi_name` est rempli et `pypi_publish=true`, `.github/workflows/pypi.yml` le construit et le publie à chaque tag de release `vX.Y.Z`, sa version prise du tag, avec provenance de build sur un repo public ; il publie avec le jeton PyPI du secret `PYPI_TOKEN` de l'environnement `pypi` (`/repo:token`), sinon par publication de confiance, l'éditeur déclaré une fois sur https://pypi.org/manage/account/publishing/ : dépôt, workflow `pypi.yml`, environnement `pypi` ; `pypi_name` vide par défaut : pas publié), `license` (la licence d'un repo qui passe public, en identifiant SPDX : `MIT` écrit `LICENSE` à la racine, avec l'année de création du repo et son `owner`, `license = "MIT"` dans chaque `pyproject.toml` et une section Licence à la fin du README ; vide par défaut : pas de licence, tous droits réservés), `language` (et par usage : `language_comments`, `language_commits`, `language_docs`, `language_tickets`, `language_ui`), `owner`, `team`, `java_package`, `timezone` (fuseau des notions calendaires ; les dates sont stockées en UTC), `worker` (le travail hors requête d'un backend Django : `none`, par défaut sous un grand projet, le modèle livre sa voie légère, une app `jobs` (table `OutboxEvent` écrite dans la transaction de l'appelant, un APScheduler dont les tâches vivent en base, un battement que la sonde du conteneur `scheduler` lit, un registre générique de rappels de la veille, l'effacement nocturne des comptes inactifs dès que `DJANGO_PRIVACY_RETENTION_DAYS` est réglé) et `mailing.deferred.send_after_commit` (un mail envoyé après `transaction.on_commit`) ; `celery`, par défaut d'un grand projet : la chaîne Celery que décrivent les règles, que le projet construit lui-même, le modèle n'en livrant rien), `serena`, `production` (`true` par défaut ; `false` pour un repo sans production, maquette ou documentation : `main` reste le commit initial, tout le travail est sur `develop`, pas de `/repo:release`, `ion repo version` refuse, le ruleset « Protection main » n'a plus de contournement admin et interdit le force push, et `ion repo doctor` prévient quand `main` porte plus que son commit initial ; refusé avec `deploy=vps`), `desktop_macos` (app Tauri : `false` construit et teste sous Windows seul, `true` par défaut), `compact_window` (taille du contexte, en jetons, à laquelle Claude Code compacte une conversation : `400000` par défaut, puisque chaque message relit tout le contexte ; `1000000` garde celle de Claude Code ; `claude --autocompact 1M` la relève le temps d'un lancement), `deploy`, `vps_host`, `api_domain`, `vps_port` et `vps_db_port` (les ports de l'API et de la base sur 127.0.0.1, à changer sur un serveur partagé avec d'autres projets), `site_url`, `deploy_branch`, `frontend_deploy`, `north_star`, `ci_runner`, `update_bot` (kiln-bot : `off` par défaut, un dépôt privé payant ses minutes GitHub, `weekly` ou `monthly`), `statusline_ci`, `prod_health_url`, `large_files` (les fichiers lourds gardés exprès, comme le film d'un site, par leur chemin exact depuis la racine, en liste ou `a,b` : le plafond de 1 Mo de pre-commit, `check-added-large-files`, les laisse passer, eux seuls), `protected_branches` (les branches d'intégration gardées à côté de `main`, toujours gardée : `develop` par défaut, ou celles d'une équipe qui intègre ailleurs, `dev,prerelease`, en liste ou `a,b` : `no-commit-to-branch` de pre-commit et la garde de branche de Claude y refusent un commit). Hors d'un repo, ou avec `--global` : les réglages du poste (`system`, `owner`, `team`, `code_dir`, `channel`, `statusline`, `statusline_palette` = les couleurs de la ligne d'état : `stone-fire`, une teinte chacune de la moins à la plus frappante (sur un terminal sombre, de la plus terne à la plus vive) `red`, `orange`, `yellow`, `green`, `teal`, `blue`, `violet`, `pink` (`rose` d'avant 0.4.14 lu comme `pink`), `solarized`, `nord`, `dracula`, `gruvbox`, `catppuccin`, `tokyo-night`, `forest`, `mono`, `one-dark`, `monokai`, `everforest`, `kanagawa`, `rose-pine`, `github-dark`, `ayu`, `material`, `slate`, `zenburn` (`stone-fire`, pierre et feu, par défaut), proposées au premier `ion repo install` par leurs couleurs (normal, à surveiller, à traiter, urgent ; `--levels` du script, `--preview` dessine un style pour une session d'exemple, `--help` liste ses options), chacune sombre ou claire selon le thème de Claude Code (`/theme`), avec des niveaux sûrs pour les daltoniens (bleu, orange, vermillon) sous ses thèmes `-daltonized`, `ai_trailers` = les commits et pull requests de Claude disent-ils que Claude a aidé : `disclose`, par défaut et réponse à « choisis pour moi » au premier `ion repo install`, ou `never`, qui vide l'`attribution` de Claude Code et fait refuser un `Co-Authored-By: Claude` par la garde de branche ; `frozen_repos` = les repos du dossier de code, par leur chemin dedans, que `ion repo update --all` laisse tels quels, comme un repo-témoin gardé exprès à une vieille version ; dans `~/.config/ion-repo/config.toml`) ; une clé propre au poste (`statusline`, `statusline_palette`, `channel`, `system`, `code_dir`, `ai_trailers`, `frozen_repos`) y va aussi depuis un repo. |
| `ion repo update` | Évolutions du modèle, mises à jour compatibles des dépendances, puis contrôles. `--major` : versions majeures comprises. `--no-template`, `--no-deps` pour n'en faire qu'une partie. Côté front, `typescript` reste en 6 (typescript-eslint et vue-tsc ne tournent pas avec TypeScript 7) et `@types/node` sur la majeure de `.nvmrc`, `--major` compris. Lancé sur `main`, `master` ou `develop` avec un arbre propre, il ouvre lui-même sa branche de travail (`chore/ion-repo-update`, datée quand elle existe déjà). `--rehearse` : la mise à jour jouée d'abord sur un clone jetable, le repo intact, seul le bilan revient. Après le modèle, chaque pièce d'un autre outil Ion qu'amènent ses réponses est posée ou mise à jour (à trois voies, conflits dans les fichiers ; une pièce injoignable reçoit une note, ses fichiers intacts). Après le modèle (et à chaque passage, `--no-template` compris), les conversions de `ion repo fix` comblent ce qu'il laisse au repo (actions et workflows d'ion-repo épinglés par SHA, empreintes), sans commit comme le reste ; les workflows d'ion-repo épinglés par SHA suivent la version suivante sans conflit, puis sont épinglés de nouveau. Dans un repo adopté (`ion repo adopt`), seul ce qui appartient à ion-repo change : ses noms de 0.3 d'abord (`charte.toml` → `charter.toml` en gardant les identifiants de règles du repo, la commande `charte` de ses hooks, les workflows `charte.yml`, `contrat-api.yml`, `securite.yml` et leurs entrées ; les fichiers dont le texte les cite encore sont listés ; un `docs/a-faire/` devient le `docs/backlog/` d'ion-repo, tickets `AF-NN` devenus `T-NN` aux mêmes numéros), puis les références aux workflows d'ion-repo, à la dernière version publique (le `develop` d'ion-repo au canal `beta`), entrées vérifiées. Un conflit laissé par le modèle (marqué `<<<<<<< before updating`) l'arrête juste après le modèle, nommé, avant les dépendances : le résoudre, commiter, puis `ion repo update --no-template`, qui lance les conversions et les dépendances. |
| `ion repo tickets [PATH…]` | Écrit les identifiants de tickets du repo en `<repo>#T-NN` dans `docs/backlog/` et `CLAUDE.md` (plus les `PATH`) : montre le plan et ce qu'il laisse, écrit sur un oui, une seconde passe ne change rien. `--dry-run`, `--yes`. `ion repo update` le propose. |
| `ion repo update --all` | Tous les repos ion-repo du dossier de code (`~/code`, réglable par `code_dir`) : pour chacun, un worktree depuis la branche d'intégration, la mise à jour, des commits de dix fichiers au plus, puis la fusion directe dans l'intégration (commit de fusion poussé) ; contrôles en échec, la branche est poussée sans être fusionnée. Les contrôles tournent une fois la mise à jour entière : un repo qui n'a rien à prendre n'a pas de branche, un conflit du template est signalé comme tel, à résoudre dans son worktree ; un repo de `frozen_repos` est laissé tel quel. L'arbre principal ne change jamais de branche. Une ligne par repo (✓ ou ✗, le résultat, la durée), la sortie complète de chacun dans un journal sous `~/.cache/ion-repo/update-all/`, cité pour un repo à finir à la main ; `--verbose` affiche tout au fil de l'eau. `--all --prepare` : prépare d'abord chaque repo sur sa branche, rend compte de chacun (conflits restants, contrôles), puis ne fusionne que les repos propres après un oui (`--yes` fusionne sans demander). `--all --rehearse` : chaque mise à jour répétée sur un clone, rien n'est touché, un bilan par repo. |
| `ion repo standard [ID]` | Le standard Ion, tenu par ion-score, le moteur de règles de la famille Ion dont ion-repo dépend (alias : `ion repo grid` ; les mêmes commandes que `ion score grid`, `ion score grade` et `ion score fix`) : les pratiques qu'ion-repo tient pour les meilleures aujourd'hui, un petit fichier TOML par règle, avec son pourquoi, ses sources vérifiées et datées, son niveau (adopt, trial, assess, hold), sa détection et sa correction. `--theme`, `--scope`, `--level` filtrent ; un identifiant montre la règle en entier, et comment y déroger. |
| `ion repo score [CHEMIN]` | N'importe quel repo, créé par ion-repo ou non, mesuré face aux règles notées du standard Ion en une seconde environ, sans jeton : une note sur 100 et une par pilier (chaque règle qui s'applique pèse autant ; celles hors des stacks du repo, ou sans rien à regarder, sont laissées de côté), les trois écarts à combler d'abord, puis chaque écart avec sa raison, son emplacement, sa source et ce qui le comble, et la note à nouveau à la fin, pour qu'une longue liste ne la fasse pas défiler hors de vue. Les règles qui font l'objet d'une dérogation (`waivers.toml`) sont montrées à part. Ce que les fichiers ne disent pas, les réglages GitHub (la branche par défaut ni poussée de force ni supprimée, et un historique linéaire quand le repo ne fusionne pas par commits de fusion ; secret scanning et push protection ; alertes et mises à jour de sécurité Dependabot ; signalement privé des vulnérabilités sur un repo public), est lu par `gh` quand il est connecté avec les droits d'admin sur le repo, chaque écart avec le lien direct vers sa page de réglages ; ion-repo ne lit, ne garde ni n'affiche jamais le jeton. Sans cet accès, ces règles sont laissées de côté et la note dit que les réglages sont inconnus, jamais un échec. Une lecture est gardée un jour (`~/.cache/ion-score/forge/`) et sautée en CI : le détail d'un réglage reste sur le poste du propriétaire, le badge, un signalement à ion-repo et un journal de CI ne portent que la note et les identifiants des règles. Les fichiers sont lus tels qu'ils sont : une source qui n'est pas en UTF-8 est décodée (sa marque d'ordre des octets, puis cp1252 ou latin-1) et listée plutôt que lue vide, un fichier binaire (un octet nul dans ses 8 premiers Ko) et une source minifiée (une ligne de plus de 1 000 caractères) sont laissés hors des règles de code. Coder sans agent n'est pas une faute : la règle des fichiers d'agent (`AI-CONTEXT`) est hors de la note, montrée en conseil au seul repo travaillé avec un agent (un dossier `.claude/`, `.cursor/`, `.codex/` ou `.gemini/`), et une carte du repo compte où qu'elle soit écrite (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md` comme `CLAUDE.md` ou `AGENTS.md`). Les stacks que le standard Ion ne couvre pas encore (Java, .NET, PHP, Go…), reconnues à un manifeste ou à leurs seules sources, sont nommées ; quand elle n'en trouve aucune qu'elle couvre, la note dit qu'elle ne repose que sur les règles universelles. De même pour les paquets connus qu'aucune règle ne couvre encore (Celery, SQLAlchemy, React…) et les règles levées encore et encore par dérogation. Dans un terminal, ion-repo propose ensuite de le signaler à ion-repo, en montrant les lignes exactes qui partiraient et rien d'autre (jamais de code, de chemin ni de nom de paquet privé) : une issue par manque sur GitHub, un 👍 quand elle est déjà ouverte, un lien prérempli sans `gh` ; « jamais » vaut pour le repo, et une ligne signalée une fois n'est plus proposée. `--all` liste chaque règle et chaque emplacement, `--json` le rapport (schéma 1), `--badge` un badge pour le README, `--online` rafraîchit les dates de fin de vie depuis endoflife.date et relit les réglages GitHub. Rien n'est écrit dans le repo. `--roadmap` : ce qu'aucun convertisseur ne comble, pour Claude Code, les écarts sûrs d'abord puis les plus petits, chacun avec sa raison, ses emplacements (fichier et ligne) et sa preuve ; les emplacements d'un détecteur approximatif sont marqués « à confirmer », et un faux positif s'écarte pour de bon par une dérogation sur son chemin (`ion repo waive ID --paths FICHIER --permanent`). `--roadmap --write` en fait des tickets de `docs/backlog/backlog.md`, une fois chacun. `--rule ID` : cette règle seule, en échec tant que son écart reste ouvert (la preuve qu'attend `/repo:modernize`). `--against RÉF` : ce qui a changé depuis un commit, la note et les règles fermées et ouvertes, en Markdown (ce que `score.yml` commente sur une pull request). |
| `ion repo bot [CHEMIN]` | Le passage d'ion-repo-bot, ce qu'appelle le workflow réutilisable `bot.yml` : sur la branche `ion-repo/bot`, repartie du dernier commit (refusé si une personne y a commité), `ion repo update` dans un repo ion-repo (`--no-update` pour s'en passer) puis `ion repo fix` (`--no-workflows` laisse de côté les commits qui écrivent `.github/workflows/`, que `GITHUB_TOKEN` ne peut pousser) ; `--body FICHIER` écrit la description de la pull request (la note avant et après, le pourquoi et les points de chaque commit) ; rien quand rien n'a changé. Votre arbre n'est jamais touché. |
| `ion repo modernize run [CHEMIN]` | La feuille de route travaillée sans personne : Claude Code sans interface prend les points d'`ion repo score --roadmap` un par un (jamais en flotte), chacun dans son worktree sur `chore/modernize-<règle>`, depuis la branche d'intégration. C'est le script, pas la session, qui vérifie le résultat : des commits sur cette branche, rien de non commité, la règle remplie sans dérogation, `ion repo check --tests` au vert ; il pousse alors la branche et ouvre une pull request avec `gh`, en nommant les fichiers hors du périmètre de la règle. Il ne fusionne jamais. Avant de démarrer, il affiche le plan et le budget, `--item-minutes` de session par point (20) et `--night-minutes` pour la nuit (120, 180 au plus, la garde du quota Pro), puis attend `ok` tapé trois fois dans un terminal (le Bash de Claude n'en a pas). La session peut lire, modifier, commiter et lancer les contrôles du repo ; pousser, fusionner, changer de branche, `gh` et `ion repo waive` sont refusés. La nuit s'arrête quand Claude échoue (quota, connexion) ou quand les contrôles sont déjà rouges sur la branche d'intégration ; un point dont la branche ou le worktree reste d'un passage précédent est sauté ; les écarts de réglages GitHub vous sont laissés. `--rule ID` pour un seul point, `--model sonnet\|opus` (sonnet), `--dry-run` n'affiche que le plan, `--report FICHIER` pour le rapport du matin (par défaut `~/.local/state/ion-repo/modernize/reports/`). |
| `ion repo modernize log --rule ID --pattern MOTS` | Note l'écart qu'un commit a comblé (`--commit`, `HEAD` par défaut) dans `~/.local/state/ion-repo/modernize/log.jsonl` : les points gagnés (note avant et après le commit ; `--points-won` pour les donner), les jetons dépensés par la session Claude Code depuis son dernier écart noté, lus dans sa transcription (`--tokens-spent`), et les points restants de la feuille de route. `--pattern` dit la technique en quelques mots (80 caractères au plus, sans chemin). `run` note lui-même chacun de ses points, les échecs compris. Un commit n'est noté qu'une fois. |
| `ion repo modernize stats [--rule ID]` | Ce que chaque règle a coûté (passages, points, jetons, points restants, repos, motifs notés) et les candidats convertisseurs : un couple `(règle, motif)` corrigé deux fois, dans un repo ou entre repos. L'action par défaut d'`ion repo modernize`. |
| `ion repo modernize propose [--yes]` | Propose à ion-repo chaque nouveau candidat convertisseur : la ligne exacte est montrée (règle, motif, comptes, jamais de code, de chemin ni de nom de repo), et seul un oui ouvre une issue sur `antoine-tena/ion-repo` (un 👍 sur une issue ouverte, un lien prérempli sans `gh`) ; « jamais » est retenu sur le poste. Sans terminal, rien ne part sans `--yes`, à ne donner qu'après le oui de l'utilisateur. |
| `ion repo modernize guard` | La garde de périmètre : chaque commit de modernisation de la branche (il cite une règle, ou la branche est `chore/modernize-<règle>`) est tenu aux emplacements que sa règle avait avant lui, à leurs tests, aux fichiers ajoutés à côté, au verrou d'un manifeste, au backlog et à `waivers.toml` ; le reste est listé et la commande échoue. `--base RÉF` (par défaut, là où la branche a quitté la branche d'intégration), `--rule ID` pour juger chaque commit d'après une seule règle. Une règle sans emplacement, ou avec plus d'emplacements que le standard n'en liste, est dite non jugée. Lancée par `/repo:merge` sur une telle branche. |
| `ion repo modernize verdict ID --confirmed N --dismissed M [--yes]` | Comment ont tourné les emplacements « à confirmer » d'une règle approximative, rendu à ion-repo avec consentement : une ligne (règle, les deux comptes, les noms publics des stacks du repo) ajoutée en commentaire à l'issue `Grid label: ID`. Sans terminal, elle n'est que montrée, `--yes` après le oui de l'utilisateur l'envoie ; « jamais » vaut pour le repo. |
| `ion repo pause NOM` | Garde la place de la session Claude Code où elle tourne (`--next` pour la prochaine étape), dans `~/.local/state/ion-repo/sessions/` : le démarrage suivant, dans n'importe quel repo, la liste au-dessus du premier message avec son âge et `claude --resume <id>` ; elle quitte la liste une fois reprise ou sa branche supprimée. Lancée par le skill `/repo:pause`. Sans `NOM`, propose des noms tirés du travail en cours (la branche, les tickets du backlog en cours, le dernier commit), chacun avec sa commande prête. |
| `ion repo token SERVICE [--to COMMANDE] [--generate [LONGUEUR]]` | Demande un secret en saisie cachée depuis le terminal de la personne (refuse hors terminal, si le collage est vide ou ressemble à une commande shell ; coupe les espaces autour et le dit), affiche un masque et sa longueur une fois collé, exclut `.<service>/` dans `.git/info/exclude`, et l'enregistre dans `.<service>/token` (mode `0600`) à la racine de l'arbre principal. `--to COMMANDE` envoie le secret sur l'entrée standard d'un autre outil (`wrangler secret put NOM`, `gh secret set NOM`) sans rien écrire sur disque. `--generate [LONGUEUR]` (32 caractères par défaut) engendre un secret aléatoire sur la machine, l'enregistre dans `.<service>/token` et le pousse éventuellement avec `--to` sans jamais l'afficher. |
| `ion repo worktree BRANCHE` | Crée une branche de travail dans un worktree prêt à servir (`.claude/worktrees/<nom>`, `/` remplacé par `-`), sans changer la branche de l'arbre principal : récupère la branche d'intégration, lance `git worktree add --no-track` (ou attache `BRANCHE` si elle existe déjà), vérifie que `.claude/worktrees/` est ignoré par git, lance `prepare-worktree.sh` (fichiers `.env*` et liens `.vercel/` ignorés copiés depuis l'arbre principal, dépendances JS installées, caches mypy et ruff préchauffés quand le verrou et la config sont identiques) puis un éventuel `.claude/worktree-setup.sh`, nomme la session Claude Code en cours d'après la branche dans `~/.local/state/ion-repo/sessions/<id>.json` (mis à jour en `<repo>#T-NN: <titre>` quand `/repo:backlog start` passe un ticket en cours, sans jamais écraser `/rename` ni `ion repo pause "<nom>"`, affiché dans la ligne d'état et la liste des sessions au démarrage), et imprime le chemin du worktree. Lancée par `/repo:worktree`. |
| `ion repo backlog [--release NOM] [--archive]` | La carte de `docs/backlog/`, calculée et jamais écrite (`--archive` est la seule écriture : elle range les tickets clos des mois passés de `done.md` vers `done/AAAA-MM.md`, comme le fait une fois `ion repo update`) : la version en production lue dans git (`git describe --tags` sur `origin/main`), puis chaque version dans l'ordre avec ses tickets ouverts (identifiant, priorité, état, taille, session `<modèle> <effort>`, `Touches`, titre), puis les tickets non planifiés (celui dont `Release` nomme un fichier absent le dit). `--release` ne garde qu'une version, par son nom ou son numéro. Ce que `/repo:backlog` lit d'abord, pour qu'une session n'ouvre que les fichiers des tickets qu'elle traite. Un backlog pas encore éclaté (un seul `backlog.md`) se lit de même. |
| `ion repo session TICKET… [--effort E] [--note TEXTE] [--agy] [--subagent]` / `ion repo session move [ID REPO] [--undo]` | Imprime la ligne qui ouvre une session Claude Code sur des tickets du backlog : `cd` vers l'arbre principal du repo, `claude --model <modèle>` (la partie claude de la ligne `- **Session**: claude <modèle> <effort> · agy <modèle> <effort>` du ticket, `sonnet` par défaut, `opus` quand elle l'écrit ; l'ancienne forme `sonnet high` se lit encore ; le plus haut de plusieurs tickets), l'effort de cette ligne (sinon `low` pour XS ou S, `medium` pour M ou L ; le plus haut de plusieurs tickets ; `--effort` l'emporte), `--name` le nom affiché du ticket (`<repo>#T-NN_vX.Y.Z_<slug>`, sa version prévue lue dans `releases/` ; plusieurs tickets : leurs identifiants), et un prompt court qui renvoie la session au ticket (le cahier des charges), `/repo:worktree <branche>` (celle du champ, sinon `<type>/tNN`), `/repo:backlog start`, un test qui échoue pour un bug, `/repo:merge`. `--note` ajoute ce qui ne vaut qu'au lancement (une autre session sur les mêmes fichiers). `--agy` imprime à la place la ligne équivalente pour Antigravity CLI, `cd <arbre> && agy --model <modèle> --effort <effort> -i '<prompt>'`, d'après la même consigne : la partie agy de la ligne, sinon déduite (`opus` donne `gemini-4-neon`, `sonnet` `gemini-4-hydrogen`, le même effort) ; `ion repo update` écrit cette partie dans les anciennes lignes. `--subagent` (un seul ticket) imprime à la place la consigne qu'un orchestrateur donne au sous-agent `ticket` (`~/.claude/agents/ticket.md`) : le fichier du ticket, son modèle et son effort, sa branche et son worktree, les règles qui laissent la fusion et les questions à l'orchestrateur, et le compte rendu de fin ; elle ne fusionne ni ne questionne jamais l'utilisateur. Un ticket fermé est refusé, avec renvoi à `done.md`. `move [ID REPO]` range après coup une session Claude Code fermée lancée hors d'un repo (`~/.claude/projects/<lancement>/<id>.jsonl` et `<id>/`) dans le dossier projet de `REPO` (en laissant `cwd` intact dans le transcript, en fusionnant les transcripts coupés par un renommage et `memory/` d'un dossier disparu, sans jamais créer de lien symbolique) et imprime `cd <repo> && claude --resume <id>` ; les sessions actives sont refusées ; sans `ID`, propose les sessions pointant vers un seul repo dessous ; `--undo` annule le dernier déplacement depuis le journal (`~/.local/state/ion-repo/session-moves.jsonl`). |
| `ion repo frame OUTIL SKILL` | Imprime les deux traits qui encadrent la réponse d'une skill d'un outil Ion, `══ ◆ ion · <mot> ═…═` et `═…═ /<mot>:<skill> ══`, l'outil nommé par son mot quel que soit le nom de son plugin (`learn`, `ion-learn` et son ancien nom `grog` donnent tous `learn`), de la largeur du terminal moins 6 colonnes (la puce et la marge du bloc de code de Claude Code). Le Bash de Claude n'a pas de terminal : la largeur est lue sur le plus proche processus ancêtre qui en a un (`/proc`, ou `ps` sur macOS), 80 colonnes sans aucun (session cloud) ; `--width` la fixe. |
| `ion repo eval-skills` | Dans le repo d'ion-repo lui-même : vérifie que chaque skill du plugin `repo` se déclenche sur la phrase qui lui est destinée, une enveloppe mince de `claude plugin eval plugins/repo`. Les cas sont rangés dans `plugins/repo/evals/<cas>/` (`prompt.md` : une phrase d'utilisateur étiquetée par son skill ; `graders/` : un grader `tool_used: Skill` sur ce skill, ou qui n'en admet aucun pour les cas qui ne doivent rien déclencher, étiquetés `none`). Chaque cas est une session Claude sur votre propre quota, d'où ce qu'elle impose contre les défauts qui les multiplient : `--runs 1` (3 par défaut), `--ablation none` (le bras sans plugin par défaut double les sessions), `-j 1`, `--model opus` (Haiku ne choisit pas ses skills comme Opus), `--max-cost-usd` (2 par défaut), `--no-publish` (le rapport reste dans `plugins/repo/evals/results/`, ignoré par git). Elle lance les cas des skills modifiés par rapport à `develop`, plus les `none` ; `--skill NOM` (répétable) ou `--all` les choisissent. Avant de lancer, elle affiche les cas, le nombre de sessions et la commande, puis attend `ok` tapé trois fois dans un terminal ; sans terminal (le Bash de Claude), elle refuse : vous la lancez vous-même. `--dry-run` affiche et s'arrête. |
| `ion repo fix [CHEMIN]` | Chaque écart qu'un script peut combler, comblé sur une branche de travail `ion-repo/fix-<date>` par des conversions jouées dans un worktree jetable du dernier commit (sous `~/.cache/kiln/worktrees`, les `node_modules` installés liés et le `.env` copié pour les contrôles) : votre arbre, changements non commités compris, n'est jamais touché et seule la branche reste ; un second passage le même jour reprend sa branche quand elle ne porte que des commits de `ion repo fix`, sinon ouvre `ion-repo/fix-<date>-2`, un commit par règle avec son pourquoi et sa source. Les contrôles du repo tournent sur tout le dépôt avant et après chaque conversion (`ion repo check --all` dans un repo ion-repo, sinon les commandes de lint, de typage et de tests que déclarent ses manifestes, à la racine et un dossier plus bas : ruff, mypy, pytest ou le `manage.py test` d'un projet Django, les scripts `lint`, `typecheck` et `test` d'un `package.json` lancés par npm, pnpm, yarn ou bun selon son verrou), chacun avec un délai de 10 minutes. Chaque contrôle tourne une fois avant la première conversion : celui dont l'outil manque (nommé, avec comment l'installer), déjà rouge ou hors délai ne peut pas juger, et le résumé dit lequel et pourquoi ; les verts jugent chaque conversion, nommés dans chaque commit (`Checked: …`). Chaque commit est prouvé : le détecteur de la règle tourne de nouveau (`fixed` quand il passe, `partial` quand un écart reste pour le jugement), tout le standard est comparé avant et après (une conversion qui fait passer une autre règle au rouge est annulée, c'est un défaut du convertisseur), et toute erreur d'un convertisseur remet l'arbre en état sans arrêter le passage (`converter bug`). Une conversion qui fait passer les contrôles au rouge sort du lot, jamais fusionnée rouge, jamais perdue : son commit attend sur une branche à lui (`ion-repo/fix-<date>-<règle>`), la sortie du contrôle en échec gardée dans le dossier git, où `ion repo score --roadmap` confie l'écart à Claude avec son journal et la branche. Une règle qu'une conversion fait entrer en jeu (l'audit qu'une nouvelle CI demande) rejoint le passage. Chaque commit donne les points qu'il a gagnés (`Score: 62 → 65 (+3)`), le résumé aussi. Une conversion qui touche un `Containerfile` ou un `Dockerfile` construit aussi son image avec podman (ou docker) : celle qui ne se construit plus est annulée comme un contrôle rouge, sauf si elle ne se construisait pas non plus avant. Un repo sans aucun contrôle trouvé est corrigé quand même, chaque commit marqué « unverified: no check found » (ou par la raison pour laquelle aucun de ses contrôles ne peut juger). mypy vérifie les `files` que nomme sa configuration, `.` quand elle n'en nomme aucun. Conversions : actions épinglées par SHA avec leur version exacte en commentaire, quarantaine des mises à jour, Dependabot pour chaque écosystème trouvé (actions composites comprises), jetons de workflow en lecture seule, gitleaks, une CI minimale, le lint, les tests et l'audit des dépendances (`uv audit`, pip-audit, `pnpm audit` ou `npm audit`, aussi chaque lundi) qui manquent à une CI GitHub existante, en workflows à part, le texte d'un tiers (`${{ github.event.issue.title }}`) sorti du `run:` vers l'`env:` de l'étape, un `.env` suivi sorti de git (gardé sur le disque, ignoré, ses clés dans un `.env.example` ; ses secrets restent dans l'historique, à renouveler), rétroportages obsolètes retirés, des fichiers `requirements` seuls changés en projet uv (`pyproject.toml`, `uv.lock`, les `requirements` réexportés depuis lui), sinon `requirements` lâches compilés en versions exactes par uv, ruff mis en place avec ses corrections sûres, `@ts-expect-error`, images épinglées par empreinte, Debian 13, un utilisateur non root, services compose durcis (système de fichiers en lecture seule, pas de nouveaux privilèges, capacités retirées) là où chacun démarre encore ainsi sous podman (construit et lancé sur une copie jetable, 10 minutes au plus, sous un indicateur de progression), les autres nommés et laissés tels quels, environnements d'exécution sortis de leur fin de vie. Le compresseur (règles `DEAD-CODE` et `UNUSED-DEPENDENCIES`, hors de la note tant qu'elles sont à l'essai) ne tourne que nommé : `ion repo fix --rule DEAD-CODE` retire les fonctions, classes, méthodes et fichiers que rien n'appelle (vulture, knip), `--rule UNUSED-DEPENDENCIES` les dépendances que rien n'importe (deptry, knip). Des garde-fous gardent ce qu'un outil statique ne voit pas (conventions et décorateurs d'un framework, une surcharge, un nom cité dans un gabarit, une chaîne ou une config, du code que les tests ont exécuté, un plugin chargé par ses points d'entrée, les tests et les configs ; sécurité, analyse syntaxique, fuseaux horaires et encodage du texte ne sont jamais touchés) ; chaque suppression est ensuite prouvée par étapes, le vérificateur de types puis les tests comparés un à un avec un passage d'avant toute suppression, par lots coupés en deux jusqu'à isoler celle qui casse, qui reste. Sans un test qui passe, rien n'est retiré. Celles qui ont besoin du réseau le disent avant de commencer. `--dry-run` montre le plan et le diff sans rien écrire ; `--rule ID` pour une seule règle. Ctrl-C l’arrête proprement (copies jetables et conteneurs supprimés, les commits déjà faits gardés sur la branche, code de sortie 130). Finit par la note avant et après, et les points de chaque règle. `ion repo update` passe les mêmes conversions après le modèle, sur place, laissées sans commit avec les changements du modèle pour relecture, fichiers gelés et gardés intacts. |
| `ion repo doctor [--fix]` | Diagnostic du poste (git, uv, gh connecté, pnpm, podman ou Docker — podman recommandé, sans root ni démon, Java, prek ou pre-commit, version d'ion-repo, plugin Claude, configuration) et du repo courant (version du modèle, crochet pre-commit, dépendances, venv déplacé avec son repo, `node_modules` en retard sur le lockfile, `backend/.env`, les rulesets GitHub « Protection main » et « Protection develop » : à regarder, avec `ion repo publish`, quand gh est connecté et qu'un manque, qu'il ne soit pas appliqué ou que GitHub refuse de les lister, un dépôt privé sur une offre sans rulesets ; avec `production=false`, aussi quand `main` porte plus que son commit initial ou que son ruleset laisse encore pousser l'admin) : ✓, ! à regarder ou ✗ bloquant, chaque fois avec la commande qui corrige. Ne modifie rien sans `--fix`. `--fix` liste ce qu'il sait réparer sans risque, demande une seule confirmation (`[y/N]`), puis l'applique : le crochet pre-commit ou son lanceur (prek) absent, le plugin Claude non activé (`ion repo install --machine`, quand Claude Code est là), ion-repo en retard sur sa dernière version (en dernier, jamais pour un outil installé depuis un dossier). Les autres gardent leur commande et leur lien ; une réparation qui échoue n'arrête pas les autres, et la commande échoue alors. Hors d'un terminal, rien n'est modifié. |
| `ion repo completion [bash\|zsh\|fish]` | Script de complétion shell (`bash` par défaut, `zsh`, ou `fish`) tiré des commandes et options d'ion-repo ; l'activer par `eval "$(ion-repo completion bash)"` dans `~/.bashrc`, `eval "$(ion-repo completion zsh)"` dans `~/.zshrc`, ou `ion-repo completion fish \| source` dans `~/.config/fish/config.fish`. |
| `ion repo open <url\|chemin> [--with NAVIGATEUR]` | Ouvre une page, un fichier ou un dossier sur le bureau de la personne (`open` sur macOS, `xdg-open` sur Linux, et sous WSL le navigateur Windows par défaut, l'explorateur pour un dossier via `wslpath -w`, ou `--with firefox` trouvé dans les clés de registre Windows `App Paths`) ; échoue sans rien ouvrir si un chemin local manque. |
| `ion repo status` | État des repos ion-repo du dossier de code : branche, arbre propre ou non, version du modèle (`v0.4.0 → v0.4.2` en retard), dérogations (`!` si l'une est échue), stack ; puis les règles dérogées, par nombre de repos. `--releases` affiche les commits en avance sur `main`, dernier tag, licence, `pypi_name`, déploiement et blocages de release. |
| `ion repo version` | Dans le dépôt d'ion-repo : dernière version publique, candidates (âge, repos qui les ont adoptées, prêtes à promouvoir), numéro de la prochaine et tickets du plan (`docs/backlog/`) qui restent avant elle. `ion repo version cut` : branche `release/vX.Y.Z`, ébauche de la note de version et numéros, puis (une fois la note relue) vérifie qu'`antoine-tena/ion-repo-rehearsal` se clone anonymement, contrôles, CI de GitHub attendue et, au vert seulement, tag `-rc.N` ; `ion repo version promote` : tag public sur la dernière candidate dont la CI est verte (`--urgent` saute la décantation et le repo adoptant), fusion dans `main` et `develop` (PyPI et GitHub Release suivent). |
| `charter` | Vérifie le repo contre son `charter.toml` (`charter --detail`, `charter --unverified`, `charter types`, `charter coverage`, `charter file <chemin>`, `charter versions`, `charter migrations [fichiers]`). |

`set` et `update` travaillent sur une branche, arbre propre ; les conflits entre le modèle et une
modification locale sont marqués dans le fichier (`<<<<<<<`). Relire, commiter, fusionner dans
`develop` (skill `repo:merge`, sans PR ni approbation à attendre).

Quand une version d'ion-repo plus récente est sortie sur le canal du poste, une commande tapée dans
un terminal finit par proposer de l'installer (GitHub interrogé au plus une fois par jour ; après
un non, la même version revient une semaine plus tard). Pas dans Claude Code, dont le début de
session pose la question, ni dans `ion repo doctor`, ni pour un outil installé depuis un dossier ;
`ION_REPO_NO_UPDATE_CHECK=1` la coupe.

`ION_REPO_ENGINE=ion-render` (expérimental, tant que la parité d'ion-render n'est pas prouvée) fait
rendre et mettre à jour le modèle par `ion-render`, alors requis dans le `PATH`, au lieu de Copier,
le défaut. Il refuse le modèle actuel (`_exclude` pas encore pris en charge) : laisser la variable
vide pour un vrai travail. Le questionnaire complet (`ion repo new --all-questions`) et les pièces des autres outils
Ion restent sur Copier.

`new`, `install`, `update` et `status` s'ouvrent sur une bannière : un four en pixel art, la
version d'ion-repo, la commande, le projet (envergure, stack) et son dossier. Hors terminal ou avec
`NO_COLOR` ou `--plain`, une seule ligne de texte à la place, sans couleur, roue animée, cadre ni symbole, comme hors terminal. `ion-repo` seul (ou `ion-repo --help`) ouvre l'écran
d'accueil : commandes par section et exemples ; `ion-repo <commande> --help` (ou `-h`) montre
les options d'une commande de la même façon (bannière, usage court
`ion repo new [options] [directory]`, arguments, options) ; `ion-repo --version` (ou `-V`, `-v`) donne
la version ; les étapes, succès, erreurs et le tableau de
`status` suivent la même palette pierre et feu, sans couleur hors terminal.
Chaque commande externe (`uv sync`, `pnpm install`, contrôles…) tourne derrière une roue animée
qui montre le temps écoulé et sa dernière ligne, puis laisse `✓ commande  durée` ; sa sortie complète n'apparaît
qu'en cas d'échec. Un bilan encadré clôt la commande : verdict, durée totale et durée de chaque
étape. `ION_REPO_VERBOSE=1 ion-repo …` rend la sortie complète des commandes.

Sans dossier, `ion repo new` demande le nom du projet et le crée dans le dossier courant.
Options de `new` : `--size`, `--type`, `--backend`, `--frontend`, `--podman`,
`--vps <utilisateur@adresse>`, `--name`, `--title`,
`--description`, `--owner`, `--team login1,login2`, `--language en|fr`, `--goal "<boussole>"`, `--prod-url <url>`,
`--no-github` (pas de dépôt GitHub),
`--no-install`, `--all-questions`, `--template <chemin ou URL>`. Au-delà des trois questions, ce qu'aucune option ne fixe prend sa valeur conseillée, sauf avec
`--all-questions`.

<p align="center">
  <img src="assets/ion-repo-grid.svg" alt="ion repo standard : les règles qu'ion-repo défend, par thème, chacune avec son niveau" width="680">
</p>
<p align="center"><i><code>ion repo standard</code> : les règles qu'ion-repo défend aujourd'hui ; <code>ion repo standard &lt;ID&gt;</code> en montre une en entier, comme dans le README.</i></p>

## Envergure

Deuxième question de `ion repo new`, après ce qu'on construit : « How big are the stakes? ». Quatre crans,
du plus petit au plus grand (avant kiln 0.4.10, `spark`, `ember`, `flame` et `blaze`, encore lus
et convertis par `ion repo update`) :

| Cran | Projet |
|---|---|
| `tiny` | un script, un outil perso, une analyse ponctuelle |
| `small` | une petite app ou un site, une ou deux personnes, peu d'enjeu (par défaut) |
| `medium` | une app en production, de vrais utilisateurs, plusieurs contributeurs |
| `large` | plusieurs équipes ou services, de gros enjeux |

L'envergure est écrite dans `.claude/rules/ion-repo/project.md` et règle les valeurs par défaut des
questions suivantes : à partir de `medium`, les conteneurs podman sont précochés. Elle se change
par `ion repo set size=…` et `ion repo status` l'affiche.

## Conseil de stack

Le type de projet choisit une stack, que l'on change par `--backend` et `--frontend` (ou
`--all-questions`), ou plus tard par `ion repo set backend=… frontend=…`.

| Type de projet | Backend conseillé | Frontend conseillé |
|---|---|---|
| Application complète (`app`) | Django + Django Ninja | Nuxt + Vue |
| API seule (`api`) | FastAPI | aucun |
| Site de contenu (`site`) | aucun | Astro |
| Tableau de bord de données (`dashboard`) | Données Python (polars, marimo, Plotly) | Streamlit |
| Analyse de données (`analysis`) | Données Python | aucun |
| Outil en ligne de commande (`cli`) | Outil Python (`cli` : argparse, commande installable) | aucun |
| App de bureau (`desktop`) | aucun : son cœur est en Rust | Tauri 2 + React (`tauri` : `frontend/src-tauri/`, installeurs Windows et macOS) |

Backends : `django`, `fastapi`, `data`, `cli`, `java`, `none`. Frontends : `nuxt`, `next`, `astro`, `vite-react`, `tauri`,
`streamlit`, `dash`, `none`. Toutes les combinaisons sont générées et vérifiées par les tests.

**Django et Nuxt : complets. Les autres : figés, entretenus.** Toutes les piles restent générées
et testées, mais les nouvelles règles du standard vont d'abord à Django et Nuxt, jusqu'à ce
qu'ils soient en haut du standard ; les règles universelles (CI, conteneurs, chaîne
d'approvisionnement, secrets) les notent toutes.

`java` n'est conseillé pour aucun type : Java 25 sans framework, construit par Maven via son
wrapper `./mvnw` (version et somme SHA-256 figées), tests JUnit 6, couverture JaCoCo, enforcer
qui refuse les versions dynamiques. `ion repo update` n'en monte pas les dépendances : les versions
du `pom.xml` se changent à la main.

## Déploiement sur un serveur à soi

`deploy=vps` (`ion repo new --vps root@<adresse>`, ou `ion repo set deploy=vps` plus tard), pour
un backend Django avec podman, ajoute une production éprouvée :

- `config/vps/` : pile de production (PostgreSQL et gunicorn, système de fichiers en lecture
  seule), Caddyfile (TLS automatique), script de bascule exécuté en root sur le serveur (une image
  par commit, migrations, retour arrière automatique si la nouvelle version ne répond pas),
  utilisateur `deploy` limité à cette commande, sauvegardes quotidiennes et d'avant bascule (copie
  restic hors du serveur en option, avec les seaux S3 ou R2 que liste `/opt/<nom>/backup.env`,
  lus avec une clé en lecture seule), test de restauration hebdomadaire, relance des conteneurs
  malades (unités systemd) ;
- `scripts/ops/` : `deploy-backend.sh` (`--dry-run`, `--rollback`) et `smoke-test.sh`, depuis le
  poste ; le serveur reçoit le code en bundle git, sans accès au dépôt ;
- `docs/operations/production.md` : préparation du serveur, déploiement, retour arrière,
  sauvegardes.

Un front Streamlit ou Dash sans API (backend `data` ou aucun) y a droit aussi, à sa mesure : son
image seule derrière Caddy (websockets compris), sonde `/_stcore/health` pour Streamlit, bascule et
retour arrière par `scripts/ops/deploy-frontend.sh`, sans base ni sauvegarde. Vercel reste
réservé à Nuxt.

Réglages : `vps_host`, `api_domain`, `vps_port`, `vps_db_port`, `site_url`, `deploy_branch` (par `ion repo set`). Quel
que soit le déploiement, l'image du backend Django sert gunicorn et ses fichiers statiques
(WhiteNoise) sans migrer au démarrage, et `/api/health` rend la version en service.

## Pièces des autres outils Ion

Le savoir d'un métier vit dans son outil (ion-host pour le serveur, ion-secure pour les
identifiants…), pas dans ion-repo ; un repo généré a pourtant besoin des skills et des fichiers de
cet outil. Décidé le 2 novembre 2026 (ion-repo#T-394), pour ion-host, ion-secure, ion-maintain et
tout outil à venir : **un outil livre sa pièce d'un projet comme ion-repo livre la sienne, en
modèle au format Copier dans le repo de l'outil, et `ion repo update` met à jour chaque pièce avec
le même moteur.**

- **Skills** : du catalogue de l'outil, jamais de celui d'ion-repo. Le `.claude/settings.json`
  généré ajoute le repo de l'outil comme catalogue, à sa branche par défaut puisque le `main` d'un
  outil n'a pas de catalogue ou garde l'ancien, et active son plugin sous la condition qui amène sa
  pièce : `deploy=vps` donne `host@ion-host`, un site ou une app (`frontend` nuxt, next, astro, vite-react ou tauri)
  `design@ion-design`, dans les repos du studio (`owner`, ces outils étant privés)
  `words@ion-words` et `media@ion-media`, et dans les sites d'`emberstudio-fr` `deal@ion-deal`. Un
  repo qui garde son propre fichier de réglages (`kept`)
  reçoit aussi ces plugins par `ion repo update` : des ajouts seulement, ses entrées restent.
- **Fichiers** : le repo de l'outil porte un `copier.yml` à sa racine (`_subdirectory: piece`,
  `_answers_file: .copier-answers.<outil>.yml`) et le dossier `piece/`. `ion repo new` rend
  chaque pièce après le modèle, `ion repo update` met chacune à jour après lui, fusion à trois
  voies et conflits dans les fichiers comme pour le modèle ; fichiers gelés et gardés épargnés
  de même.
- **Réponses** : `.copier-answers.yml` reste la seule source. ion-repo passe toutes ses réponses
  à chaque pièce (une pièce lit `title`, `vps_host`… sans les demander) ; le fichier de réponses
  d'une pièce ne garde que sa révision et ses propres questions. Une pièce lit ces réponses sans
  les déclarer : une question `when: false` est cachée, et la mise à jour de Copier rend la
  nouvelle version sans elle (`{{ name }}-heal.timer` rendu `-heal.timer`, celui du projet
  supprimé). Au terminal, `ion repo new` pose les questions de chaque pièce qu'il amène après les
  siennes (`--defaults` et hors d'un terminal gardent les défauts ; `--data <outil>.<question>=…`
  y répond sans demander). `ion repo set <outil>.<question>=<valeur>` écrit la réponse dans
  `.copier-answers.<outil>.yml` et relance la mise à jour de cette pièce, validée par le
  `validator` propre de la pièce (une valeur refusée laisse le fichier tel quel). `ion repo update`
  garde les réponses posées ; une nouvelle question de la pièce prend son défaut et est nommée
  dans la note de la mise à jour. Chaque pièce suit les versions de son outil (dernier tag,
  candidates sur le canal `beta`), sa révision à part de celle d'ion-repo.
- **Sur le serveur** : ce qu'un outil installe sur un serveur (unités systemd, scripts lancés en
  root) est quand même rendu dans le repo, relu et commité ; la commande de l'outil l'y porte au
  déploiement. Rien ne vit seulement sur le serveur.
- **Une table** : quel outil amène une pièce, son catalogue, son plugin, le repo de son modèle et
  la condition sont écrits une fois dans ion-repo (`pieces` dans `copier.yml`), lus par les
  réglages et par `ion repo new` et `ion repo update` ; un outil sans modèle encore (ion-host
  tant que son repo est privé) n'y amène que son plugin.
- **Une pièce qui quitte ion-repo pour son outil** : la première version de l'outil rend les
  fichiers déplacés octet pour octet comme la dernière d'ion-repo ; les améliorations viennent
  aux suivantes. Copier supprime un fichier que le modèle a retiré, même modifié par le projet :
  la version d'ion-repo qui les retire livre donc une conversion. `ion repo update` remet les
  fichiers déplacés tels que le projet les avait, pose la pièce de l'outil sans écraser un
  fichier et écrit son fichier de réponses ; la version suivante de l'outil fusionne ensuite à
  trois voies. Une skill déplacée garde son renvoi, et la mise à jour réécrit son ancien nom là
  où le projet le cite (comme `/vps:deploy` devenu `/host:deploy`).
- **Outils privés** : les repos des outils Ion sont privés aujourd'hui. ion-repo, public, ne
  nomme le repo d'un outil que dans les repos qui utilisent sa pièce ; une machine qui ne peut pas
  le récupérer reçoit une note (le repo injoignable, et `gh auth login`, `gh auth setup-git` avec
  un compte qui le lit) et le reste de la mise à jour, les fichiers de la pièce laissés en l'état ;
  git n'y demande jamais de mot de passe. Les fichiers d'une pièce ne quittent le modèle d'ion-repo qu'une fois le repo de leur
  outil public, pour que `deploy=vps` marche pour tous ; une skill peut partir avant, une skill
  absente ne casse aucun fichier.
- **ion-render** : rien de neuf en nature. Une pièce est une requête de plus de son contrat
  (modèle, révision, réponses, destination) ; il lui faut le nom du fichier de réponses en
  entrée, des réponses passées sans être enregistrées, et son mode adoption pour poser une pièce
  sans écraser.

Écartées : ion-repo qui porte les fichiers des outils dans son propre modèle (le métier resterait
dans ion-repo, le contenu d'un outil privé arriverait dans un modèle public, chaque correctif
attendrait une version d'ion-repo) ; et chaque outil qui écrit ses fichiers par une commande à lui
(`ion host render` : un second moteur de mise à jour par outil, sans fusion à trois voies,
conflits, fichiers gelés ni ion-render, et un second endroit pour les réglages du projet).
Prouvé sur une copie (ion-repo-sandbox) : la pièce `heal` d'ion-host (`config/vps/heal.sh` et ses
unités systemd) sortie d'une copie du modèle d'ion-repo vers une copie d'ion-host ; un projet
généré avant, son `heal.sh` modifié à la main, a passé la passation avec cette modification et
son fichier de réponses, puis a reçu la version suivante d'ion-host fusionnée avec elle. Rejoué
par le code que lance `ion repo update` (ion-repo#T-418, `pieces.py`, `pieces-T-418/`), avec en plus une machine sans accès au
repo privé d'ion-host : une note, l'arbre intact.

## Front sur Vercel

`frontend_deploy=vercel` (front Nuxt, `ion repo set frontend_deploy=vercel`) ajoute
`scripts/ops/deploy-frontend.sh` : `vercel --prod` envoie les fichiers du poste, le script ne
l'autorise que depuis `develop` à jour avec `origin`, front sans modification locale et CI verte
(`SKIP_CI=1` en cas d'urgence). Le projet Vercel se lie une fois par `vercel link`.

## Mises à jour des dépendances

`ion repo update` fait des mises à jour compatibles : uv reste dans les bornes du `pyproject.toml`
(même version majeure), pnpm ne monte que les dépendances qui gardent leur majeure et annonce les
autres. `ion repo update --major` relève les bornes à la dernière version, prend les dernières
versions pnpm et met à jour les crochets pre-commit. Les contrôles suivent toujours : une montée
qui casse quelque chose est signalée avant le commit. Entre deux mises à jour, Dependabot propose
chaque semaine les nouvelles versions, une fois passés 7 jours de quarantaine ; les workflows de
ion-repo n'avancent que par `ion repo update`, qui convertit ce qui change avec eux.

## Versions

ion-repo numérote ses versions `vMAJEUR.MINEUR.CORRECTIF`, comme Claude Code : en 0.x, chaque
version monte le correctif, changements cassants compris (`0.4.1 → 0.4.2`), signalés en tête de
leur note et convertis par `ion repo update` ; la mineure ne monte que pour une étape
(`ion repo version --minor`). À partir de 1.0, semver strict.
Le travail s'intègre dans `develop` ; `main` ne reçoit que des versions.

- **Candidate** (`v0.4.2-rc.1`) : tirée de `develop` sur une branche `release/v0.4.2`, avec son
  entrée en tête de [`CHANGELOG.md`](../CHANGELOG.md). Seuls les postes au canal `internal` la
  suivent (`ion repo set channel=internal`). Le canal `beta`, pour le développement d'ion-repo, lit le
  checkout en direct (`uv tool install --editable`) : une fusion dans `develop` y est aussitôt,
  ses dépendances aussi (quand le `pyproject.toml` du checkout en demande une version absente,
  la commande suivante réinstalle l'outil depuis le checkout, puis s'exécute).
- **Promotion** (`v0.4.2`) : une fois la candidate rodée, sur des faits : CI verte, 24 heures
  depuis son tag et au moins un repo du poste mis à jour vers elle ; 2 heures sans repo exigé
  pour une candidate de correctifs seuls. Le même commit est tagué et fusionné
  dans `main`. `ion repo version` montre les candidates, leur âge, qui les a adoptées, lesquelles
  sont prêtes et le numéro de la prochaine.
- **Clients** : ils se mettent à jour à chaque version, correctif compris. Le hook de début de
  session propose l'outil puis le repo ; `ion repo update` applique la version, montre ses
  nouveautés et fait avancer la version (SHA et tag) à laquelle le `ci.yml` du repo cite les
  workflows d'ion-repo.
- **Outil** : `uv tool install git+https://github.com/antoine-tena/ion-repo@<tag>` prend une version
  promue ou une candidate ; le workflow `pypi.yml` ne fait que
  la GitHub Release du tag (ni PyPI ni tap Homebrew, ion-repo#T-482) ; `kiln-cli` et `keramos-kiln` ont eu leur dernière version à v0.4.11 : installé par uv, chacun installe `ion-sh` et `ion-repo` à son premier lancement, se retire et déplace le catalogue Claude Code ; un échec le laisse en état de marche et affiche la commande qui termine ;
  `ion repo status` dit de quelle version part chaque repo (`v0.4.0 → v0.4.2`), la bannière celle
  de l'outil (`v0.4.2 +3 · abc1234` : trois commits après v0.4.2, installé depuis un dossier).
  Seule une version met un repo à jour : un outil qui n'en est pas une (un dossier en avance sur
  son tag ou modifié, une branche) est refusé par `ion repo update`, `ion repo new` et `ion repo adopt`, qui
  donnent la commande d'installation de la version ; pour essayer le code d'ion-repo sur un repo
  jetable, `ION_REPO_TEMPLATE=<dossier d'ion-repo>`.

<p align="center">
  <img src="assets/ion-repo-update.svg" alt="ion repo update : un cadre qui liste les nouveautés de chaque version traversée, lues dans le journal d'ion-repo" width="680">
</p>
<p align="center"><i>Ce que montre <code>ion repo update</code> en traversant une version, lu dans le journal d'ion-repo.</i></p>

## Faire évoluer le modèle

Modifier `template/` sur une branche, puis la fusionner dans `develop` : les projets le
reçoivent à la version suivante, par `ion repo update` (le hook de début de session le propose).
Pour essayer un modèle pas encore publié : `ION_REPO_TEMPLATE=~/code/kiln ion repo new …`.

Depuis un projet, un défaut d'ion-repo remonte ici ([REPORT-TO-ION-REPO] de la charte générée), par
le skill `repo:report` :

- **pull request** vers `develop` quand la correction est claire et localisée, depuis un fork :
  ion-repo n'appartient qu'à antoine-tena, seul à y écrire et à fusionner ;
- **issue** quand il faut trancher entre plusieurs voies, ou qu'on ne sait pas corriger. Dans le
  doute, l'issue d'abord : une PR sur un choix pas encore fait risque d'être refaite.

Le skill vérifie d'abord qu'ion-repo est à jour et que personne ne l'a déjà signalé, rédige en
anglais sans rien de privé du projet, et ne publie qu'avec l'accord explicite de l'utilisateur :
c'est public, sous son compte GitHub.

Dans `template/`, seuls les fichiers en `.jinja` sont interprétés ; un dossier
`{% if … %}nom{% endif %}` n'existe que si la condition tient ; les questions sont dans
[`copier.yml`](../copier.yml) et les macros partagées (chaînes Python au format de ruff) dans
[`macros.jinja`](../macros.jinja).

```sh
uv run pytest            # chaque stack se génère en fichiers valides
uv run ruff check . && uv run mypy src tests
```

## Moteur de charte

`src/ion_repo/charter/` lit le `charter.toml` à la racine du repo. Interdictions (`[bans]` :
`django-signals`, `logging`, `django-migrations`, `constant-time`, `personal-data`, `vue-style`,
`audit-references`, `forbidden-files`, `identical-copies`, `compose-profiles`, `adblock-names`
([ADBLOCK-NAMES] : `id`, classe ou ancre masqués par les bloqueurs de publicité),
`forbidden-tools` : jamais pip ni docker, ni leurs fichiers, `stack-versions` [VERSIONS] : une version par composant
(Python, Node.js, PostgreSQL, Redis), la même dans les Containerfiles, compose, CI, `.nvmrc`,
`.python-version`, `engines` et le tableau de `docs/versions.md`, rejoué avant chaque commit par
`charter versions`), cliquets et planchers
(`[ratchets]`, `[floors]` : `file-size`, `instructions-size` [CONTEXT-SIZE] : un `CLAUDE.md` de 10 000 octets au plus, `long-routes`, `django-locks`, `occurrences`,
`test-density`, `constant-names`, `constant-units`, `constant-homonyms`), `[types]` (mypy en
cliquet) et `[coverage]` (planchers de pytest-cov) ;
paramètres dans la docstring de chaque règle. Règle propre à un repo : un module listé dans
`local_rules`, avec `check(repo, params) -> list[str]`. La liste des règles non vérifiées
(`scripts/ci/unverified-rules.txt`) est recalculée par ion-repo à chaque `set` et `update`.

Dérogations : `waivers.toml` à la racine du repo (jamais réécrit par ion-repo) écarte une
règle de tout le repo ou de certains chemins (`[[waiver]]` : `rule`, `paths`, `reason`, `by`,
`since`, `until`, `renewals`). Une semaine au plus la première fois, puis un mois, trois mois,
six mois à chaque renouvellement ; `until = "never"` pour un écart permanent, toujours affiché.
`charter` liste les dérogations actives, prévient dans la seconde moitié de la période, et
échoue sur une dérogation échue, mal formée, qui ne vise plus rien, ou qui porte sur une règle
non dérogeable (`PERSONAL-DATA`, `SECRETS`, `NO-COMMIT-ON-MAIN`, `LOCKED-DEPENDENCIES`).
Une dérogation `file = "…"` (au lieu de `rule`) fige un fichier généré : `ion repo update` et
`ion repo set` n'y touchent plus, et `ion repo update` montre ce qu'ion-repo y a changé entre les deux
versions, à reporter à la main ou à reprendre en levant la dérogation.

```toml
[[waiver]]
rule = "FILE-SIZE"
paths = ["backend/app/import_x/*.py"]
reason = "module repris tel quel du projet X, découpage prévu au acme-shop#T-31"
by = "antoine"
since = 2026-10-16
until = 2026-10-23
```

## Flotte de sites

`ion repo new <nom> --fleet` crée un seul dépôt pour de nombreux petits sites Astro, au lieu d’un
dépôt par site : un verrou, une CI, une clé de lecture, un `ion repo update`.

| Chemin | Contenu | À qui |
|---|---|---|
| `core/fleet.toml` | Les valeurs de `case`, les `formula` avec le poids permis par chacune, les hôtes permis et les traceurs | à la flotte, jamais réécrit |
| `core/package.json` | La version du cœur | à la flotte |
| `core/components/`, `core/styles/` | Ce que tous les sites partagent | à la flotte |
| `core/templates/site/` | Le site de départ, copié dans `sites/<slug>/` | à la flotte |
| `core/tooling/`, `core/config.mjs`, `package.json` | Construction, contrôles, dépendances | à ion-repo, tenus à jour par `ion repo update` |
| `sites/<slug>/` | Un site : `site.toml`, `src/`, `public/` | au site |

`site.toml` porte `slug` (le nom du dossier, et du Worker Cloudflare), `formula`, `case`,
`languages` (la première servie à la racine, les autres sous `/<code>/`), `core` (la version
courante du cœur, ou une plus ancienne qui a son tag git), `studio` (une adresse en `https://`)
et `url` (l’adresse publique du site, passée à Astro comme `site` : les liens canoniques et les
images de partage absolues en viennent ; un site sans adresse encore s’en passe). Aucune commande
n’ajoute un site : l’outil qui en crée un copie le squelette et écrit son `site.toml`.

Chaque site est contrôlé : `site.toml`, `astro check`, la construction, le poids de chaque page
(ce qu’elle charge à l’ouverture : texte compressé, images et polices telles quelles, images
différées et polices d’autres alphabets exclues), aucun traceur (aucun autre hôte que les permis
et le `studio` du site, aucun traceur connu nommé dans un script ; un appel construit par un
script à l’exécution n’est pas vu), et chaque page dans chaque langue. `ion repo check` les lance
sur les sites que la branche a modifiés ; un changement de `core/` (hors site de départ) ou du
verrou touche tous les sites, comme `--all`. `pnpm dev <slug>` lance un site, `pnpm build <slug>`
le construit dans `sites/<slug>/dist` avec son `wrangler.jsonc`.

**Cœurs plus anciens.** Chaque version du cœur porte un tag `core-vX.Y.Z` : `pnpm core:tag` tague
HEAD de la version de `core/package.json` (une fois par version, rien n’est poussé :
`git push origin core-vX.Y.Z`). Un site dont `core` est une version taguée plus ancienne que la
courante y reste. Il est construit à part, avec `core/`, `package.json`, le verrou et les autres
fichiers de la racine de ce tag, installés une fois par tag sous `.fleet/` (ignoré par git), à
côté du dossier du site tel qu’il est aujourd’hui ; le `dist` revient dans `sites/<slug>/dist`.
Les contrôles, leurs budgets et `core/fleet.toml` restent ceux d’aujourd’hui. `pnpm build`,
`ion repo check` et `ion repo check --site` le font d’eux-mêmes ; `pnpm dev` refuse un site épinglé.
Un `core` qui n’est ni la version courante ni un tag fait échouer le contrôle de `site.toml` et
nomme le tag qu’il lui faut. `ion repo check` ne recontrôle plus les sites épinglés quand le code
partagé (`core/` hors site de départ, `core/tooling/` et `core/fleet.toml` à part) ou le verrou
change ; un changement de `core/tooling/` ou de `core/fleet.toml` touche toujours tous les sites,
puisque les contrôles sont ceux d’aujourd’hui. Le `ci.yml` généré récupère les tags (entrée
`fetch_tags` de `pnpm.yml`).

**Quitter la flotte.** `pnpm export:site <slug> <dossier>` écrit le même assemblage dans un dossier
autonome : le site, le cœur auquel il est épinglé (son tag, ou le cœur d’aujourd’hui) avec le
verrou de ce cœur et un `.gitignore`, rien des autres sites. `pnpm install`, puis
`pnpm build <slug>`, y construit le même `dist`.

La flotte se choisit à la création du dépôt : sa pile ne change pas avec `ion repo set`.

`ion repo preview --site <slug>` construit un site (cœur épinglé compris), puis lance `wrangler
versions upload --name <slug> --preview-alias <alias>` avec le wrangler de la flotte : une version
du Worker avec sa propre adresse, sans toucher à la production (jamais `wrangler deploy`). L’alias
est le nom de la branche rendu valide pour Cloudflare, suivi d’une courte empreinte : le même à
chaque lancement, un par branche. Le Worker doit déjà exister (une version ne le crée pas) et avoir
ses adresses d’aperçu (Preview URLs) activées. Wrangler s’authentifie seul, par `wrangler login` ou
`CLOUDFLARE_API_TOKEN` dans le shell : ion-repo ne lit, ne garde et n’affiche aucun jeton. Avec
`--json`, la sortie standard ne porte que `{"slug": "<slug>", "address": "https://…"}`, et les
sorties de la construction et de wrangler vont sur la sortie d’erreur, la dernière ligne disant ce
qui a échoué. Codes de retour : 0, 2 pour un site inconnu, 1 si la construction ou l’envoi échoue.

## Workflows réutilisables

ion-repo est public : ses workflows servent à n'importe quel dépôt, quel que soit son compte
(`uses: antoine-tena/ion-repo/.github/workflows/<nom>.yml@<tag>`, au tag exact d'une version). Jamais pip ni docker : uv pour
Python, podman pour les conteneurs (bases de test comprises), podman-compose installé par uv.

| Workflow | Rôle |
|---|---|
| `django.yml` | Backend Django : ruff, `charter types`, migrations manquantes, migrations appliquées à une base vide, pytest (schéma construit depuis les modèles) et couverture, contre PostgreSQL et Redis lancés par podman. |
| `python.yml` | Tout projet uv (FastAPI, données, Streamlit, Dash) : ruff, mypy, pytest avec un plancher de couverture ; PostgreSQL en option. |
| `maven.yml` | Backend Java : `./mvnw verify` (compilation stricte, JUnit, plancher de couverture JaCoCo) sur un JDK Temurin. |
| `pnpm.yml` | Front pnpm (Nuxt, Next.js, Astro, Vite + React) : scripts de `package.json` dans l'ordre ; pnpm pris dans `packageManager` ; `fetch_tags` récupère aussi les tags git (une flotte construit un site épinglé à un cœur plus ancien depuis son tag) ; `manager: npm` pour un repo adopté verrouillé par `package-lock.json` (`npm ci`, `npm run`). |
| `tauri.yml` | App Tauri, construite nativement sur les runners Windows et macOS : rustfmt, Clippy, `cargo test` sur tout le workspace, les mêmes tests sur Linux à côté, puis les installeurs (`.msi`, `.exe`, `.dmg`) en artefacts ; Rust pris dans `rust-toolchain.toml`. Avec l'entrée `linux_sidecar_bin` (réglage du même nom, `ion repo set linux_sidecar_bin=<binaire>`, vide par défaut), un job Linux compile d'abord ce binaire du cœur Rust en musl et chaque installeur l'embarque dans `src-tauri/resources/`. |
| `charter.yml` | Règles de `charter.toml`. |
| `security.yml` | `uv audit`, `pnpm audit` et OSV-Scanner pour un projet Maven et chaque `Cargo.lock`. |
| `secrets.yml` | Secrets commités (gitleaks, version figée et vérifiée). |
| `api-contract.yml` | `openapi.json` et types du front à jour du code ; aucune route cassée par rapport au schéma de la production (`breaking-base`, `main` par défaut, vide pour sauter ; oasdiff lancé par podman, réglé par `oasdiff-levels.txt` (sévérités) et `oasdiff-ignore.txt` (ruptures acceptées) à la racine du projet). |
| `infra.yml` | Images (`podman build`), actionlint, shellcheck, Caddyfile, compose (podman-compose). |
| `sbom.yml` | Nomenclatures CycloneDX du back et du front. |
| `mutation.yml` | Tests par mutation (mutmut), jamais bloquants. |
| `vercel.yml` | Déploiement du front sur Vercel. |
| `bot.yml` | ion-repo-bot : `ion repo update` et `ion repo fix` en une pull request tenue à jour (ci-dessous). |
| `score.yml` | Sur chaque pull request, ce qu'elle change à la note de `ion repo score`, en commentaire. |

`charte.yml`, `securite.yml` et `contrat-api.yml`, leurs noms d'avant 0.4.0, renvoient aux
nouveaux.

Actions : `actions/charter` (installe ion-repo et `charter` ; `actions/charte` y renvoie), `actions/services` (PostgreSQL et Redis
par podman, `DATABASE_URL` et `REDIS_URL` posées).

### ion-repo-bot

Les correctifs du standard Ion en une pull request, à intervalle régulier (« Dependabot pour vos
méthodes »). À coller dans n'importe quel dépôt :

```yaml
# .github/workflows/ion-repo-bot.yml
name: ion-repo-bot
on:
  schedule:
    - cron: "0 6 * * 1"
  workflow_dispatch:
permissions:
  contents: read
jobs:
  bot:
    permissions:
      contents: write
      pull-requests: write
    uses: antoine-tena/ion-repo/.github/workflows/bot.yml@v0.4.17
    secrets:
      token: ${{ secrets.ION_REPO_BOT_TOKEN || secrets.KILN_BOT_TOKEN }}  # optional, see below
```

Chaque passage repart du dernier commit de la branche par défaut sur la branche `ion-repo/bot` :
`ion repo update` dans un repo ion-repo, puis `ion repo fix`, chaque commit prouvé, et une seule pull request
tenue à jour avec la note avant et après et le pourquoi de chaque commit ; fermée quand il n'y a
plus rien à proposer. Le piège : une pull request ouverte avec `GITHUB_TOKEN` ne lance pas la CI
du dépôt. Créez un [jeton à portée fine](https://github.com/settings/personal-access-tokens/new)
limité à ce dépôt, *Contents*, *Pull requests* et *Workflows* en lecture et écriture, et
enregistrez-le dans le secret `ION_REPO_BOT_TOKEN` (ou le jeton d'une GitHub App ; `KILN_BOT_TOKEN`
reste lu). Sans lui, ion-repo-bot
tourne quand même, mais `GITHUB_TOKEN` ne peut jamais pousser `.github/workflows/` : les commits
qui y écrivent sont laissés de côté et nommés dans la pull request, et le dépôt doit l'autoriser
dans *Settings*, *Actions*, *General* : « Allow GitHub Actions to create and approve pull
requests ». `score.yml`, appelé `on: pull_request`,
commente sur chaque pull request ce qu'elle change à la note (les règles qu'elle ferme et ouvre) ;
celle d'un fork l'a dans le résumé de l'exécution seulement. Dans un repo généré :
`ion repo set update_bot=weekly` (ou `monthly`).

## CI rejouée sur le poste

Pour un dépôt dont la CI GitHub ne tourne pas (forfait épuisé, Actions coupées), `ion repo ci <commit>`
la rejoue sur le poste, depuis le même `ci.yml` :

- le commit est extrait dans un worktree détaché hors du dépôt (`~/.cache/ion-repo/ci/`), les
  dépendances installées depuis les verrous (`uv sync --locked`, `pnpm install --frozen-lockfile`) ;
- chaque job qui appelle un workflow d'ion-repo (`django`, `api-contract`, `charter`, `pnpm`,
  `security`) est rejoué avec ses paramètres `with:`, contre un PostgreSQL et un Redis jetables
  (podman ou Docker, podman en premier, ports libres) ; un job écrit dans le projet l'est s'il ne fait que des `run:` ;
- le back (pytest) tourne à côté du reste ; un journal par job dans `~/.cache/ion-repo/ci/logs/`,
  et la durée de chaque job gardée par dépôt dans `~/.cache/ion-repo/ci/durations/` ;
- le verdict part en note git (`refs/notes/ci`) poussée sur origin. Sa première ligne,
  `ion-repo ci: success`, est ce que `scripts/ops/lib/green-ci.sh` accepte avant un déploiement
  (écrite `kiln ci: …`, l'ancien nom, tant que le script du dépôt ne lit que celui-là) ; la
  note liste aussi les jobs **non rejoués** (services propres au job, `sbom`…). Un workflow
  d'ion-repo non rejoué donne un verdict `failure`, sauf `sbom`, qui ne peut pas échouer.

`--skip <job>` écarte un job (noté dans le verdict), `--no-push` garde la note en local,
`--keep` laisse le worktree pour enquêter. Avec `git config statusline.ci local`, la status
line affiche ce verdict pour la branche d'intégration. Pendant qu'un `ion repo ci` tourne dans le
repo, il imprime après chaque étape et au moins chaque minute sa progression (`NN % · ~MM min left`
d'après les durées précédentes, voies parallèles comptées par la plus longue, ou étapes faites sur
le total au premier passage), `ion repo ci status` affiche cette même ligne pour l'exécution en
cours (fichier `.pid`), et la status line affiche `CI 42%`, lue dans
`~/.cache/ion-repo/ci/<repo>-<commit>.progress` qu'il réécrit après chaque étape et efface à la fin.
`ion repo ci` ne tourne plus à chaque fusion dans `develop` : seulement sur la branche
`release/vX.Y.Z` d'une version (skill `repo:release`), dont le verdict vaut pour le commit de fusion
dans `main` (mêmes fichiers). Entre deux versions, seuls les linters rapides tournent, sur les
fichiers modifiés ; la CI de GitHub (`ci.yml`) ne se déclenche que sur les branches `release/**`.
