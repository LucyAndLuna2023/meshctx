"""Live draft flows against a real loopback ASGI server and Chromium."""
import pytest
from playwright.sync_api import expect

from src.i18n import LANGUAGE_CODES, RTL_LANGUAGES, TRANSLATIONS

pytestmark = pytest.mark.ui


def open_assist(page, url, lang="en"):
    page.context.add_cookies([dict(name="meshctx_lang", value=lang, url=url)])
    response = page.goto(url+"/ui/assist")
    assert response.status == 200
    expect(page.locator("#preview")).to_be_enabled()


def preview(page, text="First draft"):
    page.fill("#draft", text)
    page.click("#preview")
    expect(page.locator("#apply")).to_be_enabled(timeout=20000)


@pytest.mark.parametrize("lang", LANGUAGE_CODES)
def test_assist_locale(page, server_url, lang):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    open_assist(page, server_url, lang)
    strings = TRANSLATIONS[lang]
    assert page.locator("html").get_attribute("lang") == lang
    assert page.locator("html").get_attribute("dir") == ("rtl" if lang in RTL_LANGUAGES else "ltr")
    expect(page.locator("h1")).to_have_text(strings["assist_title"])
    assert "assist_" not in page.locator("body").inner_text()
    assert page.locator("#locale option").count() == 12
    text = strings["assist_draft"] + " Δ✓"
    preview(page, text)
    expect(page.locator("#content")).to_have_text(text)
    page.click("#apply")
    expect(page.locator("#status")).to_have_text(strings["assist_matched"])
    expect(page.locator("#note")).to_have_value(text)
    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors


def test_takeover_and_inflight_stop(page, server_url):
    open_assist(page, server_url)
    preview(page)
    page.fill("#draft", "Keep Mac only")
    expect(page.locator("#apply")).to_be_disabled()
    preview(page, "Revised")
    page.fill("#note", "Manual edit")
    expect(page.locator("#apply")).to_be_disabled()
    preview(page, "Do not write me")

    def stop_during_dispatch(route):
        res = route.fetch()
        assert res.status == 200
        page.keyboard.press("Escape")
        route.fulfill(response=res)
    page.route("**/api/assist/confirm", stop_during_dispatch)
    with page.expect_response("**/api/assist/confirm"):
        page.click("#apply")
    expect(page.locator("#status")).to_have_text("Stopped")
    page.wait_for_load_state("networkidle")
    expect(page.locator("#note")).to_have_value("Manual edit")
    expect(page.locator("#review")).to_be_hidden()


def test_chat_draft_not_sent(page, server_url):
    requests = []
    page.context.on("request",lambda r: requests.append(r.url) if r.method=="POST" else None)
    open_assist(page, server_url)
    page.select_option("#target", "chat")
    with page.expect_popup() as pop:
        page.click("#pair")
    other = pop.value
    other.wait_for_selector("textarea#input")
    page.bring_to_front()
    page.check("#remember")
    preview(page, "Send nothing")
    page.click("#apply")
    expect(page.locator("#status")).to_have_text("Entry verified")
    expect(other.locator("textarea#input")).to_have_value("Send nothing")
    assert not any(u.endswith(("/api/chat","/api/chat/stream")) for u in requests)
    assert page.evaluate("localStorage.getItem('meshctx.assist.destination.v1')") == "chat"
    page.click("#clear")
    assert page.evaluate("localStorage.getItem('meshctx.assist.destination.v1')") is None
    other.fill("#input", "")
    preview(page, "Canceled")
    other.fill("#input", "User takes over")
    expect(page.locator("#apply")).to_be_disabled()
    expect(other.locator("#input")).to_have_value("User takes over")


@pytest.mark.parametrize("suffix", ["csv", "txt", "eml"])
def test_files(page, server_url, suffix):
    open_assist(page, server_url)
    page.select_option("#target",suffix)
    preview(page,'=SUM(A1)\n"α",中文\nTo: ev@example.invalid')
    with page.expect_download() as event:
        page.click("#apply")
    download = event.value
    assert download.suggested_filename == "MeshCtx."+suffix
    data = download.path().read_bytes().decode("utf-8-sig")
    if suffix == "csv":
        assert data.startswith('"\'=SUM(A1)"') and '"""α"",中文"' in data
    elif suffix == "eml":
        headers, message = data.split("\r\n\r\n", 1)
        assert "To:" not in headers and "X-Unsent: 1" in headers and "中文" in message
    else:
        assert data.startswith("=SUM(A1)")
    expect(page.locator("#status")).to_contain_text("Download requested")


def test_window_and_speech_interrupt(page, server_url):
    # Synthetic live canvas and speech events avoid accessing a real screen or microphone.
    page.add_init_script("""window.SpeechRecognition=class {
      start(){ window.rec=this; } abort(){ this.stopped=true; }
    };
    Object.defineProperty(navigator.mediaDevices,'getDisplayMedia',{value:async()=>{
      const c=document.createElement('canvas');c.width=320;c.height=200;
      c.getContext('2d').fillRect(5,10,40,40);
      window.fakeStream=c.captureStream(10); window.fixtureCanvas=c; return fakeStream;
    }});""")
    open_assist(page,server_url)
    page.click("#share")
    expect(page.locator("#frame")).to_be_enabled()
    page.click("#feed")
    expect(page.locator("#mark")).to_be_visible()
    page.click("#voice")
    preview_text="Draft"
    page.evaluate("""() => { const item=[{transcript:'Draft'}]; item.isFinal=true;
        rec.onresult({resultIndex:0,results:[item]}); }""")
    expect(page.locator("#draft")).to_have_value(preview_text)
    page.click("#preview")
    expect(page.locator("#apply")).to_be_enabled(timeout=20000)
    page.evaluate("rec.onspeechstart()")
    expect(page.locator("#apply")).to_be_disabled()
    page.keyboard.press("Escape")
    assert page.evaluate("rec.stopped && fakeStream.getVideoTracks()[0].readyState==='ended'")
    expect(page.locator("#feed")).to_be_hidden()


def test_offline_audio_worklet_pauses_before_words(page, server_url):
    """Real AudioWorklet, virtual audio source and local transport double."""
    page.route("**/api/assist/capabilities", lambda r:r.fulfill(json={"models":[],"offline":["en"]}))
    page.route("**/api/assist/voice",lambda r:r.fulfill(json={"grant":"test"}))
    page.add_init_script("""
      window.WebSocket=class {
        readyState=1; bufferedAmount=0;
        constructor(){ setTimeout(()=>this.onopen(),1); }
        send(data){
          if(typeof data==='string') this.onmessage({data:'{"ready":true}'});
          else if (data.byteLength===2560) window.pcmReceived=true;
        }
        close(){window.socketClosed=true;}
      };
      Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
        window.sourceContext=new AudioContext({sampleRate:16000});
        const dest=sourceContext.createMediaStreamDestination();
        await sourceContext.resume();
        window.tone=sourceContext.createOscillator();
        tone.connect(dest);
        window.testInput=dest.stream;
        return testInput;
      }});
    """)
    open_assist(page, server_url)
    page.fill("#draft","Waiting for voice")
    page.click("#voice")
    page.wait_for_function("window.pcmReceived === true")
    page.click("#preview")
    expect(page.locator("#apply")).to_be_enabled(timeout=20000)
    page.evaluate("tone.start()")
    expect(page.locator("#apply")).to_be_disabled()
    page.click("#stop")
    assert page.evaluate("socketClosed && testInput.getAudioTracks()[0].readyState==='ended'")
    expect(page.locator("#note")).to_have_value("")
