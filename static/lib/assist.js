/* One tab, one revocable preview. No remote selectors, executable model output or auto-send. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const words = Object.fromEntries([...$("labels").children].map(el => [el.dataset.key, el.textContent]));
  const show = key => { $("status").textContent = words[key]; };
  const preference = "meshctx.assist.destination.v1";
  const lang = document.documentElement.lang;
  let generation = 0, stream = null, mic = null, chat = null, pending = null, timer, controller;
  let captureId = 0;

  async function api(method, data, options = {}) {
    const res = await fetch("/api/assist/" + method, {
      method: data ? "POST" : "GET", cache: "no-store", redirect: "error",
      headers: {"Content-Type": "application/json", "X-MeshCtx-Assist": "1"},
      body: data && JSON.stringify(data), ...options
    });
    if (!res.ok) throw new Error(res.status === 409 ? "expired" : "error");
    return res.json();
  }
  const revoke = token => api("stop", {token}, {keepalive: true}).catch(() => {});
  function invalidate(reason) {
    generation++;
    clearTimeout(timer);
    if (controller) controller.abort();
    controller = null;
    if (pending) revoke(pending.token);
    pending = null;
    $("review").hidden = true;
    $("content").textContent = "";
    $("apply").disabled = true;
    $("preview").disabled = false;
    $("ask").disabled = !$("model").value;
    if (reason) show(reason);
  }
  function mute() {
    const previous = mic;
    mic = null;
    if (previous) previous.abort();
    $("interim").textContent = "";
    $("voice").setAttribute("aria-pressed", "false");
  }
  function release() {
    captureId++;
    if (stream) stream.getTracks().forEach(track => track.stop());
    stream = null;
    $("feed").srcObject = null;
    $("frame").checked = false;
    $("frame").disabled = true;
    $("feed").hidden = $("mark").hidden = true;
    $("empty").hidden = false;
  }
  function stop() {
    invalidate("off");
    mute();
    release();
    chat = null;
  }
  $("stop").onclick = stop;
  window.addEventListener("keydown", e => { if (e.key === "Escape") stop(); }, true);
  window.addEventListener("pagehide", stop);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { invalidate("off"); mute(); }
  });
  $("locale").onchange = () => {
    stop();
    const lang = $("locale").value;
    document.cookie = "meshctx_lang=" + lang + ";path=/;SameSite=Lax;max-age=31536000";
    try {
      localStorage.setItem("meshctx_lang", lang);
      localStorage.setItem("meshctx-lang", lang);
    } catch (_) { /* Cookie remains authoritative when storage is unavailable. */ }
    location.reload();
  };
  function mark(x, y) {
    const v = $("feed");
    if (!v.videoWidth) return;
    const scale = Math.min(v.clientWidth / v.videoWidth, v.clientHeight / v.videoHeight);
    const w = v.videoWidth * scale, h = v.videoHeight * scale;
    Object.assign($("mark").style, {left: (v.clientWidth - w)/2 + w*x + "px",
                                   top: (v.clientHeight - h)/2 + h*y + "px"});
    $("mark").hidden = false;
  }
  $("feed").onclick = e => {
    const v = e.currentTarget;
    const scale = Math.min(v.clientWidth/v.videoWidth, v.clientHeight/v.videoHeight);
    const x = .5 + (e.offsetX - v.clientWidth/2)/(v.videoWidth*scale);
    const y = .5 + (e.offsetY - v.clientHeight/2)/(v.videoHeight*scale);
    if (x >= 0 && x <= 1 && y >= 0 && y <= 1) mark(x,y);
  };
  $("share").onclick = async () => {
    invalidate("waiting");
    release();
    const id = captureId;
    try {
      const next = await navigator.mediaDevices.getDisplayMedia({
        video: {frameRate: {ideal: 8, max: 12}}, audio: false, monitorTypeSurfaces: "exclude",
        selfBrowserSurface: "exclude", surfaceSwitching: "exclude"
      });
      const track = next.getVideoTracks()[0];
      if (id !== captureId || !track || track.getSettings().displaySurface === "monitor") {
        next.getTracks().forEach(t => t.stop());
        if (id === captureId) show("error");
        return;
      }
      stream = next;
      track.onended = () => { if (id === captureId) stop(); };
      $("feed").srcObject = stream;
      $("feed").hidden = false;
      await $("feed").play();
      if (id !== captureId) return;
      $("empty").hidden = true;
      $("frame").disabled = false;
      show("ready");
    } catch {
      if (id === captureId) { release(); show("error"); }
    }
  };
  function jpeg() {
    const v = $("feed"), c = document.createElement("canvas");
    if (!stream || !v.videoWidth || stream.getVideoTracks()[0].readyState !== "live") throw Error();
    const scale = Math.min(1, 1280/v.videoWidth, 900/v.videoHeight);
    c.width = Math.round(v.videoWidth*scale);
    c.height = Math.round(v.videoHeight*scale);
    c.getContext("2d").drawImage(v,0,0,c.width,c.height);
    return c.toDataURL("image/jpeg", .76).split(",")[1];
  }
  // When an offline model is configured, never fall back silently to a network recognizer.
  let offline = false;
  async function listenLocal() {
    let audio, socket, source, node, input;
    const session = mic = {abort() {
      if (node) { node.port.onmessage = null; node.disconnect(); }
      if (source) source.disconnect();
      if (socket) socket.close();
      if (input) input.getTracks().forEach(t => t.stop());
      if (audio) audio.close().catch(() => {});
    }};
    const end = () => { if (mic === session) { mute(); invalidate("off"); } };
    $("voice").setAttribute("aria-pressed","true");
    try {
      audio = new AudioContext({sampleRate:16000});
      await audio.resume();
      await audio.audioWorklet.addModule("/static/lib/assist-audio.js");
      if (mic !== session) return;
      input = await navigator.mediaDevices.getUserMedia({video:false,audio:{channelCount:1}});
      if (mic !== session) { input.getTracks().forEach(t=>t.stop()); return; }
      input.getAudioTracks()[0].onended = end;
      const {grant} = await api("voice",{lang});
      if (mic !== session) return;
      const url = new URL("/api/assist/voice/stream",location.href);
      url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(url);
      socket.onopen = () => { if (mic === session) socket.send(grant); };
      socket.onclose = end;
      socket.onmessage = e => {
        if (mic !== session) return;
        const msg = JSON.parse(e.data);
        if (msg.ready) {
          source = audio.createMediaStreamSource(input);
          node = new AudioWorkletNode(audio,"assist-capture");
          node.port.onmessage = event => {
            if (mic !== session) return;
            if (event.data === "speech") { invalidate("listening"); return; }
            if (socket.readyState !== 1 || socket.bufferedAmount > 32000) { end(); return; }
            socket.send(event.data);
          };
          source.connect(node).connect(audio.destination);
          show("listening");
        } else if (msg.text) {
          invalidate("listening");
          if (msg.final) $("draft").value = msg.text;
          $("interim").textContent = msg.final ? "" : msg.text;
        }
      };
    } catch {
      if (mic === session) { mute(); show("error"); }
    }
  }
  api("capabilities").then(({models, offline: languages}) => {
    offline = (languages || []).includes(lang);
    if (offline) $("voice").textContent += " · " + $("empty").textContent.trim();
    $("voice").disabled = false;
    for (const name of models) $("model").add(new Option(name, name));
  }).catch(() => show("error"));
  $("ask").onclick = async () => {
    invalidate("waiting");
    mute();
    const id = generation;
    controller = new AbortController();
    $("ask").disabled = true;
    $("mark").hidden = true;
    try {
      const body = {model: $("model").value, lang, prompt: $("draft").value};
      if (!body.prompt.trim() || body.prompt.length > 4000) throw Error();
      if ($("frame").checked) body.jpeg = jpeg();
      $("frame").checked = false;
      const reply = await api("suggest", body, {signal: controller.signal});
      if (id !== generation) return;
      $("draft").value = reply.text;
      if (reply.point && body.jpeg) mark(...reply.point);
      show("ready");
    } catch { if (id === generation) show("error"); }
    finally {
      if (id === generation) {
        controller = null;
        $("ask").disabled = !$("model").value;
      }
    }
  };
  $("voice").onclick = () => {
    invalidate("ready");
    if (mic) { mute(); return; }
    if (offline) { listenLocal(); return; }
    try {
      const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      const recognizer = mic = new Recognition();
      recognizer.lang = ({zh:"zh-CN", en:"en-US", ja:"ja-JP", ko:"ko-KR", ar:"ar-SA",
                          he:"he-IL", fa:"fa-IR"})[lang] || lang;
      recognizer.continuous = true;
      recognizer.interimResults = true;
      recognizer.onspeechstart = () => { if (mic === recognizer) invalidate("listening"); };
      recognizer.onresult = e => {
        if (mic !== recognizer) return;
        invalidate("listening");
        let live = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const text = e.results[i][0].transcript;
          if (e.results[i].isFinal) $("draft").value = text.slice(0,8000);
          else live += text;
        }
        $("interim").textContent = live;
      };
      recognizer.onerror = () => { if (mic === recognizer) { mute(); show("error"); } };
      recognizer.onend = () => { if (mic === recognizer) { mute(); show("ready"); } };
      recognizer.start();
      $("voice").setAttribute("aria-pressed", "true");
      show("listening");
    } catch { mute(); show("error"); }
  };
  function changeTarget() {
    invalidate("ready");
    $("pair").hidden = $("target").value !== "chat";
    $("localNote").hidden = $("target").value !== "note";
  }
  $("target").onchange = changeTarget;
  for (const name of ["draft", "model", "note", "frame"]) {
    $(name).addEventListener("input", () => {
      if (name === "draft") mute();
      invalidate("changed");
    });
  }
  $("pair").onclick = () => {
    invalidate("ready");
    chat = window.open("/ui/chat", "_blank");
    if (!chat) show("error");
  };
  function field(target) {
    if (target === "note") return $("note");
    if (target !== "chat") return null;
    if (!chat || chat.closed || chat.location.origin !== location.origin ||
        chat.location.pathname !== "/ui/chat") throw Error("select");
    const input = chat.document.querySelector("textarea#input");
    if (!input || input.value || !input.getClientRects().length || input.readOnly || input.disabled)
      throw Error("select");
    return input;
  }
  function exported(target, text) {
    if (target === "csv") {
      // Treat every line as literal text, never an executable spreadsheet formula.
      return "\ufeff" + text.split(/\r\n?|\n/).map(line => {
        if (/^\s*[=+@-]|^[\t\r]/.test(line)) line = "'" + line;
        return '"' + line.replaceAll('"','""') + '"';
      }).join("\r\n") + "\r\n";
    }
    if (target === "eml") {
      return "X-Unsent: 1\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=UTF-8\r\n" +
        "Content-Transfer-Encoding: 8bit\r\n\r\n" + text.replace(/\r\n?|\n/g,"\r\n");
    }
    return text;
  }
  function download(target, data) {
    const types = {txt: "text/plain", csv: "text/csv", eml: "message/rfc822"};
    if (!Object.hasOwn(types,target)) throw Error();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([data], {type: types[target]}));
    a.download = "MeshCtx." + target;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }
  function valid(p) {
    return generation === p.id && !document.hidden && p.text === $("draft").value &&
      p.target === $("target").value && field(p.target) === p.input &&
      (!p.input || (p.input.isConnected && p.input.value === p.before));
  }
  function fail(error) {
    invalidate(["expired", "changed", "select"].includes(error.message) ? error.message : "error");
  }
  $("preview").onclick = async () => {
    invalidate("waiting");
    const p = {id: generation, target: $("target").value, text: $("draft").value};
    if (!p.text.trim()) { show("empty"); return; }
    $("preview").disabled = true;
    try {
      p.input = field(p.target);
      p.before = p.input && p.input.value;
      p.data = exported(p.target, p.text);
      if (p.input && p.target === "chat") {
        p.input.addEventListener("input", () => {
          if (generation === p.id && pending === p) invalidate("changed");
        }, {once:true});
      }
      const bytes = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(p.data));
      p.digest = Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2,"0")).join("");
      if (!valid(p)) throw Error("changed");
      const plan = await api("plan", {target:p.target, digest:p.digest});
      p.token = plan.token;
      if (!valid(p) || plan.target !== p.target) throw Error("changed");
      pending = p;
      $("chosen").textContent = $("target").selectedOptions[0].text;
      $("content").textContent = p.data;
      $("review").hidden = false;
      $("apply").disabled = false;
      timer = setTimeout(() => invalidate("expired"), plan.ttl*1000);
      show("ready");
    } catch (error) {
      if (p.token) revoke(p.token);
      if (p.id === generation) fail(error);
    } finally {
      if (p.id === generation) $("preview").disabled = false;
    }
  };
  $("apply").onclick = async () => {
    const p = pending;
    if (!p || $("apply").disabled) return;
    $("apply").disabled = true;
    show("waiting");
    try {
      if (!valid(p)) throw Error("changed");
      const auth = await api("confirm",{target:p.target,token:p.token,digest:p.digest});
      if (!valid(p) || auth.target !== p.target) throw Error("changed");
      // Final check and dispatch share one JS task. No delayed clicks or Enter key.
      clearTimeout(timer);
      pending = null;
      let observed = "failed";
      if (p.input) {
        p.input.value = p.text;
        if (p.target === "chat") p.input.dispatchEvent(new chat.Event("input", {bubbles:true}));
        await new Promise(requestAnimationFrame);
        if (p.input.isConnected && p.input.value === p.text) observed = "matched";
      } else {
        download(p.target,p.data);
        observed = "download_requested";
      }
      const outcome = await api("result",{receipt:auth.receipt,observed});
      if (p.id !== generation) return;
      if (outcome.verified && $("remember").checked) {
        try { localStorage.setItem(preference,p.target); } catch {}
      }
      invalidate(outcome.verified ? "matched" : observed === "download_requested" ? "download" : "error");
    } catch (error) { if (p.id === generation) fail(error); }
  };
  function forget() {
    $("remember").checked = false;
    try { localStorage.removeItem(preference); } catch {}
  }
  $("clear").onclick = forget;
  $("remember").onchange = () => { if (!$("remember").checked) forget(); };
  try {
    const saved = localStorage.getItem(preference);
    if (["chat","note"].includes(saved)) {
      $("target").value = saved;
      $("remember").checked = true;
      changeTarget();
    }
  } catch {}
})();
