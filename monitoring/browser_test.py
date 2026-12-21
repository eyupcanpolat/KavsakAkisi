"""İsteğe bağlı yerel Chrome kabul testi. Çıktılar outputs/grafana altına yazılır."""
import sys
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"outputs/browser-tools"))
from playwright.sync_api import sync_playwright

out=ROOT/"outputs/grafana"
out.mkdir(exist_ok=True,parents=True)
base="http://127.0.0.1:3301"
errors=[]


def response(r):
    if "/api/ds/query" in r.url:
        try:
            for k,result in r.json().get("results",{}).items():
                if result.get("error"):
                    errors.append(result["error"][:350])
        except Exception as e:
            if "No resource with given identifier" not in str(e):
                errors.append(str(e))


with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True)
    for name in sys.argv[1:] or ["live","compare","system"]:
        page=browser.new_page()
        prefix="active" if name=="active" else name
        if name=="active":
            name="live"
        page.on("response",response)
        page.on("pageerror",lambda exc: errors.append(str(exc)[:120]))
        for width,height in [(1366,768),(1920,1080)]:
            page.set_viewport_size(dict(width=width,height=height))
            page.goto(base+"/d/ka-"+name+"/kavsak?kiosk",wait_until="domcontentloaded")
            ready={"live":"Hareket", "system":"Kabul", "compare":"Sabit"}
            page.wait_for_function("s => document.body.innerText.includes(s)",arg=ready[name],timeout=30000)
            if name=="live":
                page.wait_for_function(r"""() => document.body.innerText.split("K1\nK2\nK3").length >= 3""",timeout=30000)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(out/f"{prefix}-{width}.png"))
            body=page.locator("body").inner_text()
            (out/f"{prefix}-{width}.txt").write_text(body,encoding="utf8")
            if name=="live" and body.count("K1\nK2\nK3") < 2:
                errors.append("Kavşak serileri eksik")
            if prefix=="active" and "Canlı" not in body.splitlines():
                errors.append("Etkin simülasyon bulunamadı")
            if "No data" in body or "Panel plugin not found" in body:
                errors.append("Eksik panel "+name)
            print(name,width,body[:200].encode("ascii","replace"),flush=True)
            page.mouse.move(9,height-60)
            page.mouse.wheel(0,1600)
            page.wait_for_timeout(2400)
            page.screenshot(path=str(out/f"{prefix}-{width}-alt.png"))
        page.close()
    browser.close()
(out/"errors.json").write_text(json.dumps(sorted(set(errors)),ensure_ascii=False,indent=2),encoding="utf8")
if errors:
    raise RuntimeError(str(errors[:2]))
