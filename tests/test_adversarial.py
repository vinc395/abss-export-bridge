import unittest,tempfile,io,zipfile,json,shutil,os,csv
from pathlib import Path
from bridge.cli import demo,inspect_file
from bridge.core import *
from bridge.table import table
from bridge.drafts import preview,stage
from bridge.server import serve
HERE=Path(__file__).resolve().parents[1]
def wb(rows, *, formula=False, extra=None, ext=False):
 import xml.etree.ElementTree as E
 n='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
 root=E.Element('worksheet',xmlns=n);data=E.SubElement(root,'sheetData')
 for ri,vs in enumerate(rows,1):
  rr=E.SubElement(data,'row',r=str(ri))
  for ci,v in enumerate(vs):
   c=E.SubElement(rr,'c',r=chr(65+ci)+str(ri),t='inlineStr');E.SubElement(E.SubElement(c,'is'),'t').text=str(v)
   if formula and ri==2:E.SubElement(c,'f').text='SUM(1,1)'
 if extra:E.SubElement(root,extra)
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  z.writestr('xl/workbook.xml',f'<workbook xmlns="{n}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Export" r:id="r1"/></sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"'+(' TargetMode="External"' if ext else '')+'/></Relationships>')
  z.writestr('xl/worksheets/sheet1.xml',E.tostring(root))
 return b.getvalue()
