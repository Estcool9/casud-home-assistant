# CASUD Home Assistant — prototype non déployé

Intégration expérimentale pour les secteurs CASUD à La Réunion. Source structurée : [Rundata](https://github.com/rundata-re/rundata), calendriers officiels [CASUD](https://www.casud.re/au-quotidien/preserver-lenvironnement/collecte-et-traitement-des-dechets). Le code source Rundata est MIT ; aucun fichier de données n'est redistribué ici. Les dates sont lues en jours de l'année, jamais extrapolées. Une copie locale est conservée lors d'un échec. La comparaison d'empreinte PDF détecte certains changements mais ne valide pas les dates du PDF ; les annonces exceptionnelles et les calendriers multi-années restent à implémenter. Ne pas utiliser pour des notifications fiables avant validation.

Installation future : copier custom_components/casud dans /config/custom_components après sauvegarde, redémarrer HA et ajouter CASUD avec le secteur officiel. HACS : structure préparée, validation non effectuée. Entités : 4 dates, 4 comptes à rebours, prochaine collecte, état de synchronisation, calendrier. Aucun identifiant personnel.

Google Calendar, ICS HTTPS, dashboard, automatisations, tests HA et tests de reprise : non implémentés. Ne pas installer en production à ce stade. Le flux Google ne devra modifier que ses propres événements, dans un calendrier dédié.
