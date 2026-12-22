# Rotation V2 sur srv781699

Préparation uniquement. Attendre le GO avant tout déploiement. Ne jamais lancer en root du code depuis le répertoire abd. Ne pas traiter les tests ou le générateur comme des outils de production.

## Ce qui compte dans les dix lots

- V2 MyJobPilot conserve un répertoire par date avec le dump age et son SHA-256.
- RAP_APP conserve une paire de même horodatage et un manifeste db/<dump>.sha256. Deux lignes au format sha256sum, fichiers de base puis médias, sans préfixe de répertoire.
- Email RAP_APP conserve le .sql.gz.age et le .sha256 associé après retour 1 du backend Django. Cela confirme la prise en charge, sans preuve de livraison. Le changement du script Django partagé s'applique aussi aux autres envois.
- Les contrôles détectent les altérations depuis la création du manifeste. Ils ne prouvent ni la restaurabilité ni l'authenticité face à une modification simultanée du manifeste et des fichiers. Les médias et la base sont associés par exécution, sans gel des écritures.
- En cas d'anomalie, la publication peut avoir réussi et la rotation est suspendue. Le nombre peut alors dépasser dix. Surveiller les codes de sortie, les journaux cron et systemd et l'espace libre. Un verrou occupé fait échouer le producteur sans reprise automatique. Le lecteur email MyJobPilot attend la libération du verrou.

## Répétition sans production

Sous abd uniquement, après vérification indépendante des empreintes, utiliser python3 -B test_v2.py et python3 -B test_shell.py. Ce dernier lit les cinq sources, dont deux par sudo cat, et applique les patches dans un répertoire éphémère. Les scripts exécutés sont des copies RAP_APP avec données et commandes externes substituées. Le chiffrement des copies est simulé. Le script install-module.sh et legacy-manifest.sh ne sont pas des tests.

## Contrôles préalables après autorisation

1. Confirmer l'hôte, les fenêtres hors exécution, les cinq sources et les chemins. Examiner les différences éventuelles et refaire la revue avant utilisation. Préserver les originaux avec leurs métadonnées et une copie indépendante vérifiée des archives avant toute rotation. Ne jamais modifier les horaires ni réactiver l'ancien MyJobPilot.
2. En session root de confiance, créer /root/rotation10-approved root:root 0700. Importer les seuls fichiers attendus comme données ordinaires, sans suivre de liens, via lecture non privilégiée sous abd et création de fichiers neufs root 0600. Vérifier le SHA-256 de MANIFEST.sha256 dans cette copie par comparaison avec la valeur reçue séparément dans le rapport. Ensuite seulement vérifier sha256sum -c MANIFEST.sha256 et les sources originales. Aucun fichier du dossier abd ne doit servir de commande privilégiée, de module ou de référence de confiance. Relire le code dans la copie approuvée.
3. Réutilisation approuvée et déchiffrement fictif confirmé sur Mac. Pour installer, extraire uniquement le destinataire public age1 unique du fichier protégé MyJobPilot, jamais le fichier de configuration entier.  Créer /etc/rap-app root:root 0755 et backup.age.pub root:root 0644, un seul destinataire, sans lien et sans écraser un fichier existant. Vérifier le destinataire par un canal indépendant. Renouveler le test si la clé change. Aucune clé privée sur le VPS. La réutilisation donne accès aux deux catégories au même détenteur.
4. Recenser toutes les paires historiques sans manifeste, y compris les exécutions depuis la préparation. Vérifier la provenance et la restaurabilité hors production. Sous abd et hors exécution, le script legacy-manifest.sh approuvé prend l'horodatage et produit sur stdout les deux sommes après contrôles de structure. Capturer dans un fichier temporaire privé hors des dossiers surveillés, vérifier le code de sortie et les deux empreintes sous verrou exclusif du répertoire RAP_APP avant publication sans écrasement en 0600 à côté du dump. Ne jamais régénérer un manifeste divergent pour débloquer une rotation. Sans validation historique, conserver les lots et laisser la rotation suspendue.
5. Les anciens .sql.gz en clair restent hors quota, avec avertissement. Pour les intégrer, migrer séparément après accord, conserver les horodatages, vérifier le déchiffrement hors VPS et comparer au contenu original avant publication chiffrée avec manifeste et retrait explicitement autorisé du clair. Ne pas déduire une livraison passée du seul fichier.

