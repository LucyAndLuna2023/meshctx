(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const strings = JSON.parse($("strings").textContent);
  const t = id => strings[id] || id;
  const platforms = ["wechat", "wecom", "feishu", "telegram"];
  let selected = "", generation = 0, signature = "", sendKey, ticket, initialized = false;
  function node(tag, value, cls) {
    const el = document.createElement(tag);
    if (value !== undefined) el.textContent = value;
    if (cls) el.className = cls;
    return el;
  }
  for (const option of ["message", "open", "share", "map", "calendar", "dial", "camera"]) {
    $("action").add(new Option(t(option), option));
  }
  for (const p of platforms) $("platform").add(new Option(t(p), p));
  function label(action) {
    const [a, p] = action.split("_");
    return t(a) + (p ? " · " + t(p) : "");
  }
  function formatTime(s) {
    return new Date(s * 1000).toLocaleTimeString(document.documentElement.lang,
      {hour:"2-digit", minute:"2-digit"});
  }
  async function request(path, data) {
    const headers = {"X-MeshCtx-Mobile":"1"};
    const opts = {headers, cache:"no-store", redirect:"error"};
    if (data) {
      headers["Content-Type"] = "application/json";
      opts.method = "POST";
      opts.body = JSON.stringify(data);
    }
    const response = await fetch("/api/mobile/" + path, opts);
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  }
  function closeInvite() {
    if ($("qr").open) $("qr").close();
    const payload = $("payload").value;
    $("payload").value = "";
    if (payload) request("cancel", {code:JSON.parse(payload).code})
      .catch(() => { $("alert").textContent=t("error"); });
    $("picture").removeAttribute("src");
    clearInterval(ticket);
  }
  function chatDraft(text) {
    const chat = window.open("/ui/chat", "_blank");
    const until = Date.now() + 12000;
    const fail = () => { $("alert").textContent = t("error"); };
    function write() {
      try {
        if (!chat || chat.closed || Date.now() > until) return fail();
        if (chat.location.href === "about:blank" || chat.document.readyState !== "complete")
          return setTimeout(write, 100);
        if (chat.location.origin !== location.origin || chat.location.pathname !== "/ui/chat")
          return fail();
        const field = chat.document.querySelector("textarea#input");
        if (!field || !field.getClientRects().length || field.value || field.readOnly || field.disabled)
          return fail();
        field.value = text;
        field.dispatchEvent(new chat.Event("input", {bubbles:true}));
        field.focus();
      } catch (_) { fail(); }
    }
    write();
  }
  let review;
  function closeReview() {
    if (review) review.abort.abort();
    review = null;
    if ($("response").open) $("response").close();
    $("photo").removeAttribute("src");
    $("photo").hidden = $("photoActions").hidden = $("models").hidden = true;
    $("answer").value = $("feedback").textContent = $("question").textContent = "";
    $("model").replaceChildren();
  }
  function activeReview(r) {
    return r && r===review && r.device===selected && $("response").open;
  }
  function updateReview() {
    const r=review;
    if (!r) return;
    const hasAnswer=!!$("answer").value.trim();
    $("read").disabled=r.busy || hasAnswer || !r.jpeg;
    $("erase").disabled=r.busy || !r.jpeg;
    $("askModel").disabled=r.busy || hasAnswer || !$("model").value;
    $("model").disabled=r.busy;
    $("answer").readOnly=r.busy;
    $("reply").disabled=r.busy || !hasAnswer || !r.enabled || r.answered;
  }
  async function assist(r, path, payload) {
    const opts={signal:r.abort.signal,cache:"no-store",redirect:"error",headers:{"X-MeshCtx-Assist":"1"}};
    if (payload) {
      opts.method="POST";
      opts.headers["Content-Type"]="application/json";
      opts.body=JSON.stringify(payload);
    }
    const response=await fetch("/api/assist/"+path,opts);
    if (!response.ok) throw Error("assist");
    return response.json();
  }
  function inspect(r, operation) {
    return request("inspect",{device:r.device,message_id:r.id,operation});
  }
  async function showReview(m, active, enabled, answered) {
    closeReview();
    const r=review={device:active.id,id:m.id,prompt:m.text,abort:new AbortController(),
      jpeg:null,busy:m.action==="picture",enabled,answered};
    $("forPhone").textContent=active.name+" · #"+m.id;
    $("question").textContent=m.text;
    $("response").showModal();
    updateReview();
    assist(r,"capabilities").then(data=>{
      if (!activeReview(r) || !data.models?.length) return;
      $("model").add(new Option(t("model"),""));
      for (const id of data.models) $("model").add(new Option(id,id));
      $("models").hidden=false;
      updateReview();
    }).catch(()=>{}); // Manual reply and local OCR work without a model.
    if (m.action==="picture") {
      $("feedback").textContent="…";
      try {
        const data=await inspect(r,"preview");
        if (!activeReview(r)) return;
        $("photo").src="data:image/jpeg;base64,"+data.jpeg;
        await $("photo").decode();
        if (!activeReview(r)) return;
        r.jpeg=data.jpeg;
        $("photoPane").hidden=$("photo").hidden=$("photoActions").hidden=false;
        $("feedback").textContent="";
      } catch (_) {
        if (activeReview(r)) $("feedback").textContent=t("gone");
      } finally {
        if (activeReview(r)) { r.busy=false; updateReview(); }
      }
    }
  }
  async function reviewAction(name) {
    const r=review;
    if (!activeReview(r) || r.busy || $(name).disabled) return;
    if (name==="erase" && !confirm(t("removePhoto")+"?")) return;
    if (name==="askModel" && !confirm(t("modelCheck")+"\n"+$("model").value)) return;
    r.busy=true;
    $("feedback").textContent="…";
    updateReview();
    try {
      if (name==="erase") {
        await inspect(r,"remove");
        if (!activeReview(r)) return;
        r.jpeg=null;
        $("photoPane").hidden=$("photo").hidden=$("photoActions").hidden=true;
        $("photo").removeAttribute("src");
        $("feedback").textContent=t("gone");
      } else if (name==="reply") {
        const text=$("answer").value.trim();
        if (r.last!==text) {r.nonce=crypto.randomUUID();r.last=text;}
        await request("send",{device:r.device,reply_to:r.id,text,nonce:r.nonce});
        if (activeReview(r)) closeReview();
        await refresh();
      } else {
        const data=name==="read" ? await inspect(r,"read") : await assist(r,"suggest",{
          model:$("model").value,lang:document.documentElement.lang,prompt:r.prompt,jpeg:r.jpeg
        });
        if (!activeReview(r)) return;
        $("answer").value=Array.from(data.text || "").slice(0,2000).join("");
        $("feedback").textContent=$("answer").value?"":t("noRead");
      }
    } catch (_) {
      if (activeReview(r)) $("feedback").textContent=t(name==="read"?"noRead":"error");
    } finally {
      if (activeReview(r)) {r.busy=false;updateReview();}
    }
  }
  $("dismiss").onclick=closeReview;
  $("response").oncancel=e=>{e.preventDefault();closeReview();};
  $("answer").oninput=$("model").onchange=updateReview;
  for (const key of ["erase","read","askModel","reply"]) $(key).onclick=()=>reviewAction(key);
  function render(state) {
    const {enabled,devices,messages,now} = state;
    if (selected && selected !== state.selected) $("draft").value = "";
    selected = state.selected;
    const active = devices.find(x => x.id === selected);
    const online = d => enabled && now - d.seen < 26;
    if ($("qr").open && (!enabled || devices.length > Number($("qr").dataset.count))) closeInvite();
    $("status").textContent = enabled ? (active ? t(online(active)?"online":"offline") : t("waiting")) : t("closed");
    $("dot").classList.toggle("on", enabled);
    $("connected").hidden = !enabled;
    $("start").hidden = enabled;
    $("allowExtract").disabled=enabled || !state.reader_available;
    if ($("allowExtract").disabled) $("allowExtract").checked=false;
    $("readerHelp").textContent=t(state.reader_available?"extractHelp":"readerMissing");
    $("readerOn").hidden=!state.allow_extract;
    const extra=$("platform").querySelector('option[value="other"]');
    if (active?.chooser && !extra) $("platform").add(new Option(t("other"),"other"));
    if (!active?.chooser && extra) {
      if ($("platform").value==="other") {
        $("action").value="message";
        $("action").onchange();
      }
      extra.remove();
    }
    $("address").textContent = state.host + ":" + state.port;
    if (!initialized && state.choices.length) {
      for (const addr of state.choices) $("hosts").append(new Option(addr,addr));
      if (!$("host").value) $("host").value = state.choices[0];
      initialized = true;
    }
    $("controls").disabled = !active || !enabled;
    $("peer").textContent = active ? active.name : t("waiting");
    $("seen").textContent = active ? (t(online(active)?"online":"offline")+" · "+formatTime(active.seen)) : "";
    $("revoke").hidden = !active;
    $("devices").replaceChildren();
    for (const d of devices) {
      const btn = node("button",d.name,d.id===selected?"active":"");
      btn.append(node("small",t(online(d)?"online":"offline")+" · "+d.id.slice(-6)));
      btn.onclick = () => {
        if (selected!==d.id) {
          $("draft").value=""; sendKey=null;
          $("action").value="message"; $("action").onchange();
        }
        selected=d.id;
        $("controls").disabled = true;
        refresh();
      };
      $("devices").append(btn);
    }
    const answered=new Set(messages.filter(m=>m.sender==="pc" && m.reply_to).map(m=>m.reply_to));
    if (review) {
      if (!active || selected!==review.device || !messages.some(m=>m.id===review.id)) closeReview();
      else {review.enabled=enabled;review.answered=answered.has(review.id);updateReview();}
    }
    const key = JSON.stringify([selected,active?.ack,messages]);
    if (signature===key) return;
    signature = key;
    const history=$("history");
    const follow=history.scrollTop+history.clientHeight>=history.scrollHeight-32;
    history.replaceChildren();
    if (!messages.length) history.append(node("p",t("empty"),"empty"));
    for (const m of messages) {
      const own=m.sender==="pc";
      const bubble=node("article",undefined,own?"own":"");
      if (own && m.reply_to) bubble.append(node("b",t("answer")+" · #"+m.reply_to));
      if (m.action!=="message" && m.action!=="result") bubble.append(node("b",label(m.action)+" · #"+m.id));
      const text=node("div",m.action==="result"?"#"+m.reply_to+" · "+t(m.text):m.text);
      text.dir="auto";
      bubble.append(text,node("small", t(m.sender)+" · "+formatTime(m.stamp)+
        (own ? " · "+t(active.ack>=m.id?"delivered":"queued") : "")));
      if (!own && ["question","picture"].includes(m.action)) {
        const respond=node("button",answered.has(m.id)?t("answer"):t("respond"),"handoff");
        respond.onclick=()=>showReview(m,active,!$("controls").disabled,answered.has(m.id));
        bubble.append(respond);
      }
      if (!own && m.action === "message") {
        const handoff = node("button", t("toChat"), "handoff");
        handoff.onclick = () => chatDraft(m.text);
        bubble.append(handoff);
      }
      history.append(bubble);
    }
    if (follow || messages.at(-1)?.sender==="pc") history.scrollTop=history.scrollHeight;
  }
  let refreshing=0;
  async function refresh() {
    const n=++generation;
    refreshing++;
    try {
      const state=await request("state?device="+encodeURIComponent(selected));
      if (generation===n) render(state);
    } catch (_) {
      if (n===generation) { $("status").textContent=t("error"); $("controls").disabled=true; }
    } finally { refreshing--; }
  }
  async function act(button, run) {
    const el=$(button);
    el.disabled=true; $("alert").textContent="";
    try { await run(); await refresh(); }
    catch (_) { $("alert").textContent=t("error"); }
    finally { el.disabled=false; }
  }
  $("start").onsubmit = ev => {
    ev.preventDefault();
    const options={host:$("host").value.trim(),port:Number($("port").value)};
    if (!$("allowExtract").disabled && $("allowExtract").checked) options.allow_extract=true;
    act("enable", () => request("enable",options));
  };
  $("off").onclick = () => act("off",async () => {closeInvite(); await request("disable",{});});
  $("invite").onclick = () => act("invite",async () => {
    const data=await request("pairing",{});
    $("qr").dataset.count=$("devices").children.length;
    $("picture").src="data:image/png;base64,"+data.qr;
    $("payload").value=data.payload;
    $("qr").showModal();
    const until=Date.now()+data.expires*1000;
    const tick=()=> {
      const seconds=Math.ceil((until-Date.now())/1000);
      $("seconds").textContent=seconds+"s";
      if (seconds<=0) closeInvite();
    };
    tick(); ticket=setInterval(tick,1000);
  });
  $("copy").onclick = async () => {
    try { await navigator.clipboard.writeText($("payload").value); }
    catch (_) { $("payload").select(); }
  };
  $("close").onclick=closeInvite;
  $("qr").onclose=closeInvite;
  $("revoke").onclick = () => {
    if (!selected || !confirm(t("remove"))) return;
    const device=selected;
    act("revoke", async () => {
      await request("revoke",{device}); selected=""; $("draft").value="";
    });
  };
  $("action").onchange=$("platform").onchange=()=>{
    const a=$("action").value;
    const choose=a==="open" && $("platform").value==="other";
    $("platform").hidden=!["open","share"].includes(a);
    $("draft").hidden=!choose && ["open","camera"].includes(a);
    $("draft").placeholder=t(choose?"appHint":"message");
  };
  $("compose").onsubmit = ev => {
    ev.preventDefault();
    const a=$("action").value;
    const action=$("platform").hidden ? a : a+"_"+$("platform").value;
    const text=$("draft").hidden ? label(action) :
      $("draft").value.trim() || (action==="open_other"?label(action):"");
    if (!text || !selected || $("controls").disabled || $("send").disabled) return;
    const key=JSON.stringify([selected,action,text]);
    if (sendKey?.key!==key) sendKey={key,nonce:crypto.randomUUID().replaceAll("-","")};
    const item={device:selected,action,text,nonce:sendKey.nonce};
    act("send",async () => {
      await request("send",item);
      sendKey=null;
      if (selected===item.device && $("draft").value.trim()===text) $("draft").value="";
    });
  };
  $("locale").onchange=()=>{
    document.cookie="meshctx_lang="+$("locale").value+";path=/;SameSite=Lax;max-age=31536000";
    location.reload();
  };
  refresh();
  setInterval(()=>{if (!document.hidden && !refreshing) refresh();},2500);
  document.addEventListener("visibilitychange",()=>{if (!document.hidden) refresh();});
})();
