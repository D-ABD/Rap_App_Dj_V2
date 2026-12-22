"""Installation initiale uniquement, depuis une copie privée contrôlée."""
import hashlib
import os
from pathlib import Path
import socket
import stat
import tempfile

SOURCE = Path('/root/rotation10-approved')
TARGET = Path('/usr/local/libexec')
DIGEST = '48e1669a87a6a9f410536cda48bfb00d3ff32e033bcc1786c0d6b329cf92f273'


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def verify(path, mode, directory=False):
    st = path.lstat()
    kind = stat.S_ISDIR(st.st_mode) if directory else (
        stat.S_ISREG(st.st_mode) and st.st_nlink == 1)
    require(kind and st.st_uid == st.st_gid == 0 and
            stat.S_IMODE(st.st_mode) == mode, f'Permissions ou type incorrects {path}')


def publish(source, target, digest):
    dest = target / 'rotation10.py'
    require(not os.path.lexists(dest), 'Destination déjà présente')
    data = source.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, 'SHA-256 incorrect')
    compile(data, str(dest), 'exec')
    fd, name = tempfile.mkstemp(dir=target, prefix='.rotation10-')
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
            out.flush()
            os.fchmod(out.fileno(), 0o644)
            os.fsync(out.fileno())
        require(Path(name).read_bytes() == data, 'Écriture incorrecte')
        os.link(name, dest, follow_symlinks=False)
    finally:
        os.unlink(name)
    fd = os.open(target, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    require(os.geteuid() == 0 and os.getegid() == 0 and
            socket.gethostname() == 'srv781699', 'Compte ou hôte incorrect')
    require(Path(__file__) == SOURCE / 'install-module.py', 'Chemin incorrect')
    for path in (Path('/'), Path('/usr'), Path('/usr/local'), TARGET):
        verify(path, 0o755, True)
    root = Path('/root')
    require(stat.S_IMODE(root.lstat().st_mode) in (0o700, 0o750), 'Mode /root')
    verify(root, stat.S_IMODE(root.lstat().st_mode), True)
    verify(SOURCE, 0o700, True)
    verify(Path(__file__), 0o600)
    module = SOURCE / 'rotation10.py'
    verify(module, 0o600)
    publish(module, TARGET, DIGEST)
    dest = TARGET / module.name
    verify(dest, 0o644)
    require(hashlib.sha256(dest.read_bytes()).hexdigest() == DIGEST, 'Vérifier la publication')
    print('Module vérifié', dest)


if __name__ == '__main__':
    main()
