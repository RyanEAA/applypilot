"""Real-browser fixture, no live job boards or network. Requires Playwright and Chromium."""
from pathlib import Path
import os, shutil
from playwright.sync_api import sync_playwright
script=(Path(__file__).parents[1]/"extension/popup.js").read_text()
fn=script[script.index("function formAction("):script.index('$("preview").onclick')]
html="""<label for=first>First name</label><input id=first>
<label for=mail>Email address</label><input id=mail type=email>
<label for=password>Password</label><input id=password type=password>
<label for=filled>Last name</label><input id=filled value=Existing>
<label for=legal>Work authorization</label><input id=legal>
<label for=ssn>Social security number</label><input id=ssn>
<label for=hidden>Phone</label><input id=hidden hidden>
<button id=submit>Submit</button><script>window.submitted=0;document.querySelector('button').onclick=()=>window.submitted++</script>"""
with sync_playwright() as p:
    binary=os.environ.get("CHROMIUM_PATH") or shutil.which("chromium")
    browser=p.chromium.launch(executable_path=binary,headless=True,args=["--no-sandbox"])
    page=browser.new_page()
    page.route("https://fixture.example/**",lambda route:route.fulfill(status=200,content_type="text/html",body=html))
    page.goto("https://fixture.example/apply")
    contact={"first_name":"Ryan","email":"candidate@example.com","last_name":"New","phone":"555-0100"}
    call="([fn,args])=>eval('('+fn+')')(...args)"
    preview=page.evaluate(call,[fn,[contact,"https://fixture.example",None]])
    assert len(preview["fields"])==2,preview
    assert page.locator("#first").input_value()==""
    assert page.evaluate(call,[fn,[contact,"https://wrong.example",None]])["error"]
    page.locator("#first").fill("changed")
    assert page.evaluate(call,[fn,[contact,"https://fixture.example",preview]])["error"]
    page.locator("#first").fill("")
    result=page.evaluate(call,[fn,[contact,"https://fixture.example",preview]])
    assert result=={"filled":2},result
    assert page.locator("#first").input_value()=="Ryan"
    assert page.locator("#mail").input_value()=="candidate@example.com"
    for field in ["password","legal","ssn","hidden"]: assert page.locator("#"+field).input_value()==""
    assert page.locator("#filled").input_value()=="Existing"
    assert page.evaluate("window.submitted")==0
    browser.close()
print("Browser fixture PASS: preview, origin binding, changed form rejection, safe exact-label fill, no submission.")
