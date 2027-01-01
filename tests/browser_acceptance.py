"""Optional real-browser verification; no dependencies required by the bridge itself.
Run with approved Playwright browser already installed, or BROWSER_BIN=<path>.
All fixtures used by this test are fabricated. Do not point it at a real workspace.
"""
from pathlib import Path
import os, sys, subprocess, tempfile, json, unittest
try:
 from playwright.sync_api import sync_playwright,expect
except ImportError:
 raise SystemExit("Browser verification requires the optional Playwright test dependency.")
BASE=Path(__file__).resolve().parents[1]
EVIDENCE=Path(os.environ.get("BROWSER_EVIDENCE",str(BASE/"evidence/screenshots")))
class Browser(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.pw=sync_playwright().start()
  cls.browser=cls.pw.chromium.launch(executable_path=os.environ.get("BROWSER_BIN") or None,args=['--no-sandbox','--disable-dev-shm-usage'])
  EVIDENCE.mkdir(parents=True,exist_ok=True)
 @classmethod
 def tearDownClass(cls):
  cls.browser.close();cls.pw.stop()
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.context=self.browser.new_context(viewport={'width':1360,'height':950},device_scale_factor=1);self.page=self.context.new_page()
  self.addCleanup(self.context.close);self.errors=[];self.page.on("pageerror",lambda e:self.errors.append(str(e)))
 def launch(self,demo):
  root=Path(self.t.name)/("Demo workspace" if demo else "QA private fictional workspace");cmd=[sys.executable,"-I",str(BASE/"bridge.py"),"--workspace",str(root),"gui","--no-browser"]
  if demo:cmd.append("--demo")
  self.proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  def finish():
   if self.proc.poll() is None:self.proc.terminate()
   self.proc.wait(5);self.proc.stdout.close();self.proc.stderr.close()
  self.addCleanup(finish)
  for line in self.proc.stdout:
   if line.startswith("http://127.0.0.1:"):self.url=line.strip();break
  self.page.goto(self.url);expect(self.page.get_by_role("heading",level=1)).to_have_text("Welcome to the demo" if demo else "Your accounting workspace")
  return root
 def nav(self,label):self.page.get_by_role("navigation").get_by_role("button",name=label,exact=True).click()
 def click(self,label):self.page.get_by_role("button",name=label,exact=True).click()
 def screenshot(self,name):self.page.screenshot(path=str(EVIDENCE/(name+".png")),full_page=True,animations="disabled")
 def test_demo_flow_desktop_mobile(self):
  p=self.page;w=self.launch(True)
  expect(p.locator("#mode")).to_contain_text("FICTIONAL DEMO");expect(p.get_by_text("MYR 60.00",exact=True)).to_be_visible();expect(p.get_by_text("MYR 140.00",exact=True)).to_be_visible();expect(p.get_by_text("MYR 95.25",exact=True)).to_be_visible()
  self.screenshot("01-demo-overview")
  self.nav("Overdue invoices");expect(p.get_by_role("cell",name="S-100",exact=True)).to_be_visible();expect(p.get_by_text("S-101",exact=True)).to_have_count(0);expect(p.get_by_text("CN-9",exact=True)).to_have_count(0);self.screenshot("02-overdue")
  self.nav("Customer balance");p.get_by_label("Filter customer IDs").fill("ACME");expect(p.locator("#customerPicker")).to_have_value("ACME");self.click("View balance");expect(p.get_by_text("MYR 140.00",exact=True)).to_be_visible()
  self.nav("Profit & loss");expect(p.get_by_text("MYR 95.25",exact=True)).to_be_visible()
  self.nav("Draft reviews");self.click("Preview draft");expect(p.get_by_text("MYR 90.00",exact=True)).to_be_visible();p.get_by_label("Draft proposal").select_option("purchase.json");expect(p.get_by_role("button",name="Save fictional review + TSV")).to_be_disabled();p.get_by_label("Draft proposal").select_option("sale.json")
  self.click("Preview draft");self.screenshot("03-draft-review");self.click("Save fictional review + TSV");expect(p.get_by_role("dialog")).to_be_visible();expect(p.locator("#confirmText")).to_contain_text("S-777");self.click("Cancel");self.assertFalse(list((w/"reviews").iterdir()))
  self.click("Save fictional review + TSV");p.get_by_role("dialog").get_by_role("button",name="Save review").click();expect(p.locator("#notice")).to_contain_text("Review saved");self.assertEqual(len(list((w/"reviews").iterdir())),2)
  self.click("Preview draft");self.click("Save fictional review + TSV");p.get_by_role("dialog").get_by_role("button",name="Save review").click();expect(p.locator(".inline-error").filter(has_text="Already exists")).to_be_visible();self.assertEqual(len(list((w/"reviews").iterdir())),2)
  self.nav("MCP connection");expect(p.locator("#mcpConfig")).to_be_visible();self.assertIn("mcpServers",p.locator("#mcpConfig").input_value());
  self.nav("Overview");p.set_viewport_size({"width":390,"height":844});expect(p.get_by_role("heading",level=1)).to_have_text("Welcome to the demo");self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"),390);self.screenshot("05-mobile-overview")
  self.click("Quit");self.click("Cancel");expect(p.get_by_role("heading",level=1)).to_have_text("Welcome to the demo")
  self.click("Quit");p.get_by_role("dialog").get_by_role("button",name="Quit").click();expect(p.get_by_role("heading",level=1)).to_have_text("Local session stopped");self.assertEqual(self.proc.wait(5),0);self.assertEqual(self.errors,[])
 def test_real_onboarding_validation_recovery(self):
  p=self.page;w=self.launch(False);expect(p.locator("#mode")).to_contain_text("PRIVATE WORKSPACE");self.screenshot("06-empty-workspace")
  self.click("Add your first report");self.click("Copy selected file");expect(p.locator(".inline-error").filter(has_text="Choose an export file first")).to_be_visible()
  p.locator("#sourceFile").set_input_files(str(BASE/"examples/ar.csv"));self.click("Copy selected file");expect(p.locator("#reportSelect")).to_have_value("ar.csv");expect(p.locator("#formatSelect")).to_have_value("comma");p.locator("#kindSelect").select_option("ar")
  self.click("Inspect and continue");expect(p.get_by_role("heading",name="2. Map columns and check controls")).to_be_visible()
  def fill(id,v):p.locator("#"+id).fill(v)
  for k,v in {"edition":"ABSS Connect Malaysia QA fixture","build":"QA-SYNTHETIC-TEST","company_key":"QA-DEMO","company_name":"Fictional QA company","as_of":"2026-09-30","exported_at":"2026-10-01T09:30:00+08:00","rows":"5","grand_total":"139.00","customer_totals":"ACME=140.00\nBRAVO=0.00","profile_name":"qa.control.json"}.items():fill(k,v)
  for k,v in json.loads((BASE/"examples/ar.control.json").read_text())["columns"].items():p.locator("#col-"+k).select_option(v)
  p.locator("#attest").check();self.screenshot("07-profile-wizard")
  self.click("Refresh");expect(p.locator("#grand_total")).to_have_value("139.00");self.click("Back");self.click("Inspect and continue");expect(p.locator("#company_name")).to_have_value("Fictional QA company");expect(p.locator("#grand_total")).to_have_value("139.00")
  self.click("Validate and save profile");expect(p.locator(".inline-error").filter(has_text="grand-total control mismatch")).to_be_in_viewport();expect(p.locator("#company_name")).to_have_value("Fictional QA company");self.assertFalse((w/"inbox/qa.control.json").exists())
  fill("grand_total","140.00");self.click("Validate and save profile");expect(p.get_by_role("heading",name="3. Activate the reviewed profile")).to_be_visible();expect(p.get_by_text("Fictional QA company",exact=True)).to_be_visible();expect(p.get_by_role("button",name="Activate profile")).to_be_enabled();self.assertFalse((w/"active.json").exists());self.assertEqual(p.evaluate("window.scrollY"),0);self.screenshot("08-activate-reviewed")
  self.click("Activate profile");p.get_by_role("dialog").get_by_role("button",name="Cancel").click();self.assertFalse((w/"active.json").exists())
  self.click("Activate profile");p.get_by_role("dialog").get_by_role("button",name="Activate").click();expect(p.locator("#notice")).to_contain_text("Report activated");self.assertTrue((w/"active.json").exists())
  self.nav("Overview");expect(p.get_by_text("MYR 60.00",exact=True)).to_be_visible();expect(p.get_by_text("Not available",exact=True)).to_have_count(1)
  self.nav("MCP connection");expect(p.locator("#mcpConfig")).to_be_disabled();expect(p.get_by_role("button",name="Copy configuration")).to_be_disabled();p.locator("#mcpAck").check();expect(p.locator("#mcpConfig")).to_be_enabled();expect(p.get_by_role("button",name="Copy configuration")).to_be_enabled()
  self.assertEqual(self.errors,[])

 def test_two_tabs_and_draft_race(self):
  p=self.page;w=self.launch(True);self.nav("Draft reviews")
  # The preview fetch is deliberately held while selection controls must be disabled.
  delayed=[]
  def route(r):
   if r.request.post_data_json.get("action")=="preview":
    delayed.append(r)
   else:r.continue_()
  p.route("**/api",route);self.click("Preview draft")
  expect(p.locator("#draft")).to_be_disabled();expect(p.locator("#template")).to_be_disabled();self.assertEqual(len(delayed),1)
  delayed.pop().continue_();expect(p.get_by_text("MYR 90.00",exact=True)).to_be_visible();p.unroute("**/api")
  p.locator("#draft").select_option("purchase.json");expect(p.get_by_role("button",name="Save fictional review + TSV")).to_be_disabled()
  self.click("Preview draft");expect(p.get_by_text("purchase · P-42",exact=True)).to_be_visible()
  p.reload();expect(p.get_by_role("heading",level=1)).to_have_text("Welcome to the demo")
  second=p.context.new_page();self.addCleanup(second.close);second.goto(self.url);expect(second.get_by_role("heading",level=1)).to_have_text("Welcome to the demo")
  self.nav("Draft reviews");self.click("Preview draft");self.click("Save fictional review + TSV");p.get_by_role("dialog").get_by_role("button",name="Save review").click();expect(p.locator("#notice")).to_contain_text("Review saved")
  second.get_by_role("navigation").get_by_role("button",name="Draft reviews").click();second.get_by_role("button",name="Preview draft").click();second.get_by_role("button",name="Save fictional review + TSV").click();second.get_by_role("dialog").get_by_role("button",name="Save review").click();expect(second.locator(".inline-error").filter(has_text="Already exists")).to_be_visible();self.assertEqual(len(list((w/"reviews").iterdir())),2)
  self.assertEqual(self.errors,[])
if __name__=="__main__":unittest.main(verbosity=2)
