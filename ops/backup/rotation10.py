"""Rotation après publication. Le descripteur 8 désigne le répertoire verrouillé."""
import fcntl
import hashlib
import os
from pathlib import Path
import re
import socket
import stat
import sys

from datetime import datetime

RAP = Path('/srv/backups/rap_app')
ROOTS = {'pair': RAP, 'email': RAP/'db_email', 'v2': Path('/var/backups/myjobpilot-v2')}
ARCH = 'myjobpilot-v2.dump.age'
KEEP = 10

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def check(p, directory=False):
    s = p.lstat()
    require(s.st_uid == os.geteuid() and not s.st_mode & 0o077 and
            (stat.S_ISDIR(s.st_mode) if directory else
             stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size > 0),
            'Objet non sûr ou vide : '+p.name)
    return s

def marker(files):
    lines = []
    for p in files:
        h = hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda: f.read(1024*1024), b''):
                h.update(chunk)
        lines.append(h.hexdigest()+'  '+p.name+'\n')
    return ''.join(lines).encode()

def bundle(root, mode, stamp):
    if mode == 'v2':
        a = root/('myjobpilot-v2_'+stamp)/ARCH
        files = [a]
    elif mode == 'pair':
        a = root/'db'/('rap_app_backend_'+stamp+'.dump')
        files = [a, root/'media'/('media_'+stamp+'.tar.gz')]
    else:
        a = root/('rap_app_backend_'+stamp+'.sql.gz.age')
        files = [a]
    return files, a.with_name(a.name+'.sha256')

def sync(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def validate_archive(root, mode, stamp, folder, partial=False):
    check(folder, True)
    files, manifest = bundle(root, mode, stamp)
    paths = files + [manifest]
    require(set(folder.iterdir()) <= {folder/p.name for p in paths}, 'Résidu en quarantaine')
    selected = []
    for p in paths:
        check(p.parent, True)
        q = folder/p.name
        a, b = os.path.lexists(p), os.path.lexists(q)
        require(a != b and (partial or b), 'Lot incomplet ou doublon')
        check(q if b else p)
        selected.append(q if b else p)
    require(selected[-1].stat().st_size < 512 and
            selected[-1].read_bytes() == marker(selected[:-1]), 'Quarantaine altérée')
    return paths

def parse_stamp(mode, stamp):
    fmt = '%Y%m%dT%H%M%SZ' if mode=='v2' else '%Y%m%d_%H%M%S'
    require(datetime.strptime(stamp, fmt).strftime(fmt)==stamp, 'Date incorrecte')

def restore(root, mode, stamp, fd):
    lock(root, fd)
    parse_stamp(mode, stamp)
    pending = root/('.pending-'+stamp)
    done = root/('.quarantine-'+stamp)
    if os.path.lexists(done):
        require(not os.path.lexists(pending), 'Conflit de récupération')
        if mode=='v2':
            require(not os.path.lexists(bundle(root,mode,stamp)[1].parent), 'Doublon')
            check(done,True)
            require({p.name for p in done.iterdir()}=={ARCH,ARCH+'.sha256'}, 'Lot incomplet')
            for p in done.iterdir():
                check(p)
            require((done/(ARCH+'.sha256')).read_bytes()==marker([done/ARCH]), 'SHA incorrect')
            done.rename(bundle(root,mode,stamp)[1].parent)
            sync(root)
            return
        validate_archive(root,mode,stamp,done)
        done.rename(pending)
        sync(root)
    require(mode!='v2', 'Lot V2 absent')
    paths = validate_archive(root,mode,stamp,pending,True)
    for p in paths:
        q = pending/p.name
        if os.path.lexists(q):
            q.rename(p)
        sync(p.parent)
        sync(pending)
    pending.rmdir()
    sync(root)

def inventory(root, mode):
    dirs = [root]
    if mode == 'pair':
        dirs += [root/'db',root/'media']
    stamps = set()
    observed = set()
    for folder in dirs:
        check(folder, True)
        for p in folder.iterdir():
            if folder == root and p.name.startswith('.quarantine-'):
                stamp = p.name[len('.quarantine-'):]
                parse_stamp(mode, stamp)
                if mode=='v2':
                    check(p,True)
                    require(not os.path.lexists(bundle(root,mode,stamp)[1].parent),'Doublon V2')
                    require({x.name for x in p.iterdir()}=={ARCH,ARCH+'.sha256'},'Résidu V2')
                    for x in p.iterdir():
                        check(x)
                else:
                    check(p,True)
                    files, manifest = bundle(root,mode,stamp)
                    require(set(p.iterdir())=={p/x.name for x in files+[manifest]},'Résidu')
                    for x in files+[manifest]:
                        require(not os.path.lexists(x),'Doublon')
                        check(p/x.name)
                continue
            if mode == 'pair' and folder == root and p.name in ('db','media','db_email'):
                continue
            if mode == 'email' and re.fullmatch(r'rap_app_backend_[0-9]{8}_[0-9]{6}\.sql\.gz',p.name):
                check(p)
                print('Ancien export hors rotation',p.name,file=sys.stderr)
                continue
            if mode == 'v2':
                m = re.fullmatch(r'myjobpilot-v2_([0-9]{8}T[0-9]{6}Z)', p.name)
            else:
                m = re.fullmatch(r'(?:rap_app_backend|media)_([0-9]{8}_[0-9]{6})\..+',p.name)
            require(m, 'Résidu ou objet inattendu : '+p.name)
            s = m[1]
            datetime.strptime(s,'%Y%m%dT%H%M%SZ' if mode=='v2' else '%Y%m%d_%H%M%S')
            stamps.add(s)
            observed.add(p)
    groups = {}
    expected = set()
    for stamp in stamps:
        files, manifest = bundle(root,mode,stamp)
        paths = files+[manifest]
        if mode == 'v2':
            d = manifest.parent
            check(d,True)
            require(set(d.iterdir()) == set(paths),'Répertoire V2 incomplet')
            expected.add(d)
        else:
            expected.update(paths)
        for p in paths:
            check(p)
        if mode != 'pair':
            with files[0].open('rb') as f:
                require(f.readline(32)==b'age-encryption.org/v1\n','Entête age absent')
        require(manifest.stat().st_size < 512 and manifest.read_bytes()==marker(files),
                'SHA-256 incorrect : '+stamp)
        groups[stamp] = paths
    require(expected == observed,'Lot orphelin ou résidu')
    return groups

def lock(root, fd):
    st = check(root,True)
    require(root.resolve()==root and os.path.samestat(st,os.fstat(fd)), 'Verrou incorrect')
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)

