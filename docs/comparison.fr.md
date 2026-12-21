# Comparaison d'ion-repo score

`ion repo score` mesure les pratiques d'ingénierie sur une grille sourcée de 43 règles adoptées,
puis associe la note à des corrections automatiques et à une feuille de route pour Claude Code.
D'autres outils mesurent d'autres facettes du même dépôt. Aucun ne remplace les autres ; chacun
voit ce qu'`ion-repo` ne regarde pas.

## Côte à côte

| Outil | Ce qu'il voit | Ce qu'il ne voit pas | Corrections automatiques | Comment il tourne |
|---|---|---|---|---|
| **ion repo score** | Pratiques au niveau du dépôt : chaîne d'approvisionnement, CI, conteneurs, tests, typage et sécurité Django/Vue | SAST profond multi-langages, CVE à l'exécution, santé communautaire ; stacks hors grille | `ion repo fix` commit règle par règle, prouvé face à vos contrôles ; `--roadmap` confie le reste à Claude Code | CLI locale, sans jeton ni compte |
| **OpenSSF Scorecard** | Chaîne d'approvisionnement sur GitHub (actions épinglées, droits des jetons, protection des branches, mises à jour, politique de sécurité) | Normes de code, configuration des tests, durcissement des conteneurs, sécurité des frameworks, dépôts hors GitHub | Aucune (contrôles en lecture seule) | Action GitHub ou CLI, jeton API GitHub pour les réglages |
| **SonarQube** | SAST profond, bogues, dette, complexité, duplication et couverture sur ~30 langages | Épinglage de CI, Dependabot, durcissement des conteneurs, ordre aléatoire des tests, structure du dépôt | Corrections rapides dans l'IDE et suggestions IA ; ne réécrit pas CI, Docker ou le projet | Serveur auto-hébergé ou SonarCloud, jeton requis |
| **Codacy** | Agrégateur hébergé de linters, complexité, duplication et couverture sur les PR | Hygiène de la chaîne d'approvisionnement, durcissement des conteneurs, configuration sécurité des frameworks | Commentaires de PR et quelques suggestions | SaaS hébergé, intégration GitHub/GitLab |
| **DeepSource** | Analyse statique sur les principaux langages, bogues et anti-patrons | Épinglage des workflows CI, durcissement des conteneurs, règles du dépôt et dérogations datées | PR de correction sur le code | SaaS hébergé ou serveur entreprise |
| **Snyk** | CVE des dépendances (SCA), CVE des images de conteneurs, IaC et SAST | Pratiques d'ingénierie (tests mélangés, typage strict, épinglage CI, crochets pre-commit) | PR de mise à jour pour les dépendances vulnérables | CLI ou SaaS, compte et jeton pour l'analyse complète |
| **repolinter** | Présence des fichiers de gouvernance open-source (README, LICENSE, CONTRIBUTING, CODE_OF_CONDUCT) | Tout ce qui touche au code, aux tests, à la CI, aux conteneurs, aux dépendances et à la sécurité | Aucune (rapport seul) | CLI locale |
| **Métriques CHAOSS** | Santé de la communauté open-source (diversité des contributeurs, facteur d'autobus, réactivité sur PR et issues) | Pratiques techniques, code, CI, conteneurs et sécurité | Aucune (mesure) | GrimoireLab / Augur sur l'historique du dépôt |

## Ce que chaque outil voit mieux

- **Snyk** maintient une base de vulnérabilités profonde pour les dépendances et les images de base. `ion-repo` vérifie qu'un audit des dépendances tourne en CI, pas les CVE elles-mêmes.
- **SonarQube, Codacy et DeepSource** mènent une analyse statique profonde dans les fichiers source sur des dizaines de langages. `ion-repo` vérifie que les linters et le typage strict sont configurés et branchés en CI, et leur laisse l'analyse ligne par ligne.
- **OpenSSF Scorecard** analyse les dépôts GitHub publics à grande échelle et publie une note publique. `ion-repo` s'aligne sur ses contrôles de chaîne d'approvisionnement (et passe Scorecard sur lui-même), puis ajoute les règles de langage, de tests et de conteneurs.
- **repolinter** vérifie les fichiers de gouvernance open-source selon les standards du TODO Group.
- **CHAOSS** mesure si la communauté autour d'un dépôt est saine et durable, ce qu'aucun contrôle statique des fichiers ne peut dire.

## Ce qu'ion-repo ajoute

1. **Les pratiques entre le dépôt et le code.** La plupart des outils inspectent soit les lignes de code (SAST), soit les métadonnées GitHub. `ion-repo` vérifie la couche entre les deux : actions CI épinglées, jetons en lecture seule, délai de mise à jour Dependabot, conteneurs non-root en lecture seule, tests mélangés, options de typage strict et réglages de sécurité Django/Vue, chaque règle sourcée et datée (`ion repo grid`).
2. **Des corrections prouvées face à vos propres contrôles.** `ion repo fix` ferme les écarts mécaniques sur une branche, un commit par règle, sans clé API ni jeton. Chaque commit passe la suite de lint, de typage et de tests du dépôt avant et après ; une correction qui casse un contrôle est mise à l'écart sur sa propre branche avec son journal.
3. **Un passage structuré vers Claude Code.** Les écarts qui demandent du jugement (ajouter des tests, refactorer, corriger une migration) ne se ferment pas par script. `ion repo score --roadmap` les confie à Claude Code avec les fichiers et lignes exacts, et `/repo:modernize` les ferme un commit par règle, chacun prouvé fermé par `ion repo score --rule`.
