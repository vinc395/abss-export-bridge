import asyncio,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from bridge.core import Workspace, encoded, read, json_read
from bridge.cli import demo
from bridge.wizard import build_profile
HERE=Path(__file__).resolve().parents[1]
class EndToEnd(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.w=Workspace(Path(self.t.name)/'demo with spaces');demo(self.w)
 def cli(self,*args,stdin=None):
  return subprocess.run([sys.executable,'-I',str(HERE/'bridge.py'),'--workspace',str(self.w.root),*args],input=stdin,text=True,capture_output=True,timeout=15)
 def test_cli_config_and_menu(self):
  cfg=json.loads(self.cli('config').stdout)['mcpServers']['abss-export-bridge'];self.assertEqual(cfg['command'],sys.executable);self.assertEqual(cfg['args'][-1],'serve')
  r=self.cli('menu',stdin='1\n4\n6\n0\n');self.assertEqual(r.returncode,0);self.assertIn('"overdue_total": "60.00"',r.stdout);self.assertIn('"net_profit": "95.25"',r.stdout)
 def test_cli_no_live_data(self):
  r=self.cli('balance','unknown');self.assertEqual(r.returncode,2);self.assertIn('unknown, not zero',r.stderr)
 def test_wizard(self):
  answers=iter(['ABSS Accounting Connect MY (illustrative)','DEMO-2.4.1','DEMO','Example Fabrication (fictional)','2026-09-30','2026-10-01T09:30:00+08:00','DEMO','YES',*[str(i) for i in range(1,9)],'5','140.00','140.00','0.00','guided.control.json'])
  r=build_profile(self.w,'ar.csv','ar','comma',lambda _:next(answers),lambda _:None);self.assertFalse(r['active'])
  self.assertEqual(self.w.activate(r['candidate_profile'])['rows'],5)
 def test_stdio_raw(self):
  qs=[{'id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'test','version':'1'}}},{'method':'notifications/initialized'},{'id':2,'method':'tools/list'},{'id':3,'method':'tools/call','params':{'name':'get_overdue_invoices','arguments':{'limit':1}}},{'id':4,'method':'tools/call','params':{'name':'get_status','arguments':{'path':'../..'}}},{'id':5,'method':'tools/call','params':{'name':'execute_sql','arguments':{}}}]
  r=self.cli('serve',stdin=''.join(json.dumps(dict(jsonrpc='2.0',**q))+'\n' for q in qs));self.assertEqual(r.stderr,'');self.assertEqual(r.returncode,0);res=[json.loads(v) for v in r.stdout.splitlines()];self.assertEqual(len(res[1]['result']['tools']),5);self.assertEqual(json.loads(res[2]['result']['content'][0]['text'])['overdue_total'],'60.00');self.assertTrue(res[3]['result']['isError']);self.assertIn('error',res[4])
 def test_official_python_mcp_client(self):
  try:
   from mcp import ClientSession,StdioServerParameters
   from mcp.client.stdio import stdio_client
  except ImportError:self.skipTest('Optional independent official MCP SDK not installed')
  async def check():
   server=StdioServerParameters(command=sys.executable,args=['-I',str(HERE/'bridge.py'),'--workspace',str(self.w.root),'serve'])
   async with stdio_client(server) as streams:
    async with ClientSession(*streams) as c:
     # MCP SDK 2 renamed these attributes to snake_case.
     pick=lambda o,new,old:getattr(o,new) if hasattr(o,new) else getattr(o,old)
     h=await c.initialize();self.assertEqual(pick(h,'protocol_version','protocolVersion'),'2025-06-18');tools=await c.list_tools();self.assertEqual(len(tools.tools),5)
     for t,a,key,v in [('get_customer_balance',{'customer_id':'ACME'},'balance','140.00'),('get_overdue_invoices',{},'overdue_total','60.00'),('get_profit_and_loss',{},'net_profit','95.25'),('preview_draft',{'draft':json_read(read(self.w.inp('sale.json')))},'total','90.00'),('get_status',{},'mode','export-only; no ABSS connection or posting')]:
      x=await c.call_tool(t,a);self.assertFalse(pick(x,'is_error','isError'));self.assertEqual(json.loads(x.content[0].text)[key],v)
     x=await c.call_tool('get_customer_balance',{'customer_id':'MISSING'});self.assertTrue(pick(x,'is_error','isError'))
  asyncio.run(check())
