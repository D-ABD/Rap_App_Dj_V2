import os, errno, tempfile, subprocess, unittest, stat, fcntl
from unittest.mock import patch, Mock
from pathlib import Path

if not os.geteuid():
    raise SystemExit('Tests non privilégiés uniquement')
import rotation10 as r
os.umask(0o077)
hdr=b'age-encryption.org/v1\n'
def make(root,mode,n):
    if mode=='pair':
        for name in ['db','media']:
            (root/name).mkdir(exist_ok=True)
    s=f'202602{n:02d}'+('T000000Z' if mode=='v2' else '_000000')
    files,c=r.bundle(root,mode,s)
    if mode=='v2':
        c.parent.mkdir()
    for f in files:
        f.write_bytes((b'' if mode=='pair' else hdr)+b'fixture '+f.name.encode())
    c.write_bytes(subprocess.check_output(['sha256sum',*map(str,files)]).replace(
        str(files[0].parent).encode()+b'/',b'').replace(str(files[-1].parent).encode()+b'/',b''))
    return s,files,c
def snap(root):
    return {p.relative_to(root):p.read_bytes() for p in root.rglob('*') if p.is_file()}
class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.t=Path(tmp.name)
    def create(self,mode='pair',n=11):
        self.mode=mode
        self.root=Path(tempfile.mkdtemp(dir=self.t))
        self.fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        self.addCleanup(os.close,self.fd)
        self.lots=[make(self.root,mode,i) for i in range(1,n+1)]
        return self.lots[3 if n>=4 else 0][1:]
    def runrot(self):
        r.rotate(self.root,self.mode,self.lots[-1][0],self.fd)
    def blocked(self):
        old=snap(self.root)
        with self.assertRaises((ValueError,OSError)):
            self.runrot()
        self.assertEqual(old,snap(self.root))
    def test_counts(self):
        for m in r.ROOTS:
            for n in (1,9,10,11,15):
                self.create(m,n)
                self.runrot()
                self.assertEqual(sorted(r.inventory(self.root,m)),[s for s,_,_ in self.lots[-10:]])
                old=snap(self.root)
                self.runrot()
                self.assertEqual(old,snap(self.root))
    def test_corruption(self):
        for m in r.ROOTS:
            for idx in range(2 if m=='pair' else 1):
                files,c=self.create(m)
                files[idx].write_bytes(b'tronque' if m=='pair' else hdr)
                self.blocked()
    def test_missing_bad_manifest(self):
        for m in r.ROOTS:
            _,c=self.create(m)
            c.write_bytes(b'bad')
            self.blocked()
            c.unlink()
            self.blocked()
    def test_links_orphans(self):
        for i in [0,1]:
            files,c=self.create()
            files[i].unlink()
            self.blocked()
            files[i].symlink_to(c)
            self.blocked()
    def test_residuals(self):
        for m,name in [('v2','.work.1'),('pair','.pair.1'),('email','.email.1'),('pair','.rotation-1')]:
            self.create(m)
            (self.root/name).mkdir()
            self.blocked()
    def recover(self):
        r.restore(self.root,self.mode,self.lots[0][0],self.fd)
    def test_interruption(self):
        for mode, count in [('pair',4),('email',3),('v2',1)]:
            for n in range(1,count+1):
                self.create(mode)
                before=snap(self.root)
                calls=[]
                orig=Path.rename
                def fail(p,d):
                    orig(p,d)
                    calls.append(p)
                    if len(calls)==n: raise OSError('arrêt après renommage')
                with patch.object(Path,'rename',fail),self.assertRaises(OSError):
                    self.runrot()
                if n<count: self.blocked()
                for _,files,c in self.lots[-10:]:
                    self.assertEqual(c.read_bytes(),r.marker(files))
                self.recover()
                self.assertEqual(before,snap(self.root))
    def test_restore_interrupted(self):
        for mode in ('pair','email'):
            self.create(mode)
            before=snap(self.root)
            self.runrot()
            orig=Path.rename
            def fail(p,d):
                orig(p,d)
                if d.is_file(): raise OSError('arrêt')
            with patch.object(Path,'rename',fail),self.assertRaises(OSError):
                self.recover()
            self.blocked()
            self.recover()
            self.assertEqual(before,snap(self.root))
    def test_conflict(self):
        for mode in r.ROOTS:
            self.create(mode)
            self.runrot()
            p=self.lots[0][1][0]
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(b'collision')
            before=snap(self.root)
            with self.assertRaises(ValueError): self.recover()
            self.assertEqual(before,snap(self.root))
    def test_bad_quarantine(self):
        for mode in r.ROOTS:
            self.create(mode)
            self.runrot()
            q=next(self.root.glob('.quarantine-*'))
            (q/self.lots[0][1][0].name).write_bytes(b'corrupt')
            before=snap(self.root)
            with self.assertRaises(ValueError): self.recover()
            self.assertEqual(before,snap(self.root))
    def test_empty_pending(self):
        self.create()
        before=snap(self.root)
        with patch.object(Path,'rename',side_effect=OSError('arrêt')), self.assertRaises(OSError):
            self.runrot()
        self.blocked()
        self.recover()
        self.assertEqual(before,snap(self.root))
    def test_invalid_header_matching_hash(self):
        for mode in ("email","v2"):
            files,c=self.create(mode)
            files[0].write_bytes(b"fixture")
            c.write_bytes(r.marker(files))
            self.blocked()
    def test_legacy(self):
        self.create("email")
        old=self.root/"rap_app_backend_20260101_000000.sql.gz"
        old.write_bytes(b"fixture")
        self.runrot()
        self.assertEqual(old.read_bytes(),b"fixture")
        self.assertEqual(len(r.inventory(self.root,"email")),10)
    def test_enospc(self):
        self.create()
        with patch.object(os,'fsync',side_effect=OSError(errno.ENOSPC,'simulation')):
            self.blocked()
    def test_concurrent(self):
        for mode in r.ROOTS:
            self.create(mode)
            for lock in ('-s','-x'):
                with subprocess.Popen(['flock',lock,str(self.root),'sh','-c','echo ready; read a'],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
                    self.assertEqual(p.stdout.readline(),b'ready\n')
                    try: self.blocked()
                    finally: p.communicate(b'end\n')
            self.runrot()
    def test_wrong_fd_and_date(self):
        self.create()
        with self.assertRaises(ValueError):
            r.rotate(self.root,self.mode,self.lots[0][0],self.fd)
        with self.assertRaises(ValueError):
            r.rotate(self.root,self.mode,self.lots[-1][0],1)
    def test_key(self):
        k=Path('/etc/rap-app/backup.age.pub')
        for mode in (0o644,0o666,0o664):
            def fake(p):
                return Mock(st_uid=0,st_mode=(stat.S_IFREG|mode if p==k else stat.S_IFDIR|0o755),
                            st_nlink=1,st_size=63)
            with patch.object(Path,'lstat',fake),patch.object(Path,'read_bytes',return_value=b'age1'+b'a'*58+b'\n'):
                if mode==0o644: r.keycheck(k)
                else:
                    with self.assertRaises(ValueError): r.keycheck(k)
    def test_installer(self):
        import runpy, hashlib
        install = runpy.run_path('install-module.py')
        publish = install['publish']
        src = self.t/'candidate'
        dest = self.t/'rotation10.py'
        src.write_bytes(b'raise RuntimeError("never execute")\n')
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        with self.assertRaises(SystemExit):
            publish(src,self.t,'0'*64)
        self.assertFalse(dest.exists())
        dest.symlink_to(self.t/'absent')
        with self.assertRaises(SystemExit):
            publish(src,self.t,digest)
        dest.unlink()
        with patch.object(os,'link',side_effect=OSError('interruption')), self.assertRaises(OSError):
            publish(src,self.t,digest)
        self.assertEqual(list(self.t.iterdir()),[src])
        publish(src,self.t,digest)
        self.assertEqual(dest.read_bytes(),src.read_bytes())
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode),0o644)
        with self.assertRaises(SystemExit):
            publish(src,self.t,digest)
        with self.assertRaises(SystemExit):
            install['verify'](dest,0o644)

    def test_installer_modes(self):
        import runpy
        verify = runpy.run_path('install-module.py')['verify']
        for uid,gid,mode,links in [(0,0,0o600,1),(1,0,0o600,1),(0,1,0o600,1),
                                   (0,0,0o620,1),(0,0,0o600,2)]:
            obj=Mock(st_uid=uid,st_gid=gid,st_mode=stat.S_IFREG|mode,st_nlink=links)
            with patch.object(Path,'lstat',return_value=obj):
                if (uid,gid,mode,links)==(0,0,0o600,1):
                    verify(self.t,0o600)
                else:
                    with self.assertRaises(SystemExit):
                        verify(self.t,0o600)


if __name__=='__main__':
    unittest.main(verbosity=2)
