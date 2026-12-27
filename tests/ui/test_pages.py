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
        assert not failures
    finally:
        context.close()