class Edge(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.w=Workspace(Path(self.t.name)/'w');demo(self.w)
 def c(self):return json_read(read(self.w.inp('ar.control.json')))
 def alter(self,fn):
  c=self.c();b=read(self.w.inp('ar.csv'));s=fn(b.decode()).encode();c['source_sha256']=digest(s);return report(c,s)
 def test_xlsx_normalize(self):
  c=self.c();rows=list(csv.reader(io.StringIO(read(self.w.inp('ar.csv')).decode())));b=wb(rows);c.update(source='ar.xlsx',source_sha256=digest(b),format='xlsx');s=report(c,b);self.assertEqual(age(s)['overdue_total'],'60.00')
 def test_xlsx_numeric_id_and_numeric_amount(self):
  import xml.etree.ElementTree as E
  ns="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
  rows=list(csv.reader(io.StringIO(read(self.w.inp('ar.csv')).decode())))
  def replace_cell(ref,number):
   with zipfile.ZipFile(io.BytesIO(wb(rows))) as original:
    files={n:original.read(n) for n in original.namelist()}
   s=E.fromstring(files['xl/worksheets/sheet1.xml']);cell=next(c for c in s.iter(ns+'c') if c.get('r')==ref);cell.clear();cell.attrib.update(r=ref,t='n',s='1');E.SubElement(cell,ns+'v').text=number;files['xl/worksheets/sheet1.xml']=E.tostring(s)
   target=io.BytesIO()
   with zipfile.ZipFile(target,'w') as z:
    for n,v in files.items():z.writestr(n,v)
   return target.getvalue()
  for ref,v,valid in [('B2','123',False),('A2','123',False),('F2','100',True)]:
   b=replace_cell(ref,v);c=self.c();c.update(source='ar.xlsx',source_sha256=digest(b),format='xlsx')
   if valid:self.assertEqual(age(report(c,b))['overdue_total'],'60.00')
   else:
    with self.assertRaisesRegex(Error,'non-amount field'):report(c,b)
 def test_xlsx_unsafe(self):
  for kw in [dict(formula=True),dict(extra='mergeCells'),dict(extra='autoFilter'),dict(ext=True)]:
   with self.subTest(kw=kw), self.assertRaises(Error):table(wb([['a'],['b']],**kw),'x.xlsx','xlsx')
 def test_duplicate_doc(self):
  with self.assertRaises(Error):self.alter(lambda s:s.replace('S-101','s-100'))
 def test_date_sign_precision(self):
  for old,new in [('100,40,60','100,140,-40'),('100,40,60','100,39,60'),('100,40,60','100,40.001,60'),('2026-09-20,100','2026-08-20,100'),(',-25,-5,-20',',25,5,20')]:
   with self.subTest(new=new),self.assertRaises(Error):self.alter(lambda s:s.replace(old,new))
 def test_header_drift(self):
  with self.assertRaises(Error):self.alter(lambda s:s.replace('Open MYR','Outstanding MYR'))
 def test_stale(self):
  c=self.c();c['meta']['as_of']='2026-09-29';c['meta']['exported_at']='2026-09-30T10:30:00+08:00';atomic(self.w.inp('new.json'),encoded(c))
  with self.assertRaises(Error):self.w.activate('new.json')
 def test_wrong_company_build(self):
  for field,new in [('company_key','OTHER'),('build','DEMO-2.4.2'),('synthetic',False)]:
   c=self.c();c['meta'][field]=new;atomic(self.w.inp('new.json'),encoded(c))
   with self.assertRaises(Error):self.w.activate('new.json')
 def test_snapshots_immutable(self):
  p=self.w.inp('ar.csv');atomic(p,b'bad');self.assertEqual(balance(self.w.read('ar'),'ACME')['balance'],'140.00')
  with self.assertRaises(Error):self.w.activate('ar.control.json')
 def test_symlink(self):
  p=self.w.inp('link.json')
  try:p.symlink_to(self.w.inp('ar.control.json'))
  except OSError:self.skipTest('symlink unavailable')
  with self.assertRaises(Error):self.w.activate(p.name)
 def test_no_unknown_customer_zero(self):
  with self.assertRaises(Error):balance(self.w.read('ar'),'ABSENT')
 def test_duplicate_json(self):
  with self.assertRaises(Error):json_read(b'{"a":1,"a":2}')
 def test_demo_no_overwrite(self):
  with self.assertRaises(Error):demo(self.w)
 def test_template_stops_on_drift(self):
  t=json_read(read(self.w.inp('sale.template.json')));t['build']='next';atomic(self.w.inp('new.json'),encoded(t))
  with self.assertRaises(Error):stage(self.w,'sale.json','new.json')
  atomic(self.w.inp('sale.header.txt'),b'unknown')
  with self.assertRaises(Error):stage(self.w,'sale.json','sale.template.json')
 def test_existing_invoice(self):
  d=json_read(read(self.w.inp('sale.json')));d['document_id']='s-100';atomic(self.w.inp('sale.json'),encoded(d))
  with self.assertRaises(Error):stage(self.w,'sale.json','sale.template.json')
 def test_fixed_demo_files(self):
  for k in ('sale','purchase','journal'):
   r=stage(self.w,k+'.json',k+'.template.json',demo_file=True);file=self.w.root/'reviews'/r['synthetic_file'];self.assertTrue(file.name.endswith('.demo-only.tsv'))
   with file.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
   self.assertEqual(len(rows),2);self.assertEqual(len({row['Reference'] for row in rows}),1)
   if k=='journal':self.assertEqual(sum(money(i['Debit']) for i in rows),sum(money(i['Credit']) for i in rows))
   else:self.assertEqual([i['Line Amount'] for i in rows],['100.00','-10.00'])
   self.assertEqual(json_read(read(self.w.root/'reviews'/r['file']))['synthetic_delimited_example']['sha256'],digest(read(file)))
   with self.assertRaises(Error):stage(self.w,k+'.json',k+'.template.json',demo_file=True)
 def test_demo_file_fixed_fixtures_only(self):
  d=json_read(read(self.w.inp('sale.json')));d['party_id']='DIFFERENT';atomic(self.w.inp('sale.json'),encoded(d))
  with self.assertRaises(Error):stage(self.w,'sale.json','sale.template.json',demo_file=True)
  self.assertFalse(list((self.w.root/'reviews').iterdir()))
 def test_all_review_kinds(self):
  for k in ('sale','purchase','journal'):
   r=stage(self.w,k+'.json',k+'.template.json');a=json_read(read(self.w.root/'reviews'/r['file']));self.assertTrue(a['not_importable']);self.assertEqual(a['preview']['total'],'90.00')
 def test_no_new_review_after_failed_write(self):
  self.w.lock # simulate operator lock
  with self.w.lock(),self.assertRaises(Error):stage(self.w,'sale.json','sale.template.json')
  self.assertFalse(list((self.w.root/'reviews').iterdir()))
 def test_no_protocol_before_init(self):
  o=io.BytesIO();serve(self.w,io.BytesIO(b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n'),o);self.assertEqual(json_read(o.getvalue())['error']['code'],-32002)
 def test_bad_protocol(self):
  for v,code in [(b'x',-32700),(b'{}',-32600),(b'{"id":'+b'9'*5500+b'}',-32700),(b'z'*131200,-32600)]:
   o=io.BytesIO();serve(self.w,io.BytesIO(v+b'\n'),o);self.assertEqual(json_read(o.getvalue())['error']['code'],code)
 def test_recover_from_invalid_protocol_value(self):
  for bad in [b'{"x":'+b'9'*5500+b'}',b'{"x":1e999}',b'{"x":"'+bytes([92])+b'ud800"}',b'{"x":"'+bytes([255])+b'"}']:
   o=io.BytesIO();serve(self.w,io.BytesIO(bad+b'\n{"jsonrpc":"2.0","id":7,"method":"ping"}\n'),o)
   lines=o.getvalue().splitlines();self.assertEqual(json_read(lines[0])['error']['code'],-32700);self.assertEqual(json_read(lines[1])['result'],{})
 def test_real_requires_evidence(self):
  real=Workspace(Path(self.t.name)/'real');real.init()
  for p in (self.w.root/'inbox').iterdir():shutil.copy(p,real.inp(p.name))
  c=self.c();c['meta']['synthetic']=False;atomic(real.inp('ar.control.json'),encoded(c));real.activate('ar.control.json')
  with self.assertRaises(Error):stage(real,'sale.json','sale.template.json')
 def test_empty_controls(self):
  c=self.c();b=(read(self.w.inp('ar.csv')).splitlines()[0]+b'\n');c['source_sha256']=digest(b);c['controls']=dict(rows=0,grand_total='0',customer_totals={});s=report(c,b);self.assertEqual(age(s)['count'],0)
 def test_format_timestamps(self):
  for v in ['2026-06-30','2026-13-30T09:20:00+08:00','2026-09-30T09:20:00','2026-09-30T09:20:00+08:60','2026-09-30T09:20:00-00:60']:
   with self.assertRaises(Error):timestamp(v)