## Installation après GO

- Préparer les cinq candidats hors ligne dans la copie approuvée avec patch --fuzz=0, sans rejet ni décalage. Vérifier les différences, bash -n et la compilation Python sans exécution. Préparer également les trois variantes de pause depuis les candidats corrigés. Vérifier les métadonnées et empreintes des candidats et variantes.
- Depuis le répertoire privé root validé uniquement, invoquer /bin/bash install-module.sh avec le SHA-256 approuvé de rotation10.py en argument. L'installeur refuse tout remplacement et publie le module root:root 0644 sous /usr/local/libexec. Contrôler le fichier et toute la chaîne des parents. Conserver le module en place pour la vérification de clé même si la rotation est suspendue.
- Hors exécution, publier les scripts par renommage atomique depuis le même système de fichiers. Scripts MyJobPilot root:root 0750, scripts RAP_APP sous abd avec permissions contrôlées. Ne pas faire écrire root dans des chemins applicatifs modifiables par abd. Publier le lecteur MyJobPilot et le contrôle Django avant les producteurs. Les deux scripts V2 prennent le verrou du même répertoire. Ne pas lancer le moteur directement. Ne pas modifier cron ni les timers. Condition préalable à toute activation RAP_APP : intégrer les trois scripts depuis la branche revue dans main et vérifier leurs empreintes. Ne pas appliquer les patches deux fois. Préparer module et clé avant le déploiement des scripts.
- Observer les prochaines exécutions normales puis la première expiration par catégorie. Contrôler les retours Django des autres envois. Tester régulièrement les restaurations hors production.

## Quarantaine et retour arrière

La limite porte sur dix lots actifs par catégorie après rotation réussie. Aucun effacement automatique. Les répertoires .quarantine-HORODATAGE restent sur le même volume hors quota. Surveiller la capacité avant chaque activation et planifier séparément l’archivage ou la suppression sur autorisation. La quarantaine ne protège pas contre la perte du disque. Empreinte du destinataire public sans saut de ligne à comparer avant installation : 58605de912cbd8b081dfe8ef21a25320527e6c8f0ace1d856f2f35060d30696f.

1. En cas d'incident, hors exécution, publier les trois variantes de pause préparées avec les patches *.pause.patch sur les candidats corrigés. Vérifier la syntaxe, les propriétaires et le diff. Maintenir le module, la clé publique, les verrous, Django et le chiffrement. Reporter la pause dans Git avant tout redéploiement. Ne jamais revenir au script email en clair.
2. Préserver une copie indépendante et l'inventaire avant intervention. Les répertoires .pending-HORODATAGE bloquent les rotations suivantes. La publication MyJobPilot bascule un répertoire entier par renommage. Pour RAP_APP, les fichiers peuvent être répartis entre leur emplacement actif et .pending-. Le module reconstitue le lot après contrôle du manifeste et refuse les collisions. Il vérifie le contenu de la quarantaine à la restauration. Les rotations courantes en contrôlent la structure.
3. Après autorisation, choisir uniquement la ligne correspondant au lot, remplacer la date par celle du répertoire. Lancer sous abd pour pair et email, sous root uniquement pour v2, depuis un répertoire de confiance. La commande prend le verrou elle-même.

```sh
/usr/bin/python3 -I -B /usr/local/libexec/rotation10.py restore pair 20260201_000000
/usr/bin/python3 -I -B /usr/local/libexec/rotation10.py restore email 20260201_000000
/usr/bin/python3 -I -B /usr/local/libexec/rotation10.py restore v2 20260201T000000Z
```

4. Après interruption de la restauration RAP_APP, vérifier le résidu et reprendre la même commande si .pending- existe. Si la date est déjà active sans résidu, vérifier les sommes avant toute autre action. En cas de doublon, de somme incorrecte ou de résidu .rotation-*, .work.*, .pair.* ou .email.*, conserver les preuves, suspendre la rotation et comparer à la copie indépendante. Ne jamais réécrire un manifeste pour contourner un échec.
5. Contrôler les SHA-256 et la restaurabilité hors production. Garder la pause tant que la date restaurée doit rester active au-delà des dix lots. Après accord, rétablir les versions corrigées vérifiées dans Git et sur l'hôte. Aucun changement de planification. Les tests simulent des erreurs de système de fichiers et des interruptions de processus, sans simuler une coupure électrique.
