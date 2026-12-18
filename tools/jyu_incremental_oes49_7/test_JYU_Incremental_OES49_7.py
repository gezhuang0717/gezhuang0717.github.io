import contextlib, io, tempfile, unittest
from pathlib import Path
import JYU_Incremental_OES49_7 as p

class IncrementalTest(unittest.TestCase):
    def test_six_language_repair_and_transaction(self):
        c=p.generator()
        with tempfile.TemporaryDirectory() as d:
            home=Path(d); root=home/'web';root.mkdir()
            def put(rel,data):
                f=root/rel;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
            data={f'js/{name}':('new '+name).encode() for name in c.CHART_JS+c.PT_JS}
            data['css/nuclear-3d-studio.css']=b'new CSS'
            data['oes/ld.html']=b'<html>LD</html>'
            data['oes/manuscript/EN/figures/fig1_kernels.png']=b'test image fixture'
            orig=p.ASSETS;p.ASSETS={k:(p.git_blob(v),len(v)) for k,v in data.items()}
            self.addCleanup(setattr,p,'ASSETS',orig)
            asset=lambda name: '<script defer src="/~zgexy/js/'+name+'?v=old"></script>'
            css='<link rel="stylesheet" href="/~zgexy/css/extended/zg-rainbow.css"><link rel="stylesheet" href="/~zgexy/css/nuclear-3d-studio.css?v=old">'
            put('css/extended/zg-rainbow.css',b'old rainbow unchanged')
            for lang in c.LANGS:
                lab,games,panel=c.source_pages(lang)
                put(lab,(css+'<section data-independent-panels></section><section id="nuclide-chart" data-labels="{}"></section>'+''.join(asset(n) for n in c.CHART_JS if n!='mass-quantity-menu.js')).encode())
                put(games,(css+'<section id="g-ptable"></section>'+''.join(asset(n) for n in c.PT_JS)).encode())
                put(panel,css.encode())
                put('CoN_PT/'+c.page_name(lang),(c.MARKER+'<main class="conpt-shell" data-modules="[broken"></main>').encode())
            put('js/physics.js',data['js/physics.js'])
            put('unrelated.txt',b'preserve me')
            def snapshot():return {f.relative_to(root).as_posix():p.sha(f.read_bytes()) for f in root.rglob('*') if f.is_file()}
            original=snapshot();calls=[]
            def fetch(rel,record):calls.append(rel);return data[rel]
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                files=p.prepare_incremental(root,fetch)
                assert 'js/physics.js' not in calls
                assert len(calls)==len(data)-1
                assert snapshot()==original
                for lang in c.LANGS:
                    lab,*_=c.source_pages(lang)
                    assert 'mass-quantity-menu.js' in c.Extract(files[lab].decode()).scripts
                    page=files['CoN_PT/'+c.page_name(lang)].decode()
                    expected=[c.BASE+'js/'+n+'?v='+p.sha(data['js/'+n]) for n in ('nuclear-3d-core.js','nuclear-3d-render.js','nuclear-studio-workspace.js','nuclear-3d-ui.js')]
                    c.validate_studio_manifest(page,expected,c.page_name(lang))
                z,m=p.package(files)
                p.deploy(root,home,z,m,'--preview')
                assert snapshot()==original
                def fail(*args):raise RuntimeError('mock verification failure')
                with self.assertRaises(RuntimeError):p.deploy(root,home,z,m,'--apply',fail)
                assert snapshot()==original
                p.deploy(root,home,z,m,'--apply',lambda r,m:p.verify_all(r,m,False))
                calls.clear()
                next_files=p.prepare_incremental(root,fetch)
                assert not calls
                z2,m2=p.package(next_files)
                assert p.plan(root,z2,m2)==[]
                assert (root/'unrelated.txt').read_bytes()==b'preserve me'
                backup=next(home.glob('jyu-oes-backup-*/verified.txt')).parent
                rows=__import__('json').loads((backup/'manifest.json').read_text())['rows']
                p.restore(root,backup,rows)
                assert snapshot()==original

if __name__=='__main__':unittest.main()
