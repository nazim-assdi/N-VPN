import { invoke } from "@tauri-apps/api/core";
import "./styles.css";
const state = { vpn: { status: "unknown" }, servers: [], busy: false, bridge: Boolean(window.__TAURI_INTERNALS__) };
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function msg(text, bad=false) { const el=$("#toast"); el.textContent=text; el.className="toast show"+(bad?" bad":""); clearTimeout(msg.timer); msg.timer=setTimeout(()=>el.className="toast",3200); }
function status() { return String(state.vpn.status || "unknown").toLowerCase(); }
function connected() { return status()==="connected"; }
function busy() { return state.busy || ["connecting","disconnecting","reconnecting","starting","stopping"].includes(status()); }
function locationOf(s) { return s ? [s.city,s.country].filter(Boolean).join(", ") || "Location unavailable" : "—"; }
function view(name) { $$(".view-panel").forEach(x=>x.classList.toggle("active",x.id==="view-"+name)); $$(".nav-item").forEach(x=>x.classList.toggle("active",x.dataset.view===name)); $("#page-label").textContent=name[0].toUpperCase()+name.slice(1); }
function renderStatus() {
 const st=status(), online=connected(), known=!["unknown","unavailable","error"].includes(st);
 const pill=$("#status-pill"); pill.textContent=online?"Connected":busy()?"Connecting":known?"Disconnected":"Unavailable"; pill.className="status-pill "+(online?"online":busy()?"pending":known?"offline":"unknown");
 $("#connect-toggle").disabled=!state.bridge||!known||busy(); $("#connect-toggle").classList.toggle("connected",online);
 $("#connect-label").textContent=online?"Disconnect":busy()?"Connecting":"Connect";
 $("#connection-title").textContent=online?"Your tunnel is active":busy()?"Establishing connection":known?"You are not connected":"Engine connection unavailable";
 $("#connection-description").textContent=online?"Radiance reports an active VPN tunnel.":known?"Connect to a server to start your private route.":"No live tunnel status has been received.";
 $("#active-server").textContent=state.vpn.server||"Smart Location"; $("#active-location").textContent=state.vpn.location||"—"; $("#active-latency").textContent=state.vpn.latency_ms?state.vpn.latency_ms+" ms":"—"; $("#active-location-label").textContent=state.vpn.location||"Smart Location";
 $("#service-status").textContent=online?"Connected":known?"Ready":"Not detected"; $("#engine-label").textContent=known?"Engine available":"Engine offline"; $("#engine-dot").classList.toggle("ready",known);
 $("#engine-note").textContent=online?"Tunnel active and managed by Radiance":known?"Local Windows service responded":"Start or repair the N-VPN service";
 $("#smart-connect").disabled=!state.bridge||!known||busy(); $("#connection-error").hidden=!state.vpn.error; $("#connection-error").textContent=state.vpn.error||""; $("#server-count").textContent=state.servers.length;
}
function renderServers() {
 $("#server-total").textContent=state.servers.length+" servers"; $("#server-total-home").textContent=state.servers.length; $("#empty-servers").hidden=state.servers.length>0;
 $("#server-list").innerHTML=state.servers.map(s=>'<article class="server-card"><div class="server-avatar">'+esc((s.city||s.tag||"N")[0].toUpperCase())+'</div><div class="server-info"><b>'+esc(s.tag)+'</b><small>'+esc(locationOf(s))+'</small></div><div class="server-type">'+esc(s.type||"Proxy")+'</div><button data-connect="'+esc(s.tag)+'">Connect</button>'+(s.is_private?'<button class="remove" data-remove="'+esc(s.tag)+'">×</button>':"")+'</article>').join("");
 $("#server-preview").innerHTML=state.servers.slice(0,3).map(s=>'<button class="preview-server" data-connect="'+esc(s.tag)+'"><b>◎</b><span>'+esc(s.tag)+'<small>'+esc(locationOf(s))+'</small></span>↗</button>').join("")||'<div class="preview-empty">Import a server profile to see available routes.</div>';
 $$("[data-connect]").forEach(b=>b.addEventListener("click",()=>connect(b.dataset.connect)));
 $$("[data-remove]").forEach(b=>b.addEventListener("click",()=>removeServer(b.dataset.remove)));
}
async function refresh() {
 if(!state.bridge){state.vpn={status:"unavailable",error:"Open the installed Windows app to connect to the VPN engine."};state.servers=[];renderStatus();renderServers();return;}
 try{const r=await Promise.all([invoke("vpn_status"),invoke("list_servers")]);state.vpn=r[0]||{status:"unknown"};state.vpn.error="";state.servers=Array.isArray(r[1])?r[1]:[];}
 catch(e){state.vpn={status:"unavailable",error:String(e)};state.servers=[];}
 renderStatus();renderServers();
}
async function connect(tag="auto"){if(state.busy||!state.bridge)return;state.busy=true;renderStatus();try{await invoke("connect_vpn",{tag:tag||"auto"});msg("Connection request sent to Radiance.");}catch(e){msg(String(e),true);}finally{state.busy=false;await refresh();}}
async function disconnect(){if(state.busy||!state.bridge)return;state.busy=true;renderStatus();try{await invoke("disconnect_vpn");msg("Disconnect request sent.");}catch(e){msg(String(e),true);}finally{state.busy=false;await refresh();}}
async function removeServer(tag){if(!confirm("Remove server "+tag+"?"))return;try{await invoke("remove_server",{tag});msg("Server removed.");await refresh();}catch(e){msg(String(e),true);}}
function openImport(){$("#import-feedback").textContent="";$("#server-profile-name").value="";$("#server-urls").value="";$("#import-dialog").showModal();}
async function importServers(e){e.preventDefault();const raw=$("#server-urls").value.trim();const name=$("#server-profile-name").value.trim();if(!raw){$("#import-feedback").textContent="Paste at least one link or a WireGuard .conf file.";return;}let urls;if(raw.toLowerCase().includes("[interface]")){if(name)urls=["# N-VPN-Name: "+name+"\n"+raw];else urls=[raw];}else{urls=raw.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);}const b=$("#import-submit");b.disabled=true;$("#import-feedback").textContent="Validating with Go engine…";try{const r=await invoke("add_servers",{urls});$("#import-dialog").close();msg((r.added?.length||0)+" profile(s) imported.");view("servers");await refresh();}catch(err){$("#import-feedback").textContent=String(err);}finally{b.disabled=false;}}
function theme(t){document.documentElement.dataset.theme=t;localStorage.setItem("nvpn-lite-theme",t);$$("[data-theme-choice]").forEach(b=>b.classList.toggle("active",b.dataset.themeChoice===t));}
$$(".nav-item").forEach(b=>b.addEventListener("click",()=>view(b.dataset.view)));$$("[data-open-view]").forEach(b=>b.addEventListener("click",()=>view(b.dataset.openView)));
$("#connect-toggle").addEventListener("click",()=>connected()?disconnect():connect("auto"));$("#smart-connect").addEventListener("click",()=>connect("auto"));
$("#open-import").addEventListener("click",openImport);$("#empty-import").addEventListener("click",openImport);$("#import-form").addEventListener("submit",importServers);$("#close-dialog").addEventListener("click",()=>$("#import-dialog").close());$("[data-provider]").forEach(b=>b.addEventListener("click",async()=>{try{await invoke("open_provider",{provider:b.dataset.provider});}catch(e){msg(String(e),true);}}));
$("#refresh-servers").addEventListener("click",refresh);
$("#theme-toggle").addEventListener("click",()=>theme(document.documentElement.dataset.theme==="light"?"dark":"light"));$$("[data-theme-choice]").forEach(b=>b.addEventListener("click",()=>theme(b.dataset.themeChoice)));
theme(localStorage.getItem("nvpn-lite-theme")||"dark");renderStatus();renderServers();refresh();if(state.bridge)setInterval(refresh,3000);