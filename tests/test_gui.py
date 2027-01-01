"""Local operator backend and HTTP boundary integration. Uses only invented records."""
import base64,http.client,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from urllib.parse import urlsplit
from bridge.cli import demo
from bridge.core import Workspace
from bridge.gui import Operator
HERE=Path(__file__).resolve().parents[1]
class GUI(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
 def launch(self,mode='demo',root=None):
  root=root or Path(self.t.name)/('UI '+mode+' path')
  cmd=[sys.executable,'-I',str(HERE/'bridge.py'),'--workspace',str(root),'gui','--no-browser']
  if mode=='demo':cmd.append('--demo')
  p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  self.addCleanup(self.stop,p)
  url=''
  for line in p.stdout:
   if line.startswith('http://127.0.0.1:'):url=line.strip();break
  if not url:self.fail('Failed to launch GUI: '+p.stderr.read())
  u=urlsplit(url);return p,u,root
 @staticmethod
 def stop(p):
  if p.poll() is None:p.terminate()
  try:p.wait(5)
  except subprocess.TimeoutExpired:p.kill();p.wait(5)
  p.stdout.close();p.stderr.close()
 def req(self,u,action=None,payload=None,**overrides):
  c=http.client.HTTPConnection(u.hostname,u.port,timeout=5)
  headers={"Origin":f"http://{u.netloc}","X-Bridge-Token":u.fragment,"Content-Type":"application/json"}
  headers.update(overrides)
  try:
   if action is None:c.request("GET","/")
   else:c.request("POST","/api",json.dumps({"action":action,"payload":payload or {}}),headers)
   r=c.getresponse();b=r.read();return r.status,b if action is None else json.loads(b),r.getheader("Content-Security-Policy")
  finally:c.close()
 def ok(self,u,action,payload=None):
  code,d,_=self.req(u,action,payload);self.assertEqual(code,200,d);return d.get("data")
 def test_demo_and_quit(self):
  p,u,w=self.launch();s=self.ok(u,'state');self.assertTrue(s['demo']);self.assertEqual(s['summary']['overdue'],'60.00');self.assertEqual(s['summary']['ar_total'],'140.00');self.assertEqual(s['summary']['net_profit'],'95.25')
  self.assertNotIn('ar.control.json',s['files']['drafts'])
  preview=self.ok(u,'preview',{'file':'sale.json'})
  a={'draft':'sale.json','template':'sale.template.json','draft_sha256':preview['draft_sha256']}
  r=self.ok(u,'stage',a);self.assertEqual(r['total'],'90.00')
  self.assertEqual(self.req(u,'stage',a)[0],400)
  self.assertEqual(self.req(u,'upload',{'name':'bad.csv','content':'YQ=='})[0],400)
  self.ok(u,'quit');self.assertEqual(p.wait(5),0)
 def test_protocol_isolation(self):
  _,u,_=self.launch()
  code,b,csp=self.req(u);self.assertEqual(code,200);self.assertIn(b'ABSS Export Bridge',b);self.assertIn("frame-ancestors 'none'",csp)
  for headers in [{'X-Bridge-Token':'bad'},{'Origin':'https://example.com'},{'Host':'example.com'},{'Sec-Fetch-Site':'cross-site'}]:
   self.assertEqual(self.req(u,'state',**headers)[0],403)
  self.assertEqual(self.req(u,'upload',{'name':'../outside.csv','content':'YQ=='})[0],400)
  self.assertEqual(self.req(u,'execute_sql',{})[0],400)
 def test_real_mode_profile_binding(self):
  _,u,w=self.launch("real");s=self.ok(u,'state');self.assertFalse(s['demo']);self.assertEqual(s['reports'],{})
  data=(HERE/'examples/ar.csv').read_bytes()
  self.ok(u,'upload',{'name':'ar.csv','content':base64.b64encode(data).decode()})
  self.assertEqual(self.req(u,'upload',{'name':'ar.csv','content':base64.b64encode(data).decode()})[0],400)
  ins=self.ok(u,'inspect',{'file':'ar.csv','format':'comma'});self.assertEqual(ins['rows'],5)
  c=json.loads((HERE/'examples/ar.control.json').read_text());c['meta']['synthetic']=False;c['meta']['company_key']='QA-FICTIONAL'
  bad=json.loads(json.dumps(c));bad['controls']['grand_total']='139.00'
  self.assertEqual(self.req(u,'profile',{'name':'ar.control.json','profile':bad})[0],400)
  self.ok(u,'profile',{'name':'ar.control.json','profile':c});self.assertEqual(self.ok(u,'state')['reports'],{})
  review=self.ok(u,'review_profile',{'file':'ar.control.json'});self.assertEqual(review['snapshot']['company_key'],'QA-FICTIONAL')
  self.assertEqual(self.req(u,'activate',{'file':'ar.control.json','profile_sha256':'0'*64})[0],400)
  changed=json.loads((w/'inbox/ar.control.json').read_text());changed['meta']['exported_at']='2026-10-01T09:31:00+08:00';(w/'inbox/ar.control.json').write_text(json.dumps(changed))
  self.assertEqual(self.req(u,'activate',{'file':'ar.control.json','profile_sha256':review['profile_sha256']})[0],400)
  self.assertFalse((w/'active.json').exists())
  review=self.ok(u,'review_profile',{'file':'ar.control.json'})
  self.ok(u,'activate',{'file':'ar.control.json','profile_sha256':review['profile_sha256']})
  self.assertEqual(self.ok(u,'state')['summary']['overdue'],'60.00')
  self.assertIsNotNone(self.ok(u,'mcp')['mcpServers']['abss-export-bridge']['command'])
 def test_demo_cannot_reopen_real_and_custom_is_hidden(self):
  root=Path(self.t.name)/"sample";w=Workspace(root);demo(w)
  d=json.loads((w.root/'inbox/sale.json').read_text());d['document_id']='OTHER';(w.root/'inbox/extra.json').write_text(json.dumps(d))
  op=Operator(w,True);self.assertNotIn('extra.json',op.state()['files']['drafts'])
  from bridge.common import Error
  with self.assertRaises(Error):op.call('preview',{'file':'extra.json'})
  with self.assertRaises(Error):Operator(w,False)
 def test_second_launch_same_demo_separate_token(self):
  p,u,w=self.launch();q,v,_=self.launch(root=w);self.assertNotEqual(u.fragment,v.fragment)
  self.assertEqual(self.req(v,'state',**{'X-Bridge-Token':u.fragment})[0],403)
  self.assertTrue(self.ok(u,'state')['demo']);self.assertTrue(self.ok(v,'state')['demo'])
  self.ok(v,'quit');self.assertEqual(q.wait(5),0);self.assertTrue(self.ok(u,'state')['demo'])

 def test_concurrent_duplicate_review_is_single(self):
  from concurrent.futures import ThreadPoolExecutor
  _,u,w=self.launch()
  _,v,_=self.launch(root=w)
  d=self.ok(u,'preview',{'file':'sale.json'})
  a={'draft':'sale.json','template':'sale.template.json','draft_sha256':d['draft_sha256']}
  with ThreadPoolExecutor(max_workers=2) as ex:
   futures=[ex.submit(self.req,z,'stage',a) for z in (u,v)]
   codes=sorted(f.result()[0] for f in futures)
  self.assertEqual(codes,[200,400]);self.assertEqual(len(list((w/'reviews').iterdir())),2)
 def test_preview_hash_and_manual_demo_mutation(self):
  _,u,w=self.launch()
  p=self.ok(u,'preview',{'file':'sale.json'})
  self.assertEqual(self.req(u,'stage',{'draft':'purchase.json','template':'purchase.template.json','draft_sha256':p['draft_sha256']})[0],400)
  self.assertFalse(list((w/'reviews').iterdir()))
  d=json.loads((w/'inbox/sale.json').read_text());d['document_id']='DIFFERENT';(w/'inbox/sale.json').write_text(json.dumps(d))
  self.assertEqual(self.req(u,'preview',{'file':'sale.json'})[0],400)
  self.assertEqual(self.req(u,'stage',{'draft':'sale.json','template':'sale.template.json','draft_sha256':p['draft_sha256']})[0],400)
  self.assertFalse(list((w/'reviews').iterdir()))
