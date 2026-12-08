# CASUD Home Assistant

Calendriers officiels de collecte CASUD à La Réunion. Intégration Home Assistant avec collecteur Python local, sans récurrence inventée. Code MIT ; extraction adaptée de Rundata (voir THIRD_PARTY_LICENSE et scripts/pdf_extract.py). Les données officielles ne sont pas redistribuées dans ce dépôt. Ce projet n'est ni affilié à la CASUD ni à Rundata.

## Architecture
Le collecteur hôte interroge la recherche publique Drupal de la CASUD pour une rue et commune exactes, télécharge uniquement les PDF référencés, vérifie l'année et le secteur, puis extrait les symboles graphiques avec Poppler et NumPy. Le hash évite une nouvelle extraction si le PDF est inchangé. Le JSON atomique conserve toutes les années déjà validées. Les versions remplacées par une modification des dates sont archivées sous casud_data/archive. Un PDF de l’année précédente retiré ne bloque pas la publication d’un nouveau PDF validé. Un changement de secteur, une mise en page inconnue ou une erreur HTTP n'efface jamais les données valides. Une alerte signale l'absence de calendrier de l'année suivante à partir de novembre. Pas d'API privée.

Home Assistant lit le JSON toutes les cinq minutes, expose quatre dates, quatre comptes à rebours, prochaine collecte et détails sur 30 jours, état de santé, dernière synchronisation, révision, et calendrier. Les identifiants sont stables pour les événements inchangés. Le flux ICS ne contient pas la rue, l'adresse ou l'identité de l'utilisateur.

## Installation
1. Sur un hôte Linux disposant de Python 3.9+, numpy et poppler-utils, installer scripts/collect.py et scripts/pdf_extract.py sous /opt/casud. Créer un fichier privé config.json (mode 600) avec les champs query, street (nom exact officiel), commune (nom officiel), sector (ex. Tampon-D). Ne jamais committer ce fichier.
2. Exécuter python3 /opt/casud/collect.py --config /opt/casud/config.json --output /srv/homeassistant/casud_data/schedule.json ; adapter le chemin au montage /config réel. Vérifier les dates et le statut avant installation.
3. Adapter deploy/casud-collector.service au chemin réel et installer avec le timer dans /etc/systemd/system, puis systemctl daemon-reload et systemctl enable --now casud-collector.timer. Vérifier journalctl -u casud-collector et systemctl list-timers.
4. Sauvegarder la configuration et les registres HA. Installer custom_components/casud sous /config/custom_components/casud (ou HACS/Marketplace, ajout depuis le dépôt si accessible ; le validateur HACS refuse les dépôts privés ; publication/validation catalogue non confirmées), redémarrer puis ajouter l'intégration et son secteur. En YAML, casud: {sector: Tampon-D} permet l'import initial.
5. Les exemples deploy/casud_package.yaml et deploy/casud_dashboard.yaml sont optionnels. Adapter le secteur et la configuration HA existante. Les rappels utilisent des notifications persistantes ; ajouter un service de notification mobile approprié à votre instance si souhaité. Les interrupteurs désactivent chaque type de rappel. Ne pas modifier automatiquement les calendriers existants.
6. Optionnel : créer un secret aléatoire de 64 caractères hexadécimaux sous /config/casud_data/ics_token (fichier privé). L'URL /api/casud/ical/<token>.ics est une capacité de lecture seule : ne jamais publier ni journaliser le secret. L'endpoint reste fermé sans secret. Utiliser uniquement une URL HTTPS existante et autorisée. Remplacer les placeholders du dashboard dans la configuration privée, pas dans GitHub. Google Calendar : ajouter par URL (abonnement, pas import). Les actualisations Google peuvent prendre plusieurs heures, parfois davantage. La réconciliation API Google nécessite une autorisation OAuth distincte et n'est pas implémentée ici.

## Maintenance et limites
Les dates confirmées proviennent du PDF officiel. Aucun jour de collecte n'est déduit des semaines paires/impaires. Le modèle expose la semaine ISO et sa parité à titre informatif. Les avis ponctuels de suspension (cyclones, etc.) non intégrés au PDF ne sont pas interprétés automatiquement. Si le format graphique change, l'extraction échoue volontairement et conserve le cache. Vérifier le site officiel en cas d'alerte.
Le cache contient l'historique planifié, pas la preuve du passage effectif du camion. Les UID sont déterministes par secteur/type/date ; une date modifiée est un remplacement, sans duplication des dates inchangées. Google gère le rafraîchissement du calendrier abonné et peut ignorer VALARM. Aucun secret ou adresse dans les tests.

## Tests
python -m unittest discover -s tests -v (numpy requis). Les tests utilisent une rue fictive et des données synthétiques ; l'extraction d'un PDF officiel doit être testée séparément avant utilisation.

