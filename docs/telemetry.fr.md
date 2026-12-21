# Télémétrie

ion-repo collecte des comptages anonymes de commandes **uniquement si vous l'activez explicitement (opt-in)**.

## Fonctionnement de l'opt-in

- Demandé une seule fois, à `ion repo install` ou à la première commande interactive, avec **« non » (`off`) par défaut**.
- Modifiable à tout moment : `ion repo set telemetry=on` ou `ion repo set telemetry=off` (enregistré dans `~/.config/ion-repo/config.toml`).
- `ION_REPO_NO_TELEMETRY=1` et `CI=true` ne demandent rien et n'envoient jamais.
- L'envoi utilise un timeout court (1 s) et échoue silencieusement hors ligne.

## Champs envoyés

Chaque événement est envoyé en POST JSON vers PostHog Cloud EU (`https://eu.i.posthog.com/capture/`) avec `event = "ion_repo_command"` :

| Champ | Exemple | Détail |
|---|---|---|
| `distinct_id` | `c8f2…` | UUID v4 aléatoire généré à chaque événement ; aucune corrélation ni identité. |
| `properties.version` | `0.4.17` | Version installée d'`ion-repo` (sans chemin local). |
| `properties.command` | `check` | Nom de la sous-commande uniquement (jamais les arguments ni les options). |
| `properties.outcome` | `ok` | `ok`, `error` ou `interrupted`. |
| `properties.duration_ms` | `412` | Durée d'exécution en millisecondes. |
| `properties.os` | `linux` | Famille d'OS (`linux`, `wsl`, `macos` ou `windows`). |
| `properties.stack` | `django+nuxt` | `<backend>+<frontend>` dans un dépôt, ou `none` hors dépôt. |

**Jamais envoyé :** chemins de fichiers, noms de dépôts, remotes git, contenu de fichiers, arguments de commande, cookies, noms de machine, noms d'utilisateur ou tout identifiant persistant.

## Choix du service (avec sources)

ion-repo utilise **PostHog Cloud EU** (`eu.i.posthog.com`, Francfort, Allemagne), sans serveur propre à maintenir :

- **Hébergement en UE :** PostHog Cloud EU héberge et traite les événements à Francfort, Allemagne ([PostHog EU Cloud](https://posthog.com/docs/privacy/gdpr-compliance)).
- **Palier gratuit :** 1 000 000 d'événements Product Analytics par mois gratuits ([PostHog Pricing](https://posthog.com/pricing)).
- **Open source et API HTTP simple :** cœur MIT/FOSS, point d'entrée JSON `/capture/` appelé avec la bibliothèque standard Python (`urllib.request`), aucune dépendance ajoutée à `ion-repo`.
- **Alternatives écartées :**
  - *Aptabase EU* : open source et hébergé en UE, mais son palier gratuit est limité à 20 000 événements/mois ([Aptabase Pricing](https://aptabase.com/pricing)).
  - *Axiom* : volume généreux, mais son plan gratuit Personal restreint les déploiements aux États-Unis ([Axiom Limits](https://axiom.co/docs/reference/limits)).
