"""Operator-only review artifacts. No import writer or posting endpoint exists."""
import re
from .core import *
from .table import table
HEAD='kind document_id company_key edition build currency date party_id lines'
D_FIELDS={'sale':'document_id date party_id description amount','purchase':'document_id date party_id description amount','journal':'document_id date account_id description debit credit'}
def safe_text(x):
    label(x);need(not x.startswith(('=','+','-','@')),'Formula-like text not accepted in drafts');return x
def preview(d):
    obj(d,HEAD);k=d['kind'];need(type(k) is str and k in D_FIELDS,'Expected sale, purchase or journal')
    for q in ('document_id','company_key'):ident(d[q])
    for q in ('edition','build'):safe_text(d[q])
    day(d['date']);need(d['currency']=='MYR','Only MYR supported')
    if k=='journal':need(d['party_id']=='','Journal has no party')
    else:ident(d['party_id'])
    lines=d['lines'];need(type(lines) is list and 1<=len(lines)<=100,'Expected 1..100 lines')
    debit=credit=total=0;rows=[];accounts=set()
    for n,line in enumerate(lines,1):
        obj(line,'description amount' if k!='journal' else 'account_id description debit credit')
        safe_text(line['description']);r={z:d[z] for z in ('document_id','date')};r['description']=line['description']
        if k=='journal':
            ac=ident(line['account_id']);accounts.add(ac.lower());dr=money(line['debit']);cr=money(line['credit'])
            need(dr>=0 and cr>=0 and ((dr>0)!=(cr>0)),'One positive side per journal line')
            r.update(account_id=ac,debit=fmt(dr),credit=fmt(cr));debit+=dr;credit+=cr
        else:
            a=money(line['amount']);need(a!=0,'Zero amount line');total+=a;r.update(party_id=d['party_id'],amount=fmt(a))
        rows.append(r)
    if k=='journal':need(debit==credit and len(accounts)>=2,'Journal must balance across at least two distinct accounts')
    else:need(total>0,'Trade total must be positive')
    return {'kind':k,'document_id':d['document_id'],'currency':'MYR','state':'preview_only','total':fmt(debit if k=='journal' else total),'basis':'balanced amount per side' if k=='journal' else 'before tax; tax and e-Invoice fields not prepared','rows':rows}
def stage(w,draft_name,template_name,*,demo_file=False,expected_draft_sha256=None):
    d=json_read(read(w.inp(draft_name),200000));p=preview(d);k=d['kind']
    if expected_draft_sha256 is not None:need(digest(encoded(d))==expected_draft_sha256,'Draft changed after preview; preview it again')
    t=json_read(read(w.inp(template_name),100000))
    obj(t,'schema edition build kind header_file header_sha256 format columns verification evidence')
    need(type(t['schema']) is int and t['schema']==1 and all(t[x]==d[x] for x in ('edition','build','kind')),'Template version/edition/kind does not match')
    with w.lock():
        cat=w.catalog();need(bool(cat),'Activate a reconciled export to bind this workspace to the company/build first')
        s=w.read(next(iter(cat)));m=s['meta'];need(all(m[x]==d[x] for x in ('company_key','edition','build','currency')),'Draft company/build does not match active workspace')
        if not m['synthetic']:
            need(t['verification']=='operator_test_company_verified' and len(safe_text(t['evidence']))>=8,'Real workspaces require exact-build, operator-documented test-company template verification')
        else:need(t['verification']=='synthetic_demo','Use synthetic templates only for demo workspaces')
        hfile=fname(t['header_file']);raw=read(w.inp(hfile),200000);need(digest(raw)==t['header_sha256'],'Template-header hash mismatch')
        headers,body=table(raw,hfile,t['format']);need(not body,'Use a header-only file from the exact template')
        cols=t['columns'];obj(cols,D_FIELDS[k])
        need(all(type(v) is str for v in cols.values()) and len(cols)==len(headers) and set(cols.values())==set(headers),'Unexpected/unmapped template columns; stop, do not guess')
        if k=='sale' and 'ar' in cat:
            need(not any(i['document_id'].casefold()==d['document_id'].casefold() for i in w.read('ar')['items']),'Document ID already in the active AR export')
        ref=digest(encoded([m['company_key'].casefold(),k,d['document_id'].casefold()]))
        inv={v:q for q,v in cols.items()};artifact={'status':'review_only','not_importable':True,'document':d,'preview':p,'snapshot':provenance(s),'template_sha256':digest(encoded(t)),'template_verification':t['verification'],'template_evidence':t['evidence'],'template_header_sha256':digest(raw),'headers':headers,'rows':[[r[inv[h]] for h in headers] for r in p['rows']],'warning':'Not an ABSS import file. If any prior import attempt is ambiguous, stop and reconcile the register and Conclusion log. Never replay.'}
        result={'status':'review_only','total':p['total'],'posted':False}
        sample=None
        if demo_file:
            # This path is explicitly a fixed, synthetic file-format rehearsal, NEVER a real import generator.
            import csv,io
            fixtures=Path(__file__).resolve().parents[1]/'examples'
            control=json_read(read(fixtures/(s['kind']+'.control.json')))
            need(m['synthetic'] and digest(encoded(control))==s['control_sha256']
                 and d==json_read(read(fixtures/(k+'.json')))
                 and t==json_read(read(fixtures/(k+'.template.json'))),
                 'Delimited examples are limited to the exact bundled fictional records and template. Real or modified data cannot be exported.')
            need(t['format'] in ('tab','comma'),'Delimited demo supports tab/comma only')
            stream=io.StringIO(newline='');writer=csv.writer(stream,delimiter='\t' if t['format']=='tab' else ',',lineterminator='\r\n')
            writer.writerow(headers);writer.writerows(artifact['rows'])
            sample=stream.getvalue().encode('utf-8')
            samplepath=local(w.root/'reviews'/(ref+'.demo-only.'+('tsv' if t['format']=='tab' else 'csv')))
            need(not samplepath.exists(),'Demo file already exists; reconcile, never overwrite.')
            result['synthetic_file']=samplepath.name;artifact['synthetic_delimited_example']={'name':samplepath.name,'sha256':digest(sample),'scope':'fixed fictional file-format rehearsal; not ABSS-certified or import-authorized'}
        dest=w.root/'reviews'/(ref+'.review.json');exclusive(dest,encoded(artifact))
        if sample is not None:exclusive(samplepath,sample)
        result['file']=dest.name
    return result
