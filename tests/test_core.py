import unittest, tempfile, json, shutil
from pathlib import Path
from bridge.core import Error, Workspace, money, report, age, balance, pnl
from bridge.drafts import preview, stage
HERE=Path(__file__).resolve().parents[1]
class Pilot(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
  self.w=Workspace(Path(self.t.name)/'ws'); self.w.init()
  for p in (HERE/'examples').glob('*'):
   if p.is_file():shutil.copy(p,self.w.root/'inbox'/p.name)
 def load(self,k='ar'):
  return self.w.activate(k+'.control.json')
 def change(self,f,fn):
  p=self.w.root/'inbox'/f; x=json.loads(p.read_text());fn(x);p.write_text(json.dumps(x))
 def test_age(self):
  self.load(); a=age(self.w.read('ar'));self.assertEqual([r['document_id'] for r in a['items']],['S-100']);self.assertEqual(a['overdue_total'],'60.00')
  self.assertEqual(balance(self.w.read('ar'),'ACME')['balance'],'140.00')
 def test_pnl(self):
  self.load('pnl');self.assertEqual(pnl(self.w.read('pnl'))['net_profit'],'95.25')
 def test_tamper_input(self):
  self.change('ar.control.json',lambda x:x['controls'].update(grand_total='0.00'))
  with self.assertRaises(Error):self.load()
 def test_fresh_is_absent(self):
  with self.assertRaises(Error):self.w.read('ar')
 def test_snapshot_tamper(self):
  self.load()
  p=next((self.w.root/'snapshots').glob('*.json'));p.write_text('{}')
  with self.assertRaises(Error):self.w.read('ar')
 def test_path_block(self):
  for x in ['../ar.control.json','q:ar.json',r't\a.json','CON.json']:
   with self.assertRaises(Error):self.w.activate(x)
 def test_money_precision(self):
  for s in ['1.005','NaN','1e2','100,200','+2','--4',True]:
   with self.assertRaises(Error):money(s)
  self.assertEqual(money('-0.01'),-1)
 def test_drafts(self):
  self.load(); d=json.loads((self.w.root/'inbox/sale.json').read_text());self.assertEqual(preview(d)['total'],'90.00')
  s=stage(self.w,'sale.json','sale.template.json');self.assertEqual(s['status'],'review_only')
  with self.assertRaises(Error):stage(self.w,'sale.json','sale.template.json')
 def test_unbalanced(self):
  d=json.loads((self.w.root/'inbox/journal.json').read_text());d['lines'][1]['credit']='9.00'
  with self.assertRaises(Error):preview(d)
