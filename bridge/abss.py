"""Operator-approved journal import through ABSS's own ODBC Direct driver (Windows only).

An MCP client can only propose a journal. It reaches ABSS when a person approves it in the console,
and only if this exact ABSS and driver version has passed a rehearsal on a copy of the sample company.
"""
import getpass, shutil, subprocess
from datetime import timezone
from .common import *
HELPER=Path(__file__).resolve().parents[1]/'windows'/'Abss-Odbc.ps1'
MARK=b'@@ABSS-BRIDGE@@'
SETUP_FIRST='Direct import is not set up. Run ABSS-IMPORT.cmd and choose Setup.'
# ABSS 2.4.1 stores 3 February as 2 March if given the wrong one of these, and reports success either way.
DATE_FORMATS=('dd/MM/yyyy','MM/dd/yyyy','yyyy-MM-dd')
BLOCKED=('importing','needs_review','imported')
class NoReply(Error):
    """The helper never answered, so the outcome inside ABSS is unknown."""
def call_helper(action,timeout=60,**fields):
    need(os.name=='nt','Direct import needs Windows with ABSS installed')
    ps=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'SysWOW64/WindowsPowerShell/v1.0/powershell.exe'
    need(ps.exists(),'32-bit Windows PowerShell is missing; the ABSS driver needs it')
    # RemoteSigned applies to this one process and runs local scripts without changing the PC's policy.
    cmd=[str(ps),'-NoProfile','-NonInteractive','-ExecutionPolicy','RemoteSigned','-File',str(HELPER)]
    try:r=subprocess.run(cmd,input=json.dumps(dict(fields,action=action)).encode('ascii'),capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired:raise NoReply('ABSS did not answer in time') from None
    # The driver writes its own diagnostics, including PATH, to stdout. Never repeat them.
    found=[l for l in r.stdout.splitlines() if l.startswith(MARK)]
    if not found:raise NoReply('The ABSS helper stopped without an answer. If you downloaded a ZIP, right-click it, choose Properties > Unblock, and extract it again.')
    reply=json_read(found[-1][len(MARK):])
    need(reply.get('ok') is True,'ABSS: '+str(reply.get('error','unknown error'))+hint(reply.get('code')))
    return reply['data']
def hint(code):
    if code in (20010,20093,20095,20096,20098):return ' (writing to a real company needs a valid ABSS developer key)'
    if code==20088:return ' (ask ABSS to register this company file for ODBC access)'
    return ''
def version(s):return tuple(int(x) for x in re.findall(r'\d+',s))
def plain(x,most=255):
    need(type(x) is str and len(x)<=most and x==x.strip() and re.fullmatch(r'[\x20-\x7e]*',x),f'Text for ABSS must be plain English characters, at most {most}')
    return x
def account(x):
    need(type(x) is str and re.fullmatch(r'[1-9]-?[0-9]{4}',x),'Account numbers look like 6-1234');return x.replace('-','')
def check_journal(j):
    obj(j,'number date memo lines')
    # ABSS silently shortens or replaces journal numbers that do not fit its eight characters.
    need(type(j['number']) is str and re.fullmatch(r'[A-Za-z0-9]{1,8}',j['number']),'Journal number must be 1 to 8 letters or digits')
    day(j['date']);need(len(plain(j['memo']))>0,'Journal memo is required')
    need(type(j['lines']) is list and 2<=len(j['lines'])<=100,'A journal needs 2 to 100 lines')
    lines=[];debit=credit=0
    for l in j['lines']:
        obj(l,'account debit credit memo');dr=money(l['debit']);cr=money(l['credit'])
        need(dr>=0 and cr>=0 and (dr>0)!=(cr>0),'Each line needs one positive debit or credit')
        debit+=dr;credit+=cr;lines.append({'account':account(l['account']),'debit':fmt(dr),'credit':fmt(cr),'memo':plain(l['memo'])})
    need(debit==credit,'Debits and credits must be equal')
    need(len({l['account'] for l in lines})>=2,'A journal needs at least two different accounts')
    return {'number':j['number'],'date':j['date'],'memo':j['memo'],'lines':lines,'total':fmt(debit)}
def cents(x):return round(float(x)*100)
def differences(journal,added,accounts):
    """Compare what ABSS stored with what was approved. An empty list means they match exactly."""
    if len(added)!=1:return [f'expected 1 new journal, found {len(added)}']
    a=added[0];out=[];number={x['AccountID']:x['AccountNumber'].replace('-','') for x in accounts}
    for name,want,got in (('number',journal['number'].upper(),str(a['GeneralJournalNumber']).upper()),('date',journal['date'],a['TransactionDate']),('memo',journal['memo'],a['Memo'])):
        if want!=got:out.append(f'{name} is {got!r}, expected {want!r}')
    want=sorted((l['account'],money(l['debit'])-money(l['credit']),l['memo']) for l in journal['lines'])
    for field in ('TaxExclusiveAmount','TaxInclusiveAmount'):
        got=sorted((number.get(l['AccountID'],'?'),cents(l[field]),l['LineMemo']) for l in a['lines'])
        if want!=got:out.append('lines differ: '+json.dumps([[x,fmt(y),z] for x,y,z in got]));break
    return out
class Abss:
    def __init__(self,w,helper=call_helper):
        self.w=w;self.root=w.root/'abss';self.helper=helper
    def configured(self):return (self.root/'target.json').is_file()
    def load(self,name):return json_read(read(self.root/name))
    def target(self):
        need(self.configured(),SETUP_FIRST);return self.load('target.json')
    def folder(self,*names):
        p=self.root.joinpath(*names);local(p).mkdir(mode=0o700,parents=True,exist_ok=True);return p
    # --- versions -----------------------------------------------------------------------------------
    def discover(self):
        d=self.helper('discover');need(d['programs'],'ABSS Accounting or Premier was not found on this PC')
        need(d['drivers'],'The ABSS ODBC Direct driver is not installed. Its installer is in the ODBCDirect folder inside the ABSS folder.')
        prog=max(d['programs'],key=lambda p:version(p['file_version']))
        country=prog['title'].split()[-1];fits=[x for x in d['drivers'] if x['name'].startswith('ABSS'+country)] or d['drivers']
        drv=max(fits,key=lambda x:version(x['name']))
        return {'program':prog,'driver':drv,'running':d['running'],'fingerprint':{'abss':prog['file_version'],'exe_sha256':prog['exe_sha256'],'driver':drv['name'],'dll_sha256':drv['dll_sha256'],'short_date':d['short_date']}}
    def rehearsed(self,found):
        """The rehearsal record if it covers this exact ABSS, driver and Windows date setting, else None."""
        if not (self.root/'rehearsal.json').is_file():return None
        r=self.load('rehearsal.json');return r if r['fingerprint']==found['fingerprint'] else None
    def conn(self,found,database,user,password,key=''):
        return {'driver':found['driver']['name'],'exe':found['program']['exe'],'database':str(database),'user':user,'password':password,'key':key}
    # --- sample-company rehearsal ---------------------------------------------------------------------
    def rehearse(self,tell=print):
        found=self.discover();need(not found['running'],'ABSS is open. Save your work, close it, then try again.')
        sample=found['program']['sample'];need(sample,'The Clearwtr.MYO sample company is missing from the ABSS folder')
        self.folder();passed=self.root/'rehearsal.json';passed.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory(dir=self.root,prefix='rehearsal-',ignore_cleanup_errors=True) as t:
            copies=[Path(t)/f'sample{n}.myo' for n in range(len(DATE_FORMATS))];shutil.copyfile(sample,copies[0]);c=self.conn(found,copies[0],'Administrator','')
            tell('Testing with a temporary copy of the sample company. ABSS may open and close by itself.')
            company=self.helper('company',**c);year=company['info']['CurrentFinancialYear']
            costs=[a for a in company['accounts'] if a['AccountClassificationID']=='EXP' and a['AccountTypeID']=='D' and a['IsInactive']=='N'][:2]
            need(len(costs)==2,'The sample company has no usable test accounts');x,y=(a['AccountNumber'] for a in costs)
            tax=self.tax_code(company)
            # 3 February exposes swapped days and months; the apostrophe exposes quoting mistakes.
            good=check_journal({'number':'BRGTEST1','date':f'{year}-02-03','memo':"Bridge's rehearsal",'lines':[
                {'account':x,'debit':'100.10','credit':'0','memo':'First line'},{'account':x,'debit':'23.35','credit':'0','memo':"Second line's memo"},{'account':y,'debit':'0','credit':'123.45','memo':''}]})
            tried=[]
            for copy,style in zip(copies,DATE_FORMATS):
                # A fresh copy each time, so a date ABSS misread cannot affect the next attempt.
                if not copy.exists():shutil.copyfile(sample,copy)
                c=self.conn(found,copy,'Administrator','');r=self.send(c,good,company,tax,style)
                if r['status']=='imported':break
                tried.append(style+': '+', '.join(r['messages']))
                if r['status']=='not_sent':break
            need(r['status']=='imported','Rehearsal failed. '+'; '.join(tried))
            tell(f'  Correct journal: imported and read back exactly (ABSS reads dates as {style}).')
            bad=dict(good,number='BRGTEST2',lines=[dict(l,account='69999' if l['account']==account(x) else l['account']) for l in good['lines']])
            r=self.send(c,bad,company,tax,style);need(r['status']=='rejected','Rehearsal failed: a journal with an unknown account was not cleanly refused')
            tell('  Journal with an unknown account: refused, nothing added.')
        atomic(passed,encoded({'schema':1,'fingerprint':found['fingerprint'],'date_format':style,'at':now()}))
        return {'rehearsal':'passed','abss':found['fingerprint']['abss'],'driver':found['fingerprint']['driver']}
    def tax_code(self,company):return 'N-T' if 'N-T' in company['tax_codes'] else ''
    # --- sending and checking -------------------------------------------------------------------------
    def send(self,c,journal,company,tax,style,before=None):
        """Import one journal, then decide the outcome from what ABSS stored, not from what it reported."""
        if before is None:before=self.helper('journals',**c,number=journal['number'],since_id=None)['max_id']
        try:sent=self.helper('import',timeout=240,**c,journal={k:journal[k] for k in ('number','date','memo','lines')},tax_code=tax,date_format=style)
        except NoReply as e:sent={'sent':True,'committed':None,'messages':[{'code':0,'text':str(e)}]}
        if not sent['sent']:return {'status':'not_sent','messages':[m['text']+hint(m['code']) for m in sent['messages']]}
        try:return self.outcome(c,journal,company,before,sent['messages'])
        except Error as e:return {'status':'needs_review','messages':['Could not read the journal back: '+str(e)]}
    def outcome(self,c,journal,company,before,notes=()):
        added=self.helper('journals',**c,number=journal['number'],since_id=before)['added']
        codes=sorted({m['code'] for m in notes if 0<m['code']<20000});messages=[m['text'] for m in notes]
        if codes:messages=[m['text'] for m in self.helper('messages',**c,codes=codes)['messages']] or messages
        if not added:return {'status':'rejected','messages':messages or ['ABSS added nothing and gave no reason']}
        diff=differences(journal,added,company['accounts'])
        return {'status':'needs_review' if diff else 'imported','messages':diff+messages}
    # --- the real company -----------------------------------------------------------------------------
    def setup(self,ask=input,tell=print,secret=getpass.getpass):
        found=self.discover();tell(f"Found {found['program']['title']} with driver {found['driver']['name']}.")
        db=local(ask('Full path of the company file (.myo): ').strip().strip('"'));need(db.is_file() and db.suffix.lower()=='.myo','That .myo file was not found')
        user=ask('ABSS user name [Administrator]: ').strip() or 'Administrator'
        key=ask('Developer key file, or Enter if you have none yet: ').strip().strip('"');need(not key or Path(key).is_file(),'That key file was not found')
        company=self.helper('company',**self.conn(found,db,user,secret('ABSS password (not saved; Enter if none): '),key));info=company['info']
        tell(f"Company: {info['CompanyName']}   Year: {info['CurrentFinancialYear']}");need(ask('Is this the right company? Type YES: ').strip()=='YES','Setup cancelled')
        self.folder()
        with self.w.lock():
            atomic(self.root/'accounts.json',encoded(self.postable(company)))
            atomic(self.root/'target.json',encoded({'schema':1,'company':info['CompanyName'],'serial_sha256':digest(info['SerialNumber'].encode()),'database':str(db),'user':user,'key_file':key}))
        return {'company':info['CompanyName'],'next':'Run the rehearsal' if not self.rehearsed(found) else 'Ready for proposals'}
    def postable(self,company):
        return {a['AccountNumber']:a['AccountName'] for a in company['accounts'] if a['AccountTypeID']=='D' and a['IsInactive']=='N'}
    def accounts(self):
        self.target();return self.load('accounts.json')
    def propose(self,journal):
        t=self.target();j=check_journal(journal);known={k.replace('-','') for k in self.accounts()}
        missing=sorted({l['account'] for l in j['lines']}-known);need(not missing,'Not a postable account in this company: '+', '.join(missing))
        with self.w.lock():
            for p in self.proposals():
                need(p['journal']['number'].upper()!=j['number'].upper() or p['status'] in ('discarded','rejected'),'Journal number already used by proposal '+p['id'])
            n=len(self.proposals())+1;need(n<=999,'Too many proposals; start a new workspace')
            pid=f'J{n:03}';self.folder('proposals')
            exclusive(self.root/'proposals'/(pid+'.json'),encoded({'schema':1,'id':pid,'company':t['company'],'created':now(),'journal':j}))
        return self.summary(pid)
    def proposals(self):
        d=self.root/'proposals'
        return [self.proposal(p.stem) for p in sorted(d.glob('J*.json'))] if d.is_dir() else []
    def proposal(self,pid):
        need(type(pid) is str and re.fullmatch(r'J[0-9]{3}',pid) and (self.root/'proposals'/(pid+'.json')).is_file(),'Unknown proposal')
        state=self.root/'results'/(pid+'.json');p=self.load(f'proposals/{pid}.json')
        return dict(p,**(json_read(read(state)) if state.is_file() else {'status':'pending','messages':[]}))
    def summary(self,pid):
        p=self.proposal(pid);j=p['journal'];out={'id':pid,'company':p['company'],'number':j['number'],'date':j['date'],'total':j['total'],'status':p['status'],'messages':p['messages']}
        if p['status'] in ('pending','rejected','not_sent'):out['next']='Waiting for a person to approve it in ABSS-IMPORT.cmd'
        return out
    def status(self,pid=None):return self.summary(pid) if pid else {'imports':[self.summary(p['id']) for p in self.proposals()[-50:]]}
    def record(self,pid,**state):self.folder('results');atomic(self.root/'results'/(pid+'.json'),encoded(dict({'messages':[],'at':now()},**state)))
    def open_company(self,found,t,password):
        c=self.conn(found,local(t['database']),t['user'],password,t['key_file']);company=self.helper('company',**c);info=company['info']
        need(info['CompanyName']==t['company'] and digest(info['SerialNumber'].encode())==t['serial_sha256'],'This is not the company chosen in Setup. Nothing was sent.')
        return c,company
    def approve(self,pid,ask=input,tell=print,secret=getpass.getpass):
        t=self.target();p=self.proposal(pid);j=check_journal({k:([{f:l[f] for f in ('account','debit','credit','memo')} for l in p['journal']['lines']] if k=='lines' else p['journal'][k]) for k in ('number','date','memo','lines')})
        need(p['company']==t['company'],'This proposal was made for another company')
        need(p['status'] not in BLOCKED+('discarded',),f"Proposal is {p['status']}; it cannot be sent again")
        found=self.discover();passed=self.rehearsed(found);need(passed,'ABSS, its driver or the Windows date setting is new or has changed since the last rehearsal. Run the rehearsal first.')
        need(not found['running'],'ABSS is open. Save your work, close it, then try again.')
        c,company=self.open_company(found,t,secret(f"ABSS password for {t['user']} (not saved; Enter if none): "));info=company['info']
        names={k.replace('-',''):v for k,v in self.postable(company).items()};need(all(l['account'] in names for l in j['lines']),'An account was removed, made inactive or turned into a header')
        need(info['LockPeriodIsActive']!='Y' or j['date']>info['LockPeriodDate'],f"ABSS is locked up to {info['LockPeriodDate']}")
        end=date(info['CurrentFinancialYear'],info['LastMonthInFinancialYear'],1)
        need((int(j['date'][:4]),int(j['date'][5:7]))>(end.year-1,end.month),'That date is in a closed financial year')
        before=self.helper('journals',**c,number=j['number'],since_id=None);need(before['same_number']==0,f"ABSS already has a journal numbered {j['number']}")
        tell(f"\nCompany  {t['company']}\nJournal  {j['number']}   {j['date']}   {j['memo']}\n")
        for l in j['lines']:tell(f"  {l['account'][0]}-{l['account'][1:]}  {names[l['account']][:28]:<28} {l['debit'] if l['debit']!='0.00' else '':>14} {l['credit'] if l['credit']!='0.00' else '':>14}  {l['memo'][:40]}")
        tell(f"  {'Total':<36}{j['total']:>14} {j['total']:>14}\n")
        answer=ask('Type the total to import it, D to discard it, or Enter to leave it: ').strip()
        if answer.upper()=='D':
            with self.w.lock():self.record(pid,status='discarded')
            return self.summary(pid)
        need(answer==j['total'],'Nothing was sent')
        with self.w.lock():
            need(self.proposal(pid)['status'] not in BLOCKED+('discarded',),'Another window already handled this proposal')
            source=Path(c['database']);saved=self.folder('backups')/f"{datetime.now():%Y%m%d-%H%M%S}-{pid}.myo"
            shutil.copyfile(source,saved);need(digest_file(source)==digest_file(saved),'The backup copy does not match; nothing was sent')
            tell('Backup saved: '+str(saved));self.record(pid,status='importing',before=before['max_id'],backup=saved.name)
            r=self.send(c,j,company,self.tax_code(company),passed['date_format'],before['max_id']);self.record(pid,before=before['max_id'],backup=saved.name,**r)
        return self.summary(pid)
    def recheck(self,pid,secret=getpass.getpass):
        """Settle an import whose outcome was unclear by reading ABSS again. Never sends anything."""
        t=self.target();p=self.proposal(pid);need(p['status'] in ('importing','needs_review'),'Only an unclear import can be rechecked')
        found=self.discover();c,company=self.open_company(found,t,secret(f"ABSS password for {t['user']} (not saved; Enter if none): "))
        with self.w.lock():self.record(pid,before=p['before'],backup=p['backup'],**self.outcome(c,p['journal'],company,p['before']))
        return self.summary(pid)
    def check(self):
        found=self.discover();return {'abss':found['program']['title'],'driver':found['driver']['name'],'abss_open':bool(found['running']),'rehearsed_for_this_version':bool(self.rehearsed(found)),'company':self.target()['company'] if self.configured() else None}
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def digest_file(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def menu(a,show,ask=input):
    while True:
        try:
            todo=[p for p in a.proposals() if p['status'] not in ('imported','discarded')]
            print('\nABSS DIRECT JOURNAL IMPORT | nothing is sent until you approve it\n')
            for p in todo:print(f"  {p['id']}  {p['journal']['number']:<8} {p['journal']['date']}  {p['journal']['total']:>14}  {p['status']}")
            if not todo:print('  No journals are waiting.')
            print('\n  Type an ID such as J001 to review it\n  C Check   S Setup   R Rehearse on the sample company   Q Quit')
            q=ask('Choose: ').strip().upper()
            if q=='Q':return
            if q=='C':show(a.check())
            elif q=='S':show(a.setup())
            elif q=='R':show(a.rehearse())
            elif q:
                unclear=a.proposal(q)['status'] in ('importing','needs_review');show(a.recheck(q) if unclear else a.approve(q))
        except (Error,OSError) as e:print('Stopped:',str(e) if isinstance(e,Error) else 'A file or folder is unavailable')
        except EOFError:return
