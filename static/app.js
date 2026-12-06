const $=id=>document.getElementById(id);
const msg=(s,bad=false)=>{$("message").textContent=s;$("message").style.color=bad?"#ff9b9b":"#ffcb75"};
$("browse").onclick=async()=>{try{const r=await fetch("/api/pick-folder",{method:"POST"});const d=await r.json();if(d.path)$("folder").value=d.path}catch(e){msg("Could not open folder picker.",true)}};
$("start").onclick=async()=>{
 const uri=$("uri").value.trim(),folder=$("folder").value.trim();
 if(!folder){msg("Choose a save folder first.",true);return}
 if(!uri){msg("Paste a magnet link or download URL.",true);return}
 $("start").disabled=true;msg("Adding download…");
 try{const r=await fetch("/api/add",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({uri,folder})});
 const d=await r.json();if(!r.ok)throw Error(d.error||"Could not add download");
 $("uri").value="";msg("Download added. Saving to: "+d.folder);refresh()
 }catch(e){msg(e.message,true)}finally{$("start").disabled=false}
};
async function act(gid,action){try{const r=await fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({gid,action})});const d=await r.json();if(!r.ok)throw Error(d.error);refresh()}catch(e){msg(e.message,true)}}
function fmt(n){n=Number(n||0);if(n<1024)return n+" B";if(n<1048576)return(n/1024).toFixed(1)+" KB";if(n<1073741824)return(n/1048576).toFixed(1)+" MB";return(n/1073741824).toFixed(2)+" GB"}
async function refresh(){try{
 const r=await fetch("/api/status"),d=await r.json();if(!r.ok)throw Error(d.error);
 const tasks=d.tasks||[];$("summary").textContent=tasks.length+" task(s)";
 if(!tasks.length){$("tasks").innerHTML='<p class="empty">No downloads yet. Add a magnet link above.</p>';return}
 $("tasks").innerHTML=tasks.map(t=>{
 const f=(t.files||[])[0]||{},name=f.path?f.path.split(/[\\/]/).pop():(t.gid||"Download");
 const total=Number(t.totalLength||0),done=Number(t.completedLength||0),pct=total?Math.min(100,done/total*100):0;
 const status=t.status==="active"?"Downloading":t.status==="waiting"?"Queued":t.status==="complete"?"Completed":t.status==="paused"?"Paused":t.status==="error"?"Error":"Stopped";
 let controls=t.status==="active"||t.status==="waiting"?'<button onclick="act(\''+t.gid+'\',\'pause\')">Pause</button>':
 (t.status==="paused"||t.status==="error")?'<button onclick="act(\''+t.gid+'\',\'resume\')">Resume / retry</button>':"";
 return '<div class="task"><div class="task-top"><span class="filename">'+esc(name)+'</span><span>'+status+'</span></div><div class="bar"><span style="width:'+pct+'%"></span></div><div class="muted">'+fmt(done)+' / '+fmt(total)+' · '+fmt(t.downloadSpeed)+'/s · '+pct.toFixed(1)+'%</div>'+(t.errorMessage?'<div class="muted">'+esc(t.errorMessage)+'</div>':"")+'<div class="actions">'+controls+'<button onclick="act(\''+t.gid+'\',\'remove\')">Remove</button></div></div>'
 }).join("")
 }catch(e){$("summary").textContent="Engine unavailable";$("tasks").innerHTML='<p class="empty">Could not contact the local download engine.</p>'}}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
setInterval(refresh,1500);refresh();
