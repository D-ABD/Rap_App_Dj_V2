# RAP_APP — installation initiale après accord

Ce complément précise la procédure Git de RAP_APP et remplace les instructions de génération de patches et d'installation du module de PROCEDURE.md. Aucun changement MyJobPilot, cron ou timer. Le déchiffrement sur Mac est confirmé. Conserver la clé privée hors VPS. Le module partagé est réservé à srv781699.

## Préparer le commit

Dans la branche Mac, conserver les trois scripts sous deploy/ et ranger les compléments ensemble, par exemple sous deploy/rotation/. Le module déjà versionné peut être ailleurs. Adapter C et M à leurs chemins Git. Préserver les octets et les fins de ligne LF. Vérifier le manifeste téléchargé avant ajout à Git puis examiner le diff, les modes et l'absence de secrets. Exclure les fichiers de configuration et les clés. Faire approuver le commit complet et les empreintes du module et de l'installateur par un canal indépendant. Ne pas déduire ces empreintes de la copie du VPS.

## Extraire et tester sous abd uniquement

Utiliser un clone de préparation séparé du répertoire actif. Ne jamais lancer Git sous root. Remplacer REV par l'identifiant complet approuvé. Les commandes suivantes s'exécutent dans un shell Bash neuf à la racine du clone, sous abd, sur Linux avec Python 3, sha256sum et flock. Le manifeste ne contient que les trois compléments. Vérifier aussi son empreinte indépendante avant de le lire.

```bash
set -euo pipefail
umask 077
test "$(id -un)" = abd
REV=REMPLACER_PAR_LE_COMMIT_APPROUVE
C=deploy/rotation
M=deploy/rotation/rotation10.py
test "$(git rev-parse --verify "$REV^{commit}")" = "$REV"
stage=$(mktemp -d /home/abd/rap-preflight.XXXXXXXX)
for f in INSTALLATION.md install-module.py test_rotation.py SHA256SUMS; do
  git show "$REV:$C/$f" > "$stage/$f"
done
git show "$REV:$M" > "$stage/rotation10.py"
for f in backup_rap_app.sh send_db_backup_email.sh send_email_via_django.sh; do
  test "$(git ls-tree "$REV" "deploy/$f" | cut -d' ' -f1)" = 100755
  git show "$REV:deploy/$f" > "$stage/$f"
  /bin/bash -n "$stage/$f"
done
cd "$stage"
printf '%s\n' "$stage"
printf '%s  SHA256SUMS\n' 'REMPLACER_PAR_SHA256_MANIFESTE' | sha256sum -c -
sha256sum -c SHA256SUMS
sha256sum -c - <<'CHECK'
48e1669a87a6a9f410536cda48bfb00d3ff32e033bcc1786c0d6b329cf92f273  rotation10.py
8511c0a166b2f71d2fd8246e98747a1f28159ce204e8c9d6e68e0bfdec2e9412  backup_rap_app.sh
e7d5d9461c1ba7214a97bfbad06ab2c2e5b04c08c2d4e08f7be43ca5c004a6bb  send_db_backup_email.sh
fcbf84348bf618402d1b36e2bcdb4074b1e65187ca8edfaad5c30e49ebf1cdd1  send_email_via_django.sh
CHECK
/usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/python3 -B -S test_rotation.py
```

Arrêter à la moindre différence. Les tests utilisent uniquement des lots temporaires, des verrous locaux et des permissions simulées. Ils ne lancent aucun script applicatif. Pour un module ou des scripts différents, revoir les modifications et refaire valider les empreintes.

## Installer après GO uniquement

Hors exécution, vérifier la capacité disque, conserver une copie indépendante contrôlée et préparer les variantes de pause avant activation. Vérifier les manifestes historiques hors production. Sans manifeste validé, la rotation des paires est bloquée. Ne jamais fabriquer de somme pour masquer une anomalie. La quarantaine ne libère aucun espace.

Depuis une session administrateur de confiance, ouvrir un shell propre hors du dépôt avec /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash --noprofile --norc. Remplacer le chemin stage par celui obtenu plus haut et SHA_INSTALL par la valeur approuvée hors VPS. Les fichiers sont lus sous abd comme données. Seule la copie root privée et vérifiée de l'installateur sera exécutée. Ne jamais lancer sudo sur les scripts du clone, ni sourcer un fichier de ce clone.

