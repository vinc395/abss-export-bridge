"""Flat report reader. No Excel execution, external relationships or remote IO."""
import csv, io, re, zipfile, xml.etree.ElementTree as ET
from .common import Error,need
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
MAX_ROWS=10001
class ExcelNumber(str):
    """Underlying numeric cell; display formatting is not an accounting identifier."""
def xml(z,name):
    d=z.read(name)
    need(re.search(br'<!\s*(?:DOCTYPE|ENTITY)',d,re.I) is None and b'\x00' not in d,'Unsupported XML declarations/encoding')
    return ET.fromstring(d)
def xlsx(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            parts=z.infolist(); names=set(z.namelist())
            need(len(parts)==len(names) and len(parts)<=180 and sum(p.file_size for p in parts)<=12_000_000,'Invalid or oversized XLSX')
            need(not any('vba' in n.lower() or n.startswith(('xl/externalLinks','xl/embeddings','xl/connections')) for n in names),'Not a flat values-only workbook')
            for name in names:
                if name.endswith('.rels'):
                    rel=xml(z,name);need(all(x.get('TargetMode','Internal')=='Internal' for x in rel),'External links not allowed')
            wb=xml(z,'xl/workbook.xml'); ss=wb.findall(NS+'sheets/'+NS+'sheet')
            need(len(ss)==1 and ss[0].get('state','visible')=='visible','Use one visible worksheet only')
            rels=xml(z,'xl/_rels/workbook.xml.rels')
            links=[r.get('Target','') for r in rels if r.get('Id')==ss[0].get(REL+'id') and r.get('Type','').endswith('/worksheet')]
            need(len(links)==1,'Invalid sheet relationship')
            dest=links[0]; dest=dest.lstrip('/') if dest.startswith('/') else 'xl/'+dest
            need(re.fullmatch(r'xl/worksheets/[A-Za-z0-9_-]+\.xml',dest),'Unsupported sheet path')
            strs=[]
            if 'xl/sharedStrings.xml' in names:
                for si in xml(z,'xl/sharedStrings.xml').findall(NS+'si'):strs.append(''.join(t.text or '' for t in si.iter(NS+'t')))
            sheet=xml(z,dest)
            need(not any(sheet.find(NS+x) is not None for x in ['mergeCells','autoFilter','tableParts','drawing','hyperlinks']),'Use a flat unfiltered values-only workbook')
            need(not any(c.get('hidden') in ('1','true') for c in sheet.iter(NS+'col')),'Hidden columns not supported')
            out=[]
            for rn,row in enumerate(sheet.findall(NS+'sheetData/'+NS+'row'),1):
                need(rn<=MAX_ROWS and row.get('r')==str(rn) and row.get('hidden','0')=='0','Blank, hidden, non-contiguous or excess rows')
                vals=[];last=0
                for cell in row.findall(NS+'c'):
                    m=re.fullmatch(r'([A-Z]{1,2})([1-9][0-9]*)',cell.get('r',''));need(m and m[2]==str(rn),'Invalid cell location')
                    col=0
                    for c in m[1]:col=col*26+ord(c)-64
                    need(last<col<=64 and cell.find(NS+'f') is None,'Formula or unsupported cell location')
                    vals.extend(['']*(col-last-1));last=col
                    t=cell.get('t','n');v=cell.findtext(NS+'v','')
                    if t=='s':
                        need(v.isdigit() and len(v)<8 and int(v)<len(strs),'Invalid string reference');v=strs[int(v)]
                    elif t=='inlineStr':v=''.join(e.text or '' for e in cell.iter(NS+'t'))
                    else:
                        need(t in ('n','d','str'),'Unsupported cell type; use text, numeric amounts or ISO dates')
                        if t=='n':v=ExcelNumber(v)
                    vals.append(v)
                out.append(vals)
            return out
    except (KeyError,zipfile.BadZipFile,ET.ParseError,ValueError,RuntimeError,NotImplementedError,OSError) as e:
        if isinstance(e,Error):raise
        raise Error('Unreadable/unsupported workbook; save a clean CSV instead') from None
def table(data,name,delimiter):
    if name.lower().endswith('.xlsx'):
        need(delimiter=='xlsx','Specify xlsx format');rows=xlsx(data)
    else:
        need(name.lower().endswith(('.txt','.csv','.tsv')) and delimiter in ['comma','tab'],'Use CSV/TXT/TSV with explicit delimiter, or XLSX')
        try:
            s=data.decode('utf-8-sig');need('\x00' not in s,'Expected UTF-8 text')
            rows=[]
            for row in csv.reader(io.StringIO(s,newline=''),delimiter=',' if delimiter=='comma' else '\t',strict=True):
                need(len(rows)<MAX_ROWS and len(row)<=64,'Too many rows or columns');rows.append(row)
        except (csv.Error,UnicodeError):raise Error('Malformed CSV or not UTF-8; resave as UTF-8 with headers') from None
    need(1<=len(rows)<=MAX_ROWS and 1<=len(rows[0])<=64,'Empty or excessive report')
    h=rows[0];need(all(isinstance(s,str) and s and s.isprintable() and s==s.strip() and len(s)<=160 for s in h) and len({x.casefold() for x in h})==len(h),'Missing, duplicate or invalid column headers')
    for row in rows[1:]:need(len(row)==len(h) and all(len(v)<=2048 for v in row),'Blank, malformed, or non-rectangular row')
    return h,rows[1:]
