import os,io,contextlib,tempfile,json,sys
from pathlib import Path
import jyu_patch as p
def run():
    for compressed in (False,True):
        simulate(compressed)
def simulate(compressed):
    if not __debug__: raise RuntimeError('Run without -O')
    blob=Path(__file__).with_name('changes.zip').read_bytes()
    assets=p.unpack(blob)
    try:p.unpack(blob+b'x')
    except ValueError:pass
    else:raise AssertionError
    with tempfile.TemporaryDirectory() as d:
        home=Path(d).resolve()
        root=home/'web'
        def write(rel,b):
            f=root/rel;f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(b)
        for key in ['js/ame-evaluated.js','js/chain-plot.js','notes.txt']:write(key,b'untouched')
        page='<section data-nuclide-chart data-ame=/~zgexy/data/ame2026.json><select name=nc-mass-published-set disabled></select></section>'+''.join('<script defer src=/~zgexy/'+k+'?v=old></script>' for k in assets if k.startswith('js/'))
        for lang in p.LANGS:
            write(lang+'lab/index.html',page.encode())
        for lang in ('index','zh','de','fi','ja','fr'):write('CoN_PT/'+lang+'.html',page.encode())
        write('js/physics.js',b'x'*60000)
        write('data/ame2026.json',assets['data/ame2026.json'])
        if compressed:
            write('.htaccess',b'AddEncoding gzip .js .html\n')
            write('CoN_PT/.htaccess',b'RemoveEncoding .html\n')
            for path in [*root.glob('**/lab/index.html'),root/'js/physics.js',root/'data/ame2026.json']:
                path.write_bytes(p.gzip.compress(path.read_bytes(),mtime=1234))
        def snapshot():return {f.relative_to(root).as_posix():p.sha(f.read_bytes()) for f in root.rglob('*') if f.is_file()}
        old=snapshot()
        assert not p.matrix_ok(b'AMC1bad')
        try:p.prepare(root,blob,lambda:b'bad')
        except ValueError as e:assert 'Invalid covariance' in str(e)
        else:raise AssertionError
        original_checker=p.matrix_ok
        if os.environ.get('TEST_MATRIX'):
            matrix=Path(os.environ['TEST_MATRIX']).read_bytes()
            assert p.matrix_ok(matrix)
        else:
            matrix=b'test-only';p.matrix_ok=lambda data:data==matrix
        files=p.prepare(root,blob,lambda:matrix)
        assert p.is_gzip(files['lab/index.html'])==compressed
        assert p.is_gzip(files['js/physics.js'])==compressed
        assert p.is_gzip(files['oes/index.html'])==compressed
        assert not p.is_gzip(files['CoN_PT/index.html'])
        assert all(b'la148-153' in p.decoded(v) and b'ce151' in p.decoded(v) and b'?v=old' not in p.decoded(v) for k,v in files.items() if k.endswith('.html') and not k.startswith('oes/'))
        z,m=p.package(files)
        rows=p.plan(root,z,m)
        assert len(rows)==len(assets)+12
        req=p.storage_requirements(rows)
        orig=p.atomic
        observed=[0,0]
        def tracked(r,k,expected,data,mode):
            current=len((r/k).read_bytes()) if (r/k).exists() else 0
            observed[1]=max(observed[1],observed[0]+len(data))
            observed[0]+=len(data)-current
            orig(r,k,expected,data,mode)
        def fail(*args):raise RuntimeError('simulated verification failure')
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            p.deploy(root,home,z,m,'--preview')
            assert snapshot()==old
            try:p.deploy(root,home,z,m,'--apply',fail)
            except RuntimeError as e:assert 'simulated' in str(e)
            else:raise AssertionError
            assert snapshot()==old
            p.atomic=tracked
            p.deploy(root,home,z,m,'--apply',lambda r,m:p.verify_all(r,m,False))
            p.atomic=orig
            assert observed==[req['net_allocated_estimate'],req['peak_extra_estimate']]
            assert all(p.sha(p.decoded((root/k).read_bytes()))==m['decoded'][k] for k in files)
            from unittest.mock import patch
            from urllib.parse import urlsplit
            def serve(request,timeout):
                k=urlsplit(request.full_url).path.split('/~zgexy/')[1]
                if k.endswith('/'): k+='index.html'
                data=(root/k).read_bytes()
                reply=io.BytesIO(data)
                reply.headers={'Content-Encoding':'gzip'} if p.is_gzip(data) else {}
                reply.geturl=lambda:request.full_url
                return reply
            with patch.object(p.urllib.request,'urlopen',serve):
                p.verify_all(root,m)
            assert p.prepare(root,blob,fail)==files
            assert p.plan(root,z,m)==[]
            backup=next(home.glob('jyu-oes-backup-*/verified.txt')).parent
            p.restore(root,backup,rows)
            assert snapshot()==old
        (root/'escape').symlink_to(home)
        try:p.target(root,'escape/file.js')
        except ValueError:pass
        else:raise AssertionError
        p.matrix_ok=original_checker
        print('PASS 12 HTML routes, preview, byte accounting, apply, disk and mock HTTP hashes, no-op, automatic and manual restore, corrupt input and symlink rejection')
        print('Mixed gzip' if compressed else 'Plain', 'fixture only',req)
