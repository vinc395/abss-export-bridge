"""Normalize and reconcile explicitly profiled copies of local ABSS exports."""
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from .common import *
from .table import table,ExcelNumber
META='company_key company_name edition build currency as_of exported_at synthetic'
FIELDS={'ar':'customer_id document_id type issued due gross applied open','pnl':'account_id account_name section amount'}
def metadata(m):
    obj(m,META);ident(m['company_key'])
    for k in ('company_name','edition','build'):label(m[k])
    need(m['currency']=='MYR','Pilot supports MYR only; never combine currencies')
    need(type(m['synthetic']) is bool,'synthetic must be true or false')
    d=day(m['as_of']);t=timestamp(m['exported_at'])
    need(t.date()>=d,'Export cannot predate report as-of date')
    need(t<=datetime.now(timezone.utc),'Export timestamp cannot be in the future')
def report(c,b):
    obj(c,'schema kind source source_sha256 format meta columns controls')
    need(type(c['schema']) is int and c['schema']==1 and c['kind'] in ('ar','pnl'),'Unsupported report schema or kind')
    need(digest(b)==c['source_sha256'],'Source hash mismatch; verify the original and its controls before accepting a change')
    m=c['meta'];metadata(m);kind=c['kind'];fname(c['source']);h,rows=table(b,c['source'],c['format']); cols=c['columns'];obj(cols,FIELDS[kind])
    # Even an added column could signal changed company, currency, grouping or schema.
    need(all(type(v) is str for v in cols.values()) and len(cols)==len(h) and set(cols.values())==set(h),'Header drift: exact one-to-one mapping required; remove unused columns from a separate working copy')
    ctr=c['controls'];seen=set();items=[];by={};tot={'revenue':0,'expense':0}
    obj(ctr,'rows grand_total customer_totals' if kind=='ar' else 'rows period_start revenue expense net_profit')
    need(type(ctr['rows']) is int and ctr['rows']==len(rows),'Row-count control mismatch')
    for rn,row in enumerate(rows,2):
        a=dict(zip(h,row));r={k:a[col] for k,col in cols.items()}
        try:
            for field,value in list(r.items()):
                if isinstance(value,ExcelNumber):
                    need(field in ('gross','applied','open','amount'),'Excel numeric cell in a non-amount field; convert identifiers/dates to verified text to preserve formatting')
                    r[field]=str(value)
            if kind=='ar':
                cust=ident(r['customer_id']);doc=ident(r['document_id']);key=(cust.lower(),doc.lower())
                need(key not in seen,'Duplicate customer/document identity');seen.add(key)
                need(r['type'] in ['invoice','credit'],'Expected invoice or credit')
                issued=day(r['issued']);need(issued<=day(m['as_of']),'Issue date after report cutoff')
                g,ap,o=(money(r[k]) for k in ('gross','applied','open'))
                if r['type']=='invoice':
                    due=day(r['due']);need(due>=issued,'Due date precedes issue date')
                    need(g>0 and 0<=ap<=g,'Invalid invoice/application sign')
                else:
                    need(not r['due'] and g<0 and g<=ap<=0,'Credit requires negative face, signed application, no due date')
                need(g-ap==o,'Open amount differs from face less applied')
                for k,v in zip(('gross','applied','open'),(g,ap,o)):r[k]=fmt(v)
                by[cust]=by.get(cust,0)+o
            else:
                key=ident(r['account_id']).lower();need(key not in seen,'Duplicate account');seen.add(key)
                label(r['account_name']);need(r['section'] in tot,'Expected revenue or expense');v=money(r['amount']);tot[r['section']]+=v;r['amount']=fmt(v)
            items.append(r)
        except Error as e:raise Error(f'Report row {rn}: {e}') from None
    if kind=='ar':
        need(len(by)==len({k.casefold() for k in by}),'Customer ID case collision')
        need(type(ctr['customer_totals']) is dict and by=={ident(k):money(v) for k,v in ctr['customer_totals'].items()},'Customer control mismatch')
        need(sum(by.values())==money(ctr['grand_total']),'AR grand-total control mismatch')
    else:
        need(day(ctr['period_start'])<=day(m['as_of']),'Invalid P&L period')
        need(all(money(ctr[k])==v for k,v in tot.items()) and money(ctr['net_profit'])==tot['revenue']-tot['expense'],'P&L revenue, expense or net control mismatch')
    return {'schema':1,'kind':kind,'meta':m,'source_sha256':digest(b),'control_sha256':digest(encoded(c)),'controls':ctr,'items':items}
