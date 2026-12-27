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
  function render(state) {
    const {enabled,devices,messages,now} = state;
    if (selected && selected !== state.selected) $("draft").value = "";
    selected = state.selected;
    const active = devices.find(x => x.id === selected);
    const online = d => enabled && now - d.seen < 10;
    if ($("qr").open && (!enabled || devices.length > Number($("qr").dataset.count))) closeInvite();
    $("status").textContent = enabled ? (active ? t(online(active)?"online":"offline") : t("waiting")) : t("closed");
    $("dot").classList.toggle("on", enabled);
    $("connected").hidden = !enabled;
    $("start").hidden = enabled;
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
      if (m.action!=="message" && m.action!=="result") bubble.append(node("b",label(m.action)+" · #"+m.id));
      const text=node("div",m.action==="result"?"#"+m.reply_to+" · "+t(m.text):m.text);
      text.dir="auto";
      bubble.append(text,node("small", t(m.sender)+" · "+formatTime(m.stamp)+
        (own ? " · "+t(active.ack>=m.id?"delivered":"queued") : "")));
      if (!own && m.action === "message") {
        const handoff = node("button", t("toChat"), "handoff");
        handoff.onclick = () => chatDraft(m.text);
        bubble.append(handoff);
      }
      history.append(bubble);
    }
    if (follow || messages.at(-1)?.sender==="pc") history.scrollTop=history.scrollHeight;
  }
  async function refresh() {
    const n=++generation;
    try {
      const state=await request("state?device="+encodeURIComponent(selected));
      if (generation===n) render(state);
    } catch (_) {
      if (n===generation) { $("status").textContent=t("error"); $("controls").disabled=true; }
    }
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
    act("enable", () => request("enable",{host:$("host").value.trim(),port:Number($("port").value)}));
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
  $("action").onchange=()=>{
    const a=$("action").value;
    $("platform").hidden=!["open","share"].includes(a);
    $("draft").hidden=["open","camera"].includes(a);
  };
  $("compose").onsubmit = ev => {
    ev.preventDefault();
    const a=$("action").value;
    const action=$("platform").hidden ? a : a+"_"+$("platform").value;
    const text=$("draft").hidden ? label(action) : $("draft").value.trim();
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
  setInterval(()=>{if (!document.hidden) refresh();},2500);
  document.addEventListener("visibilitychange",()=>{if (!document.hidden) refresh();});
})();
