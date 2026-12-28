"""Serve Pages under a project prefix, intercept only the cloud model."""
import shutil, threading, tempfile, json
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    site=Path(tmp)/"project"
    shutil.copytree("_site",site)
    assert not any((site/name).exists() for name in ("coordination","native","demo",".git","MANIFEST.json"))
    with ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=tmp)) as srv:
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        origin=f"http://127.0.0.1:{srv.server_port}"
        browser=p.chromium.launch(executable_path=p.chromium.executable_path if Path(p.chromium.executable_path).exists() else shutil.which("chromium"))
        page=browser.new_page(viewport={"width":360,"height":740})
        errors=[]; urls=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:urls.append(r.url))
        def respond(route):
            headers={"access-control-allow-origin":origin,"access-control-allow-headers":"authorization,content-type","access-control-allow-methods":"POST,OPTIONS"}
            if route.request.method=="OPTIONS":return route.fulfill(status=204,headers=headers)
            assert "tools" not in route.request.post_data_json
            route.fulfill(headers=headers,json={"choices":[{"message":{"content":"Cloud fixture received."}}]})
        page.route("https://api.groq.com/**",respond)
        page.goto(origin+"/project/")
        page.locator("#workspace a").wait_for()
        page.locator("#filter").fill("godot.info")
        page.locator(".tool").first.click()
        page.locator("#trace summary").first.wait_for()
        page.fill("#key","fixture-only")
        page.fill("#prompt","What is available?")
        page.click("#send")
        page.locator(".assistant").filter(has_text="Cloud fixture received.").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not any(u.startswith(origin+"/api/") for u in urls)
        assert not errors,errors
        assert "fixture-only" not in page.evaluate("JSON.stringify(localStorage)")
        page.click("#workspace a")
        page.wait_for_function("document.querySelector('#revision')?.textContent.startsWith('Source revision')")
        browser.close()
        srv.shutdown()
        print("PASS Pages subpath, cloud chat fixture, mobile width, registry, no native calls")
