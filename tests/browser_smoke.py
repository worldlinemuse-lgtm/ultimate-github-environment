"""Browser integration: simulated provider responses, real Godot operations."""
import sys, json, tempfile, shutil, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"native"))
OUT=ROOT/".aitoollab"/"tests"
OUT.mkdir(parents=True,exist_ok=True)
from engine import Engine
from server import Server
with tempfile.TemporaryDirectory() as tmp:
    project=Path(tmp)/"demo"
    shutil.copytree(ROOT/"demo",project)
    e=Engine(project)
    if not e.godot:raise SystemExit("Godot required for browser integration")
    broken='extends Node3D\nfunc _ready() -> void:\n\tprint("BROKEN"\n'
    (project/"main.gd").write_text(broken)
    srv=Server(("127.0.0.1",0),e);threading.Thread(target=srv.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=p.chromium.executable_path if Path(p.chromium.executable_path).is_file() else shutil.which("chromium") or None,headless=True,args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1400,"height":900});errors=[];requests=[];evidence=[]
            page.on("pageerror",lambda err:errors.append(str(err)))
            def route_handler(route):
                request=route.request
                if request.method=="OPTIONS":return route.fulfill(status=204,headers={"access-control-allow-origin":srv.origin,"access-control-allow-methods":"POST,OPTIONS","access-control-allow-headers":"authorization,content-type"})
                body=request.post_data_json
                requests.append(body)
                i=len(requests)
                args={}
                if i==1:name="discover_tools";args={"query":"Godot"}
                elif i==2:name="invoke_tool";args={"name":"godot.check","arguments_json":json.dumps({"project":".","script":"main.gd"})}
                elif i==3:
                    previous=json.loads(body["messages"][-1]["content"])
                    assert previous["status"]!="ok",previous
                    evidence.append(previous)
                    name="invoke_tool";args={"name":"files.read","arguments_json":json.dumps({"path":"main.gd"})}
                elif i==4:
                    previous=json.loads(body["messages"][-1]["content"])
                    assert previous["sha256"]
                    name="invoke_tool";args={"name":"files.write","arguments_json":json.dumps({"path":"main.gd","content":(ROOT/"demo"/"main.gd").read_text(),"expected_sha256":previous["sha256"]})}
                elif i==5:
                    previous=json.loads(body["messages"][-1]["content"]);assert previous["status"]=="ok"
                    name="invoke_tool";args={"name":"godot.check","arguments_json":json.dumps({"project":".","script":"main.gd"})}
                elif i==6:
                    previous=json.loads(body["messages"][-1]["content"]);assert previous["status"]=="ok";evidence.append(previous)
                    name="invoke_tool";args={"name":"godot.run","arguments_json":json.dumps({"project":".","frames":3})}
                else:
                    previous=json.loads(body["messages"][-1]["content"]);assert "AI_TOOLLAB_GODOT_READY" in previous["stdout"];evidence.append(previous)
                    return route.fulfill(status=200,headers={"access-control-allow-origin":srv.origin},json={"model":"fixture","choices":[{"message":{"content":"Verified repair and headless scene execution."}}]})
                return route.fulfill(status=200,headers={"access-control-allow-origin":srv.origin},json={"model":"fixture","choices":[{"message":{"content":"","tool_calls":[{"id":"call"+str(i),"type":"function","function":{"name":name,"arguments":json.dumps(args)}}]}}]})
            page.route("https://api.groq.com/**",route_handler)
            page.goto(srv.origin);page.get_by_text("Native host connected").wait_for()
            page.fill("#key","fixture-key-NOT-REAL");page.fill("#prompt","Find and repair the Godot script error.");page.click("#send")
            page.locator("#messages .assistant").filter(has_text="Verified repair and headless scene execution.").wait_for(timeout=90000)
            assert len(requests)==7, len(requests)
            assert not errors,errors
            assert (project/"main.gd").read_text()==(ROOT/"demo"/"main.gd").read_text()
            assert "fixture-key-NOT-REAL" not in str(page.evaluate("JSON.stringify(localStorage)"))
            assert "fixture-key-NOT-REAL" not in json.dumps(requests)
            page.screenshot(path=str(OUT/"browser-desktop.png"))
            page.set_viewport_size({"width":360,"height":740})
            page.wait_for_timeout(300)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"mobile horizontal overflow"
            page.screenshot(path=str(OUT/"browser-mobile.png"),full_page=True)
            browser.close()
            (OUT/"browser-integration.json").write_text(json.dumps({"provider":"scripted test fixture (no real inference)","model_requests":len(requests),"actual_native_operations":6,"browser_errors":errors,"checks":evidence,"mobile_no_horizontal_overflow":True},indent=2))
            print("PASS: browser agent 7 simulated model replies -> 6 real native operations; broken script repaired and Godot scene ran; no key persisted; mobile width.")
    finally:srv.shutdown();srv.server_close()
