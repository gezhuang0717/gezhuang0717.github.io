#!/usr/bin/env python3
"""Build a small, intact OES49 patch from pinned Git blobs; no server changes."""
import argparse, hashlib, re, urllib.request, zipfile
from pathlib import Path
PIN = 'c357f1df4e1db357a46978b5e297d6855c2eb626'
FILES = {
  "static/js/mass-quantity-menu.js": "1c541f5025c8b2c12840d0d1f7b3495336a72b79",
  "static/js/mass-surface.js": "0f3bd69b4b3b070e41d6cd3f77f7757330d6bfaa",
  "static/js/measured-masses-ui.js": "e161dc3dd699ef0c4f1fdf45ee7c946755eac9d0",
  "static/js/measured-masses.js": "4f2d035176e02b8028769e8e846a1549ae478b49",
  "static/js/nuclear-3d-ui.js": "1adbaf03fa1a137929ae0001acf09d9beb6a6233",
  "static/js/nuclear-studio-workspace.js": "a5357a2f95ad0b306542d37a665ea12e5f9df604",
  "static/js/nuclide-chart.js": "a15eb1beb93f0c9e12651e94bd23a0c06e3b666e",
  "static/js/physics.js": "4c61da97b3ac7f0077ab523875f35b2099cc2585",
  "static/data/ame2026.json": "63b7ca792f4098c0f1d4b713d44f7b1b8bf499a5",
  "static/data/examples/published-mass-inputs/ag95-97.csv": "5e205f8a7a0637ec2f088b9ed21bd6bf2a5e30dd",
  "static/data/examples/published-mass-inputs/br84.csv": "a72f574df31c48357ed9a40f51c9a334937e4911",
  "static/data/examples/published-mass-inputs/ce151.csv": "1a20bc3e194f65a12b3342f1e8fe9cb7d9121186",
  "static/data/examples/published-mass-inputs/cu76.csv": "b4d757909561f32a1aba47373385dc55eb0df895",
  "static/data/examples/published-mass-inputs/la148-153.csv": "5c9a93e77aa655041b507e35e63e88bb49082f77",
  "static/data/examples/published-mass-inputs/pd115.csv": "574663123335febfd0ba36c8ec72e29aa1589fbb",
  "static/data/examples/published-mass-inputs/tc104-106.csv": "9290e72423c92946ae8bfd13f8eef463e3e5abfc",
  "static/oes/index.html": "ede4cd769953f175eb1ea4f4fda5eba678eef062",
  "static/oes/lab.js": "8e8d3cdbfdc5d509c37ef74fd159d058a44f4531",
  "static/oes/ld.html": "ccaae0e57c8f590c5e0e3f0eb0764e60913ff65d",
  "static/oes/ld.js": "4b62ffa01a97279e56ac21b2383bb45c2bb7ba1c",
  "static/oes/figures.html": "e2424d94b7a5fe55a7aeb687fea846f616b43fc6"
}
HERE = Path(__file__).resolve().parent
def blob_sha(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-root',type=Path,help='Optional checkout containing exact pinned source files')
    parser.add_argument('--out',type=Path,default=HERE/'JYU-OES49')
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.out/'changes.zip','w',zipfile.ZIP_DEFLATED,compresslevel=9) as pack:
        for path,expected in sorted(FILES.items()):
            if args.local_root is not None:
                data=(args.local_root/path).read_bytes()
            else:
                url='https://raw.githubusercontent.com/gezhuang0717/gezhuang0717.github.io/'+PIN+'/'+path
                with urllib.request.urlopen(url,timeout=60) as response:
                    data=response.read(12*1024**2)
            if blob_sha(data)!=expected:
                raise RuntimeError('Git blob mismatch: '+path)
            pack.writestr(path.removeprefix('static/'),data)
    digest=hashlib.sha256((args.out/'changes.zip').read_bytes()).hexdigest()
    updater=(HERE/'jyu_patch.template.py').read_text()
    (args.out/'jyu_patch.py').write_text(updater.replace("PAYLOAD = 'BUILD_REQUIRED'","PAYLOAD = '"+digest+"'"))
    (args.out/'test_patch.py').write_bytes((HERE/'test_patch.py').read_bytes())
    print('Verified',len(FILES),'pinned assets; output',args.out,'archive SHA256',digest)
    print('Next: cd into the output directory, python3 jyu_patch.py --test, then --preview.')
if __name__=='__main__':main()
