"""Direct-import rules, exercised against a fake ABSS. Nothing here needs Windows or ABSS."""
import copy,tempfile,unittest
from datetime import datetime
from pathlib import Path
from bridge.abss import Abss,NoReply,check_journal
from bridge.common import Error
from bridge.core import Workspace
from bridge import server
JOURNAL={'number':'JV0001','date':'2024-02-03','memo':'Office rent','lines':[{'account':'6-1100','debit':'1200.50','credit':'0','memo':'Feb'},{'account':'1-1110','debit':'0','credit':'1200.50','memo':''}]}
class FakeAbss:
    """Stores journals the way ABSS does. `twist` changes what it stores, as real ABSS sometimes does."""
    def __init__(self):
        self.version='26.3.0';self.running=[];self.journals=[];self.imports=0;self.twist=None;self.refuse=None;self.hang=False;self.name='Test Sdn Bhd';self.short_date='dd-MMM-yy';self.reads='%d/%m/%Y'
        self.accounts=[dict(AccountID=i,AccountNumber=n,AccountName=t,AccountTypeID=k,IsInactive=x,AccountClassificationID=c) for i,n,t,k,x,c in [(1,'1-1110','Bank','D','N','A'),(2,'6-1100','Rent','D','N','EXP'),(3,'6-1200','Power','D','N','EXP'),(4,'6-0000','Expenses','H','N','EXP'),(5,'6-1300','Old','D','Y','EXP')]]
        self.info=dict(SerialNumber='S1',CurrentFinancialYear=2024,LastMonthInFinancialYear=12,LockPeriodIsActive='N',LockPeriodDate='2024-01-01')
    def __call__(self,action,timeout=60,**f):
        return copy.deepcopy(getattr(self,'do_'+action)(**f))
    def do_discover(self):
        return {'programs':[{'title':'ABSS Accounting Connect MY','file_version':self.version,'exe':'x','exe_sha256':'e'+self.version,'sample':str(self.sample)}],'drivers':[{'name':'ABSSMY2031','dll_sha256':'old'},{'name':'ABSSMY2032','dll_sha256':'new'},{'name':'ABSSSG9999','dll_sha256':'sg'}],'running':self.running,'short_date':self.short_date}
    def do_company(self,**f):return {'info':dict(self.info,CompanyName=self.name),'tax_codes':['N-T'],'accounts':self.accounts}
    def do_journals(self,number,since_id,**f):
        return {'max_id':len(self.journals),'same_number':sum(j['GeneralJournalNumber']==number for j in self.journals),'added':[j for j in self.journals if since_id is not None and j['GeneralJournalID']>since_id]}
    def do_import(self,journal,date_format,**f):
        self.imports+=1;ids={a['AccountNumber'].replace('-',''):a['AccountID'] for a in self.accounts}
        if self.refuse or any(l['account'] not in ids for l in journal['lines']):return {'sent':True,'committed':False,'messages':[{'code':10027,'text':'raw'}]}
        sent=datetime.fromisoformat(journal['date']).strftime({'dd/MM/yyyy':'%d/%m/%Y','MM/dd/yyyy':'%m/%d/%Y','yyyy-MM-dd':'%Y-%m-%d'}[date_format])
        try:stored=datetime.strptime(sent,self.reads).date().isoformat()
        except ValueError:return {'sent':True,'committed':False,'messages':[{'code':10010,'text':'Invalid date.'}]}
        amount=lambda l:str(float(l['debit'])-float(l['credit']))
        j={'GeneralJournalID':len(self.journals)+1,'GeneralJournalNumber':journal['number'],'TransactionDate':stored,'Memo':journal['memo'],'lines':[{'AccountID':ids[l['account']],'TaxExclusiveAmount':amount(l),'TaxInclusiveAmount':amount(l),'LineMemo':l['memo']} for l in journal['lines']]}
        if self.twist:self.twist(j)
        self.journals.append(j)
        if self.hang:raise NoReply('no answer')
        return {'sent':True,'committed':True,'messages':[]}
    def do_messages(self,codes,**f):return {'messages':[{'code':c,'text':f'explained {c}'} for c in codes]}