def rotate(root, mode, current, fd):
    lock(root,fd)
    groups = inventory(root,mode)
    stamps = sorted(groups, reverse=True)
    require(stamps and stamps[0]==current,'Publication absente ou date incohérente')
    if len(stamps) <= KEEP:
        return
    # Persister les lots actifs avant tout déplacement.
    for paths in groups.values():
        for p in paths:
            with p.open('rb') as f:
                os.fsync(f.fileno())
        for parent in {p.parent for p in paths}:
            sync(parent)
    sync(root)
    for s in stamps[KEEP:]:
        paths = groups[s]
        done = root/('.quarantine-'+s)
        require(not os.path.lexists(done), 'Quarantaine déjà présente')
        if mode=='v2':
            paths[0].parent.rename(done)
        else:
            pending = root/('.pending-'+s)
            pending.mkdir(mode=0o700)
            sync(root)
            for p in paths:
                p.rename(pending/p.name)
                sync(pending)
                sync(p.parent)
            validate_archive(root, mode, s, pending)
            pending.rename(done)
        sync(root)
        print('Lot en quarantaine',mode,s)

def keycheck(key,owner=0):
    for p in [key,*key.parents]:
        s = p.lstat()
        require(s.st_uid==owner and not s.st_mode & 0o022 and
                (stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=64
                 if p==key else stat.S_ISDIR(s.st_mode)), 'Chemin de clé non sûr')
    require(re.fullmatch(rb'age1[023456789acdefghjklmnpqrstuvwxyz]{58}\n?',key.read_bytes()),
            'Destinataire public unique requis')

if __name__ == '__main__':
    require(socket.gethostname()=='srv781699','Hôte incorrect')
    if sys.argv[1:]==['key']:
        keycheck(Path('/etc/rap-app/backup.age.pub'))
    else:
        action,mode,stamp=sys.argv if len(sys.argv)==3 else sys.argv[1:]
        require(len(sys.argv)==3 or action=='restore','Commande invalide')
        require((os.geteuid()==0)==(mode=='v2'),'Compte incorrect')
        root = ROOTS[mode]
        if len(sys.argv)==3:
            rotate(root,mode,stamp,8)
        else:
            fd = os.open(root,os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
            try:
                restore(root,mode,stamp,fd)
            finally:
                os.close(fd)
