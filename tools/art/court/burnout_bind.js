v.onloadedmetadata=apply;
v.onerror=fail;
v.onended=()=>{
 if(pair&&state.take==='dry'){
  pair=false;choose('take','spill');at=0;resume=true;show();
 }
};
v.onratechange=()=>{if(!pending)choose('speed',String(v.playbackRate))};
for(const id of Object.keys(state)){
 for(const b of $('#'+id).querySelectorAll('button'))b.onclick=()=>{
  const value=b.dataset.value;
  if(value===state[id])return;
  if(id==='speed'){choose(id,value);v.playbackRate=Number(value);return}
  if(id==='take')pair=false;
  if(!pending){at=v.currentTime;resume=!v.paused}
  v.pause();choose(id,value);show();
 };
}
for(const b of document.querySelectorAll('[data-frame]'))b.onclick=()=>{
 v.pause();pair=resume=false;at=(Number(b.dataset.frame)+.5)*10/256;show();
};
$('#both').onclick=()=>{choose('take','dry');pair=resume=true;at=0;show()};
function stop(){pair=resume=false;v.pause()}
window.addEventListener('pagehide',stop);
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
show();
