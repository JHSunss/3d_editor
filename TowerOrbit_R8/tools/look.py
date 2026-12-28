"""Offline visual smoke test for the bundled viewer, with no external requests."""
from pathlib import Path
import sys,os,json
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P.parent/"BlockR_OrbitLab"/".qa"))
from playwright.sync_api import sync_playwright
def run():
  with sync_playwright() as harness:
    browser=harness.chromium.launch(executable_path=os.environ.get("ORBIT_CHROME","C:/Program Files/Google/Chrome/Application/chrome.exe"),headless=True,args=["--disable-background-networking","--disable-extensions"])
    for w,h in [(1500,1000),(390,844)]:
      page=browser.new_page(viewport={"width":w,"height":h},offline=True,reduced_motion="reduce")
      page.on("pageerror",lambda e:print("ERROR",e.stack[:420],flush=True))
      page.goto((P/("logs/draft.html" if "--draft" in sys.argv else "index.html")).as_uri())
      page.wait_for_timeout(350)
      def grab(tag):
        page.screenshot(path=str(P/"logs"/(tag+"_"+str(w)+".png")))
        print(tag,w,page.evaluate("[document.documentElement.scrollWidth,document.body.scrollHeight,document.querySelectorAll('#research .block').length,/NaN|undefined|Infinity/.test(document.body.innerText)]"),flush=True)
      grab("hero")
      if not page.evaluate("!!window.lab"):continue
      for target in ["dispatch8","pitch8","compare7","motion7","size7","repeat8","frames8","transfer7"]:
        page.locator("#"+target).evaluate("e=>e.scrollIntoView()")
        page.wait_for_timeout(200);grab(target)
      page.locator("nav [data-tab=work]").click()
      page.wait_for_function("lab.M.answer&&!lab.M.busy",timeout=150000);grab("work")
      page.locator("nav [data-tab=qa]").click();grab("checks")
      page.close()
    browser.close()
if __name__=="__main__":run()

