"""Build a reproducible ZIP of source, launchers, docs, tests and public fixtures."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import argparse, hashlib
root=Path(__file__).resolve().parent
single=['bridge.py','build_release.py','make_examples.py','DEMO.cmd','START.cmd','WORKSPACE.cmd','LAUNCH.cmd','ABSS-IMPORT.cmd','DESIGN.md','README.md','START-HERE.html']
patterns=['bridge/*.py','bridge/ui/*.html','bridge/ui/*.css','bridge/ui/*.js','tests/*.py','windows/*.ps1','examples/*.csv','examples/*.tsv','examples/*.json','examples/*.txt','evidence/*.md','evidence/*.txt','evidence/demo/*.tsv','evidence/demo/*.json']
def build(out):
    source=[root/n for n in single]
    for pat in patterns:source.extend(p for p in root.glob(pat) if p.is_file())
    # Only named safe synthetic screenshots: the MCP config screen includes temporary executable paths.
    for n in ('01-demo-overview','02-overdue','03-draft-review','05-mobile-overview','06-empty-workspace','07-profile-wizard','08-activate-reviewed'):
        source.append(root/'evidence/screenshots'/(n+'.png'))
    data={str(p.relative_to(root)).replace('\\','/'):p.read_bytes() for p in source}
    manifest=''.join(hashlib.sha256(v).hexdigest()+'  '+n+'\n' for n,v in sorted(data.items()))
    data['MANIFEST-SHA256.txt']=manifest.encode('utf-8')
    out.parent.mkdir(exist_ok=True,parents=True)
    with ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,b in sorted(data.items()):
            info=ZipInfo('ABSS-Export-Bridge-0.3/'+name,(2026,1,1,0,0,0))
            info.create_system=3;info.external_attr=0o100644<<16;info.compress_type=ZIP_DEFLATED
            z.writestr(info,b,compresslevel=9)
    return hashlib.sha256(out.read_bytes()).hexdigest()
if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('output',type=Path);a=args.parse_args()
    print(build(a.output),' ',a.output.name)