class DirectImport(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);root=Path(self.t.name).resolve()
        self.db=root/'co.myo';self.db.write_bytes(b'company');self.sample=root/'s.myo';self.sample.write_bytes(b'sample')
        self.w=Workspace(root/'w');self.w.init();self.f=FakeAbss();self.f.sample=self.sample;self.a=Abss(self.w,self.f)
    def quiet(self,*a):pass
    def setup_company(self):
        answers=iter([str(self.db),'','','YES']);self.a.setup(lambda _:next(answers),self.quiet,lambda _:'pw')
    def ready(self):
        self.f.journals=[];self.setup_company();self.a.rehearse(self.quiet);self.f.journals=[];self.f.imports=0
    def approve(self,pid='J001',answer='1200.50'):return self.a.approve(pid,lambda _:answer,self.quiet,lambda _:'pw')
    def test_happy_path_reads_back_and_backs_up(self):
        self.ready();self.assertEqual(self.a.propose(JOURNAL)['status'],'pending');self.assertEqual(self.f.imports,0)
        self.assertEqual(self.approve()['status'],'imported');self.assertEqual(self.f.imports,1)
        self.assertEqual([p.read_bytes() for p in (self.w.root/'abss/backups').iterdir()],[b'company'])
        with self.assertRaisesRegex(Error,'cannot be sent again'):self.approve()
        self.assertEqual(self.f.imports,1)
    def test_password_is_never_saved(self):
        self.ready();self.a.propose(JOURNAL);self.a.approve('J001',lambda _:'1200.50',self.quiet,lambda _:'hunter2-secret')
        for p in self.w.root.rglob('*'):
            if p.is_file():self.assertNotIn(b'hunter2-secret',p.read_bytes())
    def test_wrong_total_or_discard_sends_nothing(self):
        self.ready();self.a.propose(JOURNAL)
        for answer in ('','y','1200.5','1,200.50'):
            with self.assertRaisesRegex(Error,'Nothing was sent'):self.approve(answer=answer)
        self.assertEqual(self.approve(answer='d')['status'],'discarded')
        with self.assertRaises(Error):self.approve()
        self.assertEqual(self.f.imports,0)
    def test_update_blocks_until_rehearsed(self):
        self.ready();self.a.propose(JOURNAL);self.f.version='26.4.0'
        with self.assertRaisesRegex(Error,'rehearsal'):self.approve()
        self.assertEqual(self.f.imports,0);self.a.rehearse(self.quiet);self.f.journals=[];self.assertEqual(self.approve()['status'],'imported')
    def test_failed_rehearsal_revokes_old_pass(self):
        self.ready();self.f.twist=lambda j:j.update(TransactionDate='2024-03-02')
        with self.assertRaisesRegex(Error,'date is'):self.a.rehearse(self.quiet)
        self.assertFalse(self.a.check()['rehearsed_for_this_version'])
    def test_rehearsal_learns_how_abss_reads_dates(self):
        for reads,style in (('%d/%m/%Y','dd/MM/yyyy'),('%m/%d/%Y','MM/dd/yyyy'),('%Y-%m-%d','yyyy-MM-dd')):
            with self.subTest(reads=reads):
                self.f.reads=reads;self.f.journals=[];self.fresh_rehearsal(style)
                r=self.a.propose(dict(JOURNAL,number=style[:2]+style[-2:]));self.f.journals=[];self.assertEqual(self.approve(r['id'])['status'],'imported');self.assertEqual(self.f.journals[-1]['TransactionDate'],'2024-02-03')
    def fresh_rehearsal(self,style):
        if not self.a.configured():self.setup_company()
        copies=[];real=self.f.do_journals
        # Each date attempt uses its own sample copy, so the fake forgets journals when the file changes.
        def journals(number,since_id,database='',**f):
            if database not in copies:copies.append(database);self.f.journals=[]
            return real(number,since_id)
        self.f.do_journals=journals
        try:self.a.rehearse(self.quiet)
        finally:self.f.do_journals=real
        self.assertEqual(self.a.load('rehearsal.json')['date_format'],style)
    def test_changed_windows_date_setting_blocks(self):
        self.ready();self.a.propose(JOURNAL);self.f.short_date='M/d/yyyy'
        with self.assertRaisesRegex(Error,'date setting'):self.approve()
        self.assertEqual(self.f.imports,0)
    def test_open_abss_blocks(self):
        self.ready();self.a.propose(JOURNAL);self.f.running=[1]
        with self.assertRaisesRegex(Error,'ABSS is open'):self.approve()
        with self.assertRaisesRegex(Error,'ABSS is open'):self.a.rehearse(self.quiet)
        self.assertEqual(self.f.imports,0)
    def test_altered_by_abss_needs_review(self):
        for n,twist in enumerate([lambda j:j.update(GeneralJournalNumber='GJ000001'),lambda j:j.update(TransactionDate='2024-03-02'),lambda j:j['lines'].pop(),lambda j:j['lines'][0].update(TaxInclusiveAmount='1300.00')]):
            with self.subTest(n=n):
                self.ready();self.f.twist=twist;r=self.a.propose(dict(JOURNAL,number=f'T{n}'));r=self.approve(r['id']);self.assertEqual(r['status'],'needs_review');self.assertTrue(r['messages']);self.f.twist=None
                with self.assertRaisesRegex(Error,'cannot be sent again'):self.approve(r['id'])
    def test_refused_by_abss_can_be_retried(self):
        self.ready();self.a.propose(JOURNAL);self.f.refuse=True;r=self.approve();self.assertEqual((r['status'],r['messages']),('rejected',['explained 10027']))
        self.f.refuse=None;self.assertEqual(self.approve()['status'],'imported')
    def test_no_answer_is_settled_by_reading(self):
        self.ready();self.a.propose(JOURNAL);self.f.hang=True;self.assertEqual(self.approve()['status'],'imported');self.assertEqual(self.f.imports,1)
    def test_crash_midway_is_never_resent(self):
        self.ready();self.a.propose(JOURNAL);self.f.do_import=lambda **k:(_ for _ in ()).throw(KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):self.approve()
        self.assertEqual(self.a.status('J001')['status'],'importing')
        with self.assertRaisesRegex(Error,'cannot be sent again'):self.approve()
        self.assertEqual(self.a.recheck('J001',lambda _:'pw')['status'],'rejected')
    def test_existing_number_lock_period_and_closed_year(self):
        self.ready();self.a.propose(JOURNAL);self.f.do_import(JOURNAL_NORMAL,'dd/MM/yyyy')
        with self.assertRaisesRegex(Error,'already has a journal'):self.approve()
        self.f.journals=[];self.f.info.update(LockPeriodIsActive='Y',LockPeriodDate='2024-02-29')
        with self.assertRaisesRegex(Error,'locked'):self.approve()
        self.f.info.update(LockPeriodIsActive='N',CurrentFinancialYear=2025)
        with self.assertRaisesRegex(Error,'closed financial year'):self.approve()
    def test_swapped_company_file(self):
        self.ready();self.a.propose(JOURNAL);self.f.name='Other Sdn Bhd'
        with self.assertRaisesRegex(Error,'not the company'):self.approve()
    def test_bad_journals(self):
        L=JOURNAL['lines']
        for change in [dict(number='TOOLONG99'),dict(number="A'B"),dict(memo=''),dict(memo='caf\u00e9'),dict(memo='a\nb'),dict(date='03/02/2024'),dict(lines=[L[0]]),dict(lines=[L[0],dict(L[1],credit='1200.49')]),dict(lines=[L[0],dict(L[1],account='6-1100')]),dict(lines=[dict(L[0],debit='1,200.50'),L[1]]),dict(lines=[dict(L[0],account="6-1100' OR"),L[1]]),dict(extra=1)]:
            with self.subTest(change=change),self.assertRaises(Error):check_journal({**JOURNAL,**change})
    def test_header_inactive_and_duplicate_proposals(self):
        self.ready()
        for bad in ('6-0000','6-1300','9-9999'):
            with self.assertRaisesRegex(Error,'Not a postable'):self.a.propose(dict(JOURNAL,lines=[dict(JOURNAL['lines'][0],account=bad),JOURNAL['lines'][1]]))
        self.a.propose(JOURNAL)
        with self.assertRaisesRegex(Error,'already used'):self.a.propose(dict(JOURNAL,number='jv0001'))
    def test_mcp_can_propose_but_not_import(self):
        self.assertEqual(len(server.tools_for(self.w)),5);self.ready();old=server.Abss;server.Abss=lambda w:Abss(w,self.f);self.addCleanup(setattr,server,'Abss',old)
        tools=server.tools_for(self.w);self.assertEqual(len(tools),8);self.assertFalse([n for n in tools if 'approve' in n or 'rehearse' in n])
        self.assertIn('6-1100',server.call(self.w,'list_abss_accounts',{})['accounts']);r=server.call(self.w,'propose_journal_import',JOURNAL)
        self.assertEqual(r['status'],'pending');self.assertEqual(server.call(self.w,'get_journal_import_status',{'id':r['id']})['status'],'pending');self.assertEqual(self.f.imports,0)
        with self.assertRaises(Error):server.call(self.w,'get_journal_import_status',{'id':'../x'})
JOURNAL_NORMAL=check_journal(JOURNAL)
if __name__=='__main__':unittest.main()