```bash
set -euo pipefail
umask 077
cd /root
test "$(id -u)" = 0
test "$(hostname)" = srv781699
test "$(stat -c %u:%g:%a /root)" = 0:0:700
stage=/home/abd/rap-preflight.XXXXXXXX
SHA_INSTALL=REMPLACER_PAR_SHA256_INSTALLATEUR
[[ $SHA_INSTALL =~ ^[0-9a-f]{64}$ ]]
mkdir -m 700 /root/rotation10-approved
cd /root/rotation10-approved
for f in install-module.py rotation10.py; do
  /usr/bin/setpriv --reuid=abd --regid=abd --clear-groups --no-new-privs /usr/bin/cat -- "$stage/$f" > "$f"
  test "$(stat -c %u:%g:%a:%h "$f")" = 0:0:600:1
done
printf '%s  install-module.py\n' "$SHA_INSTALL" | sha256sum -c -
printf '%s  rotation10.py\n' 48e1669a87a6a9f410536cda48bfb00d3ff32e033bcc1786c0d6b329cf92f273 | sha256sum -c -
/usr/bin/python3 -I -S -B /root/rotation10-approved/install-module.py
namei -l /usr/local/libexec/rotation10.py
test "$(stat -c %u:%g:%a:%h /usr/local/libexec/rotation10.py)" = 0:0:644:1
cmp rotation10.py /usr/local/libexec/rotation10.py
```

L'installation initiale refuse un répertoire de préparation ou un module existant. Après interruption inspecter les fichiers et leurs liens, y compris .rotation10-* dans libexec. Si le module existe, contrôler la somme, le propriétaire et le nombre de liens avant toute reprise. Ne rien écraser.

## Destinataire public et activation après GO

Dans le même shell administrateur, vérifier que /etc est root:root 0755 sans lien. Utiliser uniquement le destinataire public approuvé obtenu par canal indépendant. La commande read attend une ligne publique. Ne jamais saisir de clé privée ni copier le fichier de configuration MyJobPilot.

```bash
test "$(stat -c %u:%g:%a /etc)" = 0:0:755
read -r recipient
[[ $recipient =~ ^age1[023456789acdefghjklmnpqrstuvwxyz]{58}$ ]]
test "$(printf %s "$recipient" | sha256sum | cut -d' ' -f1)" = 58605de912cbd8b081dfe8ef21a25320527e6c8f0ace1d856f2f35060d30696f
mkdir -m 755 /etc/rap-app
printf '%s\n' "$recipient" > /etc/rap-app/backup.age.pub
chmod 0644 /etc/rap-app/backup.age.pub
namei -l /etc/rap-app/backup.age.pub
test "$(stat -c %u:%g:%a:%h /etc/rap-app/backup.age.pub)" = 0:0:644:1
```

Quitter la session root. Sous abd, vérifier la clé avec /usr/bin/python3 -I -B /usr/local/libexec/rotation10.py key. Vérifier avec namei -l les répertoires /srv/backups/rap_app et ses enfants db, media, db_email, tous abd:abd 0700 sans lien. Vérifier les parents et les droits des scripts, actuellement 0775. Cibler abd:abd 0750 si les autres appelants du script Django partagé ont les droits nécessaires. Aucun appelant root ne doit exécuter ces scripts modifiables par abd. En cas de doute suspendre l'activation.

Déployer sous abd uniquement le commit revu dans /srv/apps/rap_app/app via le processus Git existant, après contrôle des modifications locales, sans reset ni écrasement. Vérifier à nouveau les trois sommes et modes après chaque déploiement. Observer les prochaines exécutions normales.

## Retour arrière

Préparer dans Git une variante de pause retirant uniquement les appels de rotation pair et email. Garder la validation key, age, les contrôles Django, les sommes et les verrous. Vérifier le diff et bash -n avant activation. Si incident, publier cette variante sous abd hors exécution. Ne jamais revenir au script email en clair. Garder le module validé et la clé publique. En cas de module suspect, interrompre l'activation et faire contrôler la copie root avant emploi. Pour les lots .pending- ou .quarantine-, suivre la restauration RAP_APP de PROCEDURE.md sous abd après copie indépendante et autorisation. Ne pas effacer de résidu. Surveiller l'espace disque.
