#!/usr/bin/env python3
"""Tests of the four programs on the page: python3 test_page_v0_1_0.py PAGE.html [RECORD.json]
Each program is run in the page as it stands and with changed figures, and the statement the text makes on it is held against what it prints.
Needs playwright and, for Python inside the page, the web or the folder named in CME_PYODIDE."""
import datetime, hashlib, json, os, re, sys

def run_program(page, n, change=None):
    """Runs the n-th program under Lab, after a change of its text, and gives what it prints."""
    page.get_by_role("button", name="Slide source code", exact=True).click(); card = page.locator("#prog%d" % n); box = card.locator(".edbox textarea")
    reset = card.locator("button", has_text="Code of the slide")
    if reset.is_enabled(): reset.click()
    if change: assert change[0] in box.input_value(), change; box.fill(box.input_value().replace(*change))
    card.locator("pre.out").evaluate("e => { e.textContent = 'NOT RUN YET' }")
    card.locator("button.run").first.click()
    page.wait_for_function("n => { const c = document.querySelector('#prog' + n), o = c.querySelector('pre.out').innerText; return o.trim() && !o.includes('NOT RUN YET') && ![...c.querySelectorAll('button')].some(b => b.offsetParent && b.innerText === 'Stop') }", arg=n, timeout=150000)
    page.wait_for_timeout(400); return card.locator("pre.out").inner_text()

def test_Tokens(page):
    # the multiplier is the ratio of the tokens; doubling the tokens of a team doubles it
    a = run_program(page, 0); assert "reports: 1.7 times" in a and "stories: 2.7 times" in a, a
    b = run_program(page, 0, ("137233", "274466")); assert "reports: 3.5 times" in b, b

def test_CostPerSuccess(page):
    # without a price of failure the cheapest run wins; with one of 5.00 the model that fails least wins, as the text says
    cost = lambda t: {k: float(v) for k, v in re.findall(r"(.+): ([\d.]+) dollars", t)}
    a = cost(run_program(page, 1)); assert min(a, key=a.get) == "GPT-4.1 mini" and max(a, key=a.get) == "Claude 3.7 Sonnet", a
    b = cost(run_program(page, 1, ("failure = 0.00", "failure = 5.00"))); assert min(b, key=b.get) == "Claude 3.7 Sonnet", b
    assert all(b[k] > a[k] for k in a), (a, b)

def test_Consistency(page):
    # four successes in a row are seen more often than equal chances give, in every row
    a = re.findall(r"chance (\d+)%, seen (\d+)%", run_program(page, 2)); assert len(a) == 4 and all(int(s) > int(c) for c, s in a), a

def test_OneOrSeveral(page):
    # luck alone makes a negative slope with 20 tasks, which nearly vanishes with 200
    last = lambda t: float(re.findall(r"-?\d+\.\d+", t)[-1])
    a = last(run_program(page, 3)); assert -0.35 < a < -0.15, a
    b = last(run_program(page, 3, ("tasks = 20", "tasks = 200"))); assert -0.08 < b < 0.02, b

def runtime(route):
    """Gives the page the runtime of Python from the folder CME_PYODIDE; without that folder, from the web."""
    f = os.path.join(os.environ.get("CME_PYODIDE", ""), route.request.url.split("/")[-1])
    if os.environ.get("CME_PYODIDE") and os.path.isfile(f): route.fulfill(path=f, headers={"Access-Control-Allow-Origin": "*"})
    else: route.continue_()

if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    path = os.path.abspath(sys.argv[1]); rec = {"page": os.path.basename(path), "page_sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(), "run_on": datetime.date.today().isoformat(), "widgets": {}}; bad = 0
    with sync_playwright() as p:
        b = p.chromium.launch(); rec["browser"] = "headless Chromium " + b.version + " through Playwright"
        for name, f in [(k[5:], v) for k, v in list(globals().items()) if k.startswith("test_")]:
            page = b.new_page(viewport={"width": 1360, "height": 900}); page.route("**/pyodide/**", runtime); errors = []; page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto("file://" + path); page.wait_for_timeout(800)
            try: f(page); assert not errors, errors; ok = True
            except Exception as e: ok = False; print("FAIL", name, str(e)[:400])
            bad += not ok; rec["widgets"][name] = {"passed": ok}; print("ok  " if ok else "FAIL", name); page.close()
        b.close()
    if len(sys.argv) > 2 and not bad: json.dump(rec, open(sys.argv[2], "w"), indent=1)
    sys.exit(1 if bad else 0)
