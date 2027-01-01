"""Interactive, local profile creator. Not exposed as an MCP tool."""
from .core import *
from .table import table
def build_profile(w,name,kind,fmt,ask=input,tell=print):
    need(kind in FIELDS,'Choose ar or pnl');b=read(w.inp(name));h,rows=table(b,name,fmt)
    tell('Use a working copy of one company report in MYR, with stable text IDs, ISO dates and signed amounts. Read the controls independently from ABSS.')
    s=ask('Exact edition and country from Help > About: ').strip()
    m={'edition':s,'build':ask('Exact build/version: ').strip(),'company_key':ask('Company ID (letters, digits, ._-): ').strip(),'company_name':ask('Company name: ').strip(),'currency':'MYR','as_of':ask('Report as-of / P&L period end (YYYY-MM-DD): ').strip(),'exported_at':ask('Export timestamp incl. zone (e.g. 2026-10-01T09:30:00+08:00): ').strip()}
    kind_of_data=ask('Type REAL or DEMO: ').strip();need(kind_of_data in ('REAL','DEMO'),'Choose REAL or DEMO');m['synthetic']=kind_of_data=='DEMO'
    need(ask('Checked this is a single company, MYR only, and an unfiltered complete export for the specified scope? Type YES: ').strip()=='YES','Not confirmed')
    metadata(m);cols={};tell('Columns: '+'   '.join(f'{j+1}: {val}' for j,val in enumerate(h)))
    for k in FIELDS[kind].split():
        v=ask('Column number for '+k+': ').strip();need(v.isdecimal() and 1<=int(v)<=len(h),'Invalid column number');cols[k]=h[int(v)-1]
    count=ask('Independent detail row count: ').strip();need(count.isdigit() and len(count)<=5,'Invalid row count')
    controls={'rows':int(count)}
    if kind=='ar':
        controls['grand_total']=ask('Independent AR grand total: ').strip();controls['customer_totals']={}
        ids=sorted({r[h.index(cols['customer_id'])] for r in rows})
        for cid in ids:controls['customer_totals'][ident(cid)]=ask(f'Independent control balance for {cid}: ').strip()
    else:
        for k in ['period_start','revenue','expense','net_profit']:controls[k]=ask('Independent P&L '+k+': ').strip()
    c={'schema':1,'kind':kind,'source':name,'source_sha256':digest(b),'format':fmt,'meta':m,'columns':cols,'controls':controls}
    s=report(c,b);f=fname(ask('New profile filename ending .control.json: ').strip());need(f.endswith('.control.json'),'Use .control.json suffix')
    exclusive(w.inp(f),encoded(c))
    return {'candidate_profile':f,'rows_reconciled':len(s['items']),'active':False,'next':'Review this profile, then choose Activate.'}