def provenance(s):
    return dict(s['meta'],source_sha256=s['source_sha256'],control_sha256=s['control_sha256'],data_mode='reconciled export snapshot, not live')
def age(s,offset=0,limit=100):
    need(type(offset) is int and offset>=0 and type(limit) is int and 1<=limit<=100,'Use offset >=0 and limit 1..100')
    cutoff=day(s['meta']['as_of']);rs=sorted([dict(i,days_overdue=(cutoff-day(i['due'])).days) for i in s['items'] if i['type']=='invoice' and money(i['open'])>0 and day(i['due'])<cutoff],key=lambda r:(r['due'],r['customer_id'],r['document_id']))
    return {'snapshot':provenance(s),'count':len(rs),'overdue_total':fmt(sum(money(i['open']) for i in rs)),'items':rs[offset:offset+limit],'next_offset':offset+limit if offset+limit<len(rs) else None}
def balance(s,customer_id):
    ident(customer_id);by=s['controls']['customer_totals'];need(customer_id in by,'Customer not in this export; balance unknown, not zero')
    return {'snapshot':provenance(s),'customer_id':customer_id,'balance':fmt(money(by[customer_id])),'basis':'signed open invoices and credits, including current items'}
def pnl(s):
    c=s['controls'];return {'snapshot':provenance(s),'period_start':c['period_start'],**{k:fmt(money(c[k])) for k in ('revenue','expense','net_profit')}}
class Workspace:
    """Workspace is the security boundary. The operator owns and protects it."""
    def __init__(self,root):self.root=local(root)
    def init(self):
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        for d in ('inbox','snapshots','reviews'):local(self.root/d).mkdir(mode=0o700,exist_ok=True)
    @contextmanager
    def lock(self):
        p=self.root/'.operator-lock'
        try:local(p).mkdir()
        except FileExistsError:raise Error('Another operator action is active, or a stale lock remains. Stop all bridge processes and inspect before removing the empty .operator-lock directory.') from None
        try:yield
        finally:p.rmdir()
    def inp(self,name):return self.root/'inbox'/fname(name)
    def catalog(self):
        p=local(self.root/'active.json')
        if not p.exists():return {}
        c=json_read(read(p,4096));need(type(c) is dict and set(c)<=set(FIELDS) and all(type(x) is str and re.fullmatch('[a-f0-9]{64}',x) for x in c.values()),'Invalid workspace catalog')
        return c
    def read(self,kind,catalog=None):
        need(kind in FIELDS,'Invalid report kind');c=self.catalog() if catalog is None else catalog;need(kind in c,'No reconciled '+kind+' report in this workspace')
        raw=read(self.root/'snapshots'/(c[kind]+'.json'),16_000_000);need(digest(raw)==c[kind],'Snapshot integrity failure')
        s=json_read(raw);need(s.get('kind')==kind,'Mismatched snapshot type');return s
    def activate(self,control,*,expected_control_sha256=None,required_synthetic=None):
        c=json_read(read(self.inp(control),2_000_000));need(type(c) is dict and 'source' in c,'Invalid control profile')
        if expected_control_sha256 is not None:need(digest(encoded(c))==expected_control_sha256,'Profile changed after review; review it again')
        if required_synthetic is not None:need(type(c.get('meta')) is dict and c['meta'].get('synthetic') is required_synthetic,'Profile mode does not match workspace')
        s=report(c,read(self.inp(c['source'])));b=encoded(s);need(len(b)<=16_000_000,'Snapshot too large');key=digest(b)
        with self.lock():
            catalog=self.catalog()
            for k in catalog:
                old=self.read(k)['meta'];new=s['meta']
                need(all(old[x]==new[x] for x in ('company_key','company_name','edition','build','synthetic','currency')),'Different company/build/demo flag: use a fresh workspace')
                if k==s['kind']:
                    need(new['as_of']>=old['as_of'] and timestamp(new['exported_at'])>=timestamp(old['exported_at']),'Older report rejected; use a separate archive workspace')
                    need(timestamp(new['exported_at'])!=timestamp(old['exported_at']) or catalog[k]==key,'Conflicting data at same export timestamp; reconcile first')
            dest=local(self.root/'snapshots'/(key+'.json'))
            if dest.exists():need(read(dest,16_000_000)==b,'Existing snapshot integrity failure')
            else:exclusive(dest,b)
            catalog[s['kind']]=key;atomic(self.root/'active.json',encoded(catalog))
        return {'snapshot':provenance(s),'kind':s['kind'],'rows':len(s['items'])}
    def status(self):
        return {'mode':'export-only; no ABSS connection or posting','reports':{k:provenance(self.read(k)) for k in self.catalog()}}
