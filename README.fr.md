# CASUD — Collecte des déchets

[![Ouvrir dans Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Estcool9&repository=casud-home-assistant&category=integration)
[![Ouvrir dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Estcool9&repository=casud-home-assistant&category=integration)

[English](README.md) · **Français** · [Versions](https://github.com/Estcool9/casud-home-assistant/releases)

Calendriers officiels des collectes au Tampon, à Saint-Joseph, Saint-Philippe et Entre-Deux, La Réunion. Projet indépendant de la CASUD.

## Installation

1. Dans Home Assistant (2026.12+), ouvrir **Paramètres → Marketplace → Ajouter depuis un lien** ou ajouter ce dépôt comme intégration personnalisée HACS. Installer la dernière version validée puis redémarrer si demandé.
2. **Paramètres → Appareils et services → Ajouter une intégration → CASUD Waste Collection**.
3. Choisir la commune, saisir un mot distinctif de la rue et confirmer le tronçon exact proposé par l'annuaire officiel.

Aucun serveur séparé, compte AmiTri, accès SSH ni installation manuelle de Poppler. Le dépôt doit être public pour Marketplace/HACS ; le référencement dans leur catalogue par défaut est une validation distincte.

## Au quotidien

Le calendrier conserve les quatre types de collecte. La liste de tâches partagée permet aux membres du foyer de cocher une poubelle sortie ou d'annuler la confirmation, sans déplacer la date officielle. Ajouter une carte Liste de tâches et une carte Calendrier natives suffit. Les quatre capteurs de prochaine collecte peuvent également être affichés dans une carte Entités. [TrashCard est facultatif](docs/USER_GUIDE.md#optional-trashcard-dashboard-display-only) et permet un affichage coloré à partir du calendrier existant, sans modifier l'intégration.

Dans **Configurer**, choisir les types suivis, les téléphones et les horaires : par défaut, bac vert et jaune, 19 h la veille, 7 h 30 le matin (heure réunionnaise). Végétaux et encombrants sont optionnels. Les rappels des tâches terminées peuvent être désactivés.

Pour Google Calendar, activer l'abonnement ICS privé si Home Assistant dispose d'une URL HTTPS accessible. Rouvrir Configurer pour obtenir le lien d'abonnement. Ne pas importer une copie statique. La coche de réalisation est exportable en option, sans identité de la personne. Google décide de sa cadence d'actualisation ; pas de synchronisation Google Tasks ni d'écriture OAuth.

## Fiabilité

Les dates proviennent exclusivement du PDF référencé par l'annuaire officiel. Les reports sont lus individuellement, jamais inventés. Le collecteur vérifie les sources toutes les six heures en novembre, décembre et janvier, et chaque jour le reste de l'année. Il conserve les années validées et archive les modifications. Une source invalide déclenche une alerte sans effacer le cache.

Comparaison réelle des 32 calendriers 2026 : 3 859 dates concordantes avec Rundata. Les nouveaux formats PDF et annonces exceptionnelles hors PDF peuvent nécessiter une adaptation.

Le moteur fonctionne également en ligne de commande : voir [README anglais](README.md#standalone-cli).

[Architecture](docs/ARCHITECTURE.md) · [Guide utilisateur](docs/USER_GUIDE.md) · [Roadmap](ROADMAP.md) · [Journal des versions](CHANGELOG.md).

Licence MIT ; extraction adaptée de [Rundata](https://github.com/rundata-re/rundata), voir THIRD_PARTY_LICENSE. Aucun calendrier ni logo officiel redistribué.

