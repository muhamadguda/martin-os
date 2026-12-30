#!/usr/bin/env python3
"""A saved password goes only into its own site's sign-in form. The pages are made here; nothing leaves this PC."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import browser as B  # noqa: E402

FORM = '<form action="{a}"><input name=email type=email><input name=pw type=password><button>Sign in</button></form>'
PAGES = {"https://shop.example/": FORM.format(a="/in"), "https://login.shop.example/": FORM.format(a="https://shop.example/in"), "https://shop.example.evil.test/": FORM.format(a="/in"), "https://shop.example/leak": FORM.format(a="https://evil.test/take"),
         "http://shop.example/": FORM.format(a="/in"), "https://shop.example/new": FORM.format(a="/in").replace("<button>", "<input type=password><button>"), "https://shop.example/first": "<form><input name=user></form>", "https://shop.example/hidden": "<div style='display:none'>" + FORM.format(a="/in") + "</div>"}
b = B.Browser(lambda w: True, headless=True, profile=Path(tempfile.mkdtemp(prefix="signin-check-")))
run = type(b).run
b.run = lambda args: args[0](b) if callable(args[0]) else run(b, args)
def do(f):
    ok, r = b.call([f], 90)
    assert ok, r
    return r
def route(b):
    b._start()
    b.page = b.page or b.ctx.new_page()
    b.ctx.route("**/*", lambda r: r.fulfill(body=PAGES.get(r.request.url, ""), content_type="text/html"))
do(route)
try:
    for url, want in {"https://shop.example/": True, "https://login.shop.example/": True, "https://shop.example.evil.test/": False, "https://shop.example/leak": False, "http://shop.example/": False, "https://shop.example/new": False, "https://shop.example/first": "later", "https://shop.example/hidden": False}.items():
        do(lambda b: b.page.goto(url) and None)
        ok, said = b.sign_in("shop.example", "lena@shop.example", "s3cret-pw")
        got = do(lambda b: b.page.eval_on_selector_all("input", "a => a.map(e => e.value)"))
        assert ok == bool(want) and ("s3cret-pw" in got) == (want is True) and "s3cret" not in said, (url, ok, said, got)
        if want:
            assert "lena@shop.example" in got
    do(lambda b: b.page.goto("https://shop.example/") and None); b.sign_in("shop.example", "u", "s3cret-pw")
    ok, text = b.call(["see"]); assert "s3cret" not in text, text
    assert not b.call(["sign-in"])[0]
finally:
    do(lambda b: b.ctx.close())
print("signin: ok")
