"""Exercise each static HTML route in all supported locales."""
import pytest
from src.i18n import LANGUAGE_CODES

pytestmark = pytest.mark.ui


@pytest.mark.parametrize("lang", LANGUAGE_CODES)
def test_page_matrix(ui_browser,server_url,lang):
    context = ui_browser.new_context(locale=lang, service_workers="block")
    context.add_cookies([dict(name="meshctx_lang", value=lang, url=server_url)])
    try:
        failures = []
        parser = context.new_page()
        parser.route("**/*", lambda route: route.abort())
        parser.evaluate("""() => {
            window.compiled = new Set();
            window.check = ([html,lang]) => {
                const doc = new DOMParser().parseFromString(html, 'text/html');
                const errors = [];
                if (doc.documentElement.lang !== lang) errors.push('incorrect page language');
                for (const script of doc.scripts) {
                    if (script.src || (script.type && !['text/javascript','application/javascript'].includes(script.type))) continue;
                    const body = script.textContent;
                    if (compiled.has(body)) continue;
                    try {
                        new Function(body); // Parse without running page actions.
                        compiled.add(body);
                    } catch (error) { errors.push(error.message); }
                }
                return errors;
            };
        }""")
        paths = context.request.get(server_url+"/openapi.json").json()["paths"]
        html = [path for path, methods in paths.items() if path.startswith("/ui/")
                and "get" in methods and "{" not in path and "." not in path]
        assert "/ui/assist" in html and len(html) >= 15
        for path in html:
            response = context.request.get(server_url+path)
            text = response.text()
            if path == "/ui/crews/":
                assert response.status == 501 and response.json()["code"] == "enterprise_feature_moved"
                continue
            if not response.ok or "<html" not in text.lower():
                failures.append((path, response.status))
                continue
            errors = parser.evaluate("inputs => window.check(inputs)", [text, lang])
            if errors:
                failures.append((path, errors))
        assert not failures
    finally:
        context.close()


def test_desktop_and_plugins_execute(page,server_url):
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/api/sessions/archive?*",lambda route:route.fulfill(json={
        "sessions":[{"id":"fixture","first_message":"Draft <sample>","message_count":1}]}))
    page.goto(server_url+"/ui/desktop")
    page.evaluate("renderHistory()")
    page.wait_for_selector(".history-item",state="attached")
    assert "Draft <sample>" in page.locator(".history-item").first.text_content()
    assert page.locator(".history-item sample").count()==0
    page.frame_locator("#chatFrame").locator("#input").wait_for(state="attached")
    page.goto(server_url+"/ui/plugins")
    page.evaluate("""() => {
      document.getElementById('urlInput').value='https://github.com/fixture/sample';
      parseUrl();
    }""")
    assert "fixture/sample" in page.locator("#parsedInfo").text_content()
    assert not errors


def test_capture_policy(page,server_url):
    for path in ("/ui/assist","/ui/chat","/ui/desktop"):
        r=page.request.get(server_url+path)
        assert r.headers["x-frame-options"]==("SAMEORIGIN" if path=="/ui/chat" else "DENY")
        directive="microphone=(self)" if path=="/ui/assist" else "microphone=()"
        assert directive in r.headers["permissions-policy"]


@pytest.mark.parametrize("lang", LANGUAGE_CODES)
def test_chat_preserves_locale_across_pages(page, server_url, lang):
    previous = "zh" if lang == "en" else "en"
    page.context.add_cookies([dict(name="meshctx_lang", value=lang, url=server_url)])
    page.add_init_script("localStorage.setItem('meshctx-lang', '" + previous + "')")
    page.goto(server_url + "/ui/chat")
    assert page.locator("#langSelect").input_value() == lang
    assert page.locator("html").get_attribute("lang") == lang
    assert page.locator("html").get_attribute("dir") == ("rtl" if lang in ("ar","he","fa") else "ltr")
    assert page.evaluate("localStorage.getItem('meshctx-lang')") == lang
    page.goto(server_url + "/ui/assist")
    assert page.locator("#locale").input_value() == lang
