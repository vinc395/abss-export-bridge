"""Generate public, invented example fixtures, never actual company information."""
from pathlib import Path
import hashlib,json
BASE=Path(__file__).parent/'examples';BASE.mkdir(exist_ok=True)
def save(name,s): (BASE/name).write_bytes(s.encode())
def js(name,s):save(name,json.dumps(s,indent=2)+'\n')
def sha(name):return hashlib.sha256((BASE/name).read_bytes()).hexdigest()
m=dict(company_key='DEMO',company_name='Example Fabrication (fictional)',edition='ABSS Accounting Connect MY (illustrative)',build='DEMO-2.4.1',currency='MYR',as_of='2026-09-30',exported_at='2026-10-01T09:30:00+08:00',synthetic=True)
ac={'customer_id':'Customer Code','document_id':'Reference','type':'Kind','issued':'Document Date','due':'Due Date','gross':'Original MYR','applied':'Applied MYR','open':'Open MYR'}
save('ar.csv',','.join(ac.values())+'\nACME,S-100,invoice,2026-09-01,2026-09-20,100,40,60\nACME,S-101,invoice,2026-09-10,2026-09-30,30,0,30\nACME,S-102,invoice,2026-09-20,2026-10-20,70,0,70\nACME,CN-9,credit,2026-09-22,,-25,-5,-20\nBRAVO,S-200,invoice,2026-09-01,2026-09-10,45,45,0\n')
pc=dict(account_id='Code',account_name='Account',section='Section',amount='MYR')
save('pnl.txt','\t'.join(pc.values())+'\n4100\tConsulting income\trevenue\t150.50\n5100\tMaterials\texpense\t60.25\n5105\tSupplier rebate\texpense\t-5.00\n')
for k,f,fmt,cols,ctrl in [('ar','ar.csv','comma',ac,dict(rows=5,grand_total='140.00',customer_totals={'ACME':'140.00','BRAVO':'0.00'})),('pnl','pnl.txt','tab',pc,dict(rows=3,period_start='2026-09-01',revenue='150.50',expense='55.25',net_profit='95.25'))]:
 js(k+'.control.json',dict(schema=1,kind=k,source=f,source_sha256=sha(f),format=fmt,meta=m,columns=cols,controls=ctrl))
for k in ('sale','purchase','journal'):
 journal=k=='journal'
 cols=({'document_id':'Reference','date':'Date','account_id':'Account','description':'Memo','debit':'Debit','credit':'Credit'} if journal else {'document_id':'Reference','date':'Date','party_id':'Party ID','description':'Memo','amount':'Line Amount'})
 lines=([dict(description='Supplies',account_id='5100',debit='90.00',credit='0'),dict(description='Cash',account_id='1000',debit='0',credit='90.00')] if journal else [dict(description='Service',amount='100.00'),dict(description='Discount',amount='-10.00')])
 js(k+'.json',dict(kind=k,document_id={'journal':'J-77','sale':'S-777','purchase':'P-42'}[k],company_key=m['company_key'],edition=m['edition'],build=m['build'],currency='MYR',date='2026-09-30',party_id='' if journal else 'ACME',lines=lines))
 h=k+'.header.txt';save(h,'\t'.join(cols.values())+'\n')
 js(k+'.template.json',dict(schema=1,edition=m['edition'],build=m['build'],kind=k,header_file=h,header_sha256=sha(h),format='tab',columns=cols,verification='synthetic_demo',evidence='Invented demonstration, NOT an ABSS import template'))
