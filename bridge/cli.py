import argparse, os, shutil, sys
from .core import *
from .drafts import stage,preview
from .table import table
from .server import serve
from .wizard import build_profile
from .abss import Abss,menu as abss_menu
BASE=Path(__file__).resolve().parents[1]
def default_root():
    base=os.environ.get('LOCALAPPDATA') if os.name=='nt' else os.environ.get('XDG_DATA_HOME')
    return Path(base) / 'ABSS-Export-Bridge' if base else Path.home()/'.local/share/ABSS-Export-Bridge'
def demo(w):
    need(not w.root.exists() or not any(w.root.iterdir()),'Demo needs a fresh or empty workspace; never mix it with real records')
    w.init()
    for p in sorted((BASE/'examples').iterdir()):
        if p.is_file():exclusive(w.inp(p.name),read(p))
    w.activate('ar.control.json');w.activate('pnl.control.json')
    return w.status()
def parser():
    p=argparse.ArgumentParser(description='ABSS companion: export reports, and journal import that a person approves')
    p.add_argument('--workspace',type=Path);s=p.add_subparsers(dest='cmd',required=True)
    for k in ('init','demo','status','pnl','serve','config','menu'):s.add_parser(k)
    q=s.add_parser('gui');q.add_argument('--demo',action='store_true');q.add_argument('--no-browser',action='store_true',help=argparse.SUPPRESS)
    q=s.add_parser('inspect');q.add_argument('file');q.add_argument('--format',choices=['comma','tab','xlsx'],required=True)
    q=s.add_parser('profile');q.add_argument('file');q.add_argument('--kind',choices=['ar','pnl'],required=True);q.add_argument('--format',choices=['comma','tab','xlsx'],required=True)
    q=s.add_parser('activate');q.add_argument('control')
    q=s.add_parser('overdue');q.add_argument('--limit',type=int,default=100);q.add_argument('--offset',type=int,default=0)
    q=s.add_parser('balance');q.add_argument('customer')
    q=s.add_parser('preview');q.add_argument('draft')
    q=s.add_parser('abss',help='direct journal import');q.add_argument('step',nargs='?',default='menu',choices=['menu','check','setup','rehearse','pending','approve','recheck']);q.add_argument('id',nargs='?')
    for k in ('stage','demo-file'):
        q=s.add_parser(k);q.add_argument('draft');q.add_argument('template')
    return p
def choose(w,patterns):
    choices=[p for p in sorted((w.root/'inbox').iterdir()) if any(p.name.lower().endswith(x) for x in patterns)]
    need(bool(choices),'No matching files in inbox')
    for ix,p in enumerate(choices,1):print(f'  {ix}. {p.name}')
    s=input('Choose number (Enter to cancel): ').strip()
    need(s.isdecimal() and 1<=int(s)<=len(choices),'Selection cancelled or invalid')
    return choices[int(s)-1].name
def menu(w):
    w.init()
    while True:
        print('\nABSS EXPORT BRIDGE | Local only | This menu never posts to ABSS\nWorkspace:',w.root)
        print('1 Status   2 Inspect export   3 Activate control profile\n4 Overdue  5 Customer balance   6 Profit & loss\n7 Preview draft   8 Stage review   9 MCP config   P Create report profile   D Stage fixed demo file   0 Exit')
        try:
            q=input('Choose: ').strip()
            if q=='0':break
            if q=='1':d=w.status()
            elif q=='2':
                name=choose(w,['.csv','.txt','.tsv','.xlsx']);fmt=input('Format (comma/tab/xlsx): ').strip();d=inspect_file(w,name,fmt)
            elif q.lower()=='p':
                name=choose(w,['.csv','.txt','.tsv','.xlsx']);d=build_profile(w,name,input('Report type (ar/pnl): ').strip(),input('Format (comma/tab/xlsx): ').strip())
            elif q=='3':d=w.activate(choose(w,['.control.json']))
            elif q=='4':d=age(w.read('ar'))
            elif q=='5':d=balance(w.read('ar'),input('Exact customer ID: ').strip())
            elif q=='6':d=pnl(w.read('pnl'))
            elif q=='7':d=preview(json_read(read(w.inp(choose(w,['.json'])),200000)))
            elif q.lower() in ('8','d'):d=stage(w,choose(w,['.json']),choose(w,['.template.json']),demo_file=q.lower()=='d')
            elif q=='9':d=config(w)
            else:continue
            show(d)
        except (Error,OSError,TypeError,KeyError) as e:print('Stopped:',str(e) if isinstance(e,Error) else 'Unavailable or invalid file')
        except EOFError:break
def config(w):
    return {'mcpServers':{'abss-export-bridge':{'command':sys.executable,'args':['-I',str(BASE/'bridge.py'),'--workspace',str(w.root),'serve']}}}
def inspect_file(w,name,fmt):
    b=read(w.inp(name));headers,rows=table(b,name,fmt);return {'source':name,'source_sha256':digest(b),'headers':headers,'data_rows':len(rows),'note':'Copy independent totals from the original ABSS report; inspecting is not reconciliation.'}
def abss(w,step,pid):
    a=Abss(w)
    if step in ('menu','setup','approve','recheck'):need(sys.stdin.isatty(),'This step needs a person at the console')
    if step in ('approve','recheck'):need(pid is not None,'Add the proposal ID, such as J001')
    if step=='check':return a.check()
    if step=='pending':return a.status(pid)
    w.init()
    if step=='menu':return abss_menu(a,show)
    try:
        if step=='setup':return a.setup()
        if step=='rehearse':return a.rehearse()
        return a.approve(pid) if step=='approve' else a.recheck(pid)
    except (EOFError,KeyboardInterrupt):raise Error('Stopped at the keyboard. Check the proposal list before trying again.') from None
def show(x):print(json.dumps(x,indent=2,ensure_ascii=True))
def main(argv=None):
    a=parser().parse_args(argv);root=a.workspace or default_root()
    if a.cmd=='gui' and a.demo and a.workspace is None:root=root.with_name('ABSS-Bridge-Synthetic-Demo-v02')
    try:
        w=Workspace(root)
        k=a.cmd
        if k=='init':w.init();d={'workspace':str(w.root),'inbox':str(w.root/'inbox')}
        elif k=='demo':d=demo(w)
        elif k=='status':d=w.status()
        elif k=='inspect':d=inspect_file(w,a.file,a.format)
        elif k=='profile':d=build_profile(w,a.file,a.kind,a.format)
        elif k=='activate':d=w.activate(a.control)
        elif k=='overdue':d=age(w.read('ar'),a.offset,a.limit)
        elif k=='balance':d=balance(w.read('ar'),a.customer)
        elif k=='pnl':d=pnl(w.read('pnl'))
        elif k=='preview':d=preview(json_read(read(w.inp(a.draft),200000)))
        elif k in ('stage','demo-file'):d=stage(w,a.draft,a.template,demo_file=k=='demo-file')
        elif k=='serve':serve(w);return 0
        elif k=='abss':
            d=abss(w,a.step,a.id)
            if d is None:return 0
        elif k=='menu':menu(w);return 0
        elif k=='gui':
            from .gui import launch
            launch(w,a.demo,not a.no_browser);return 0
        else:d=config(w)
        show(d);return 0
    except (Error,OSError,KeyError,TypeError) as e:
        print('Stopped:',str(e) if isinstance(e,Error) else 'Invalid input or unavailable workspace',file=sys.stderr);return 2
