let at=0,pending=false,resume=false,pair=false;
function choose(id,value){
 state[id]=value;
 for(const b of $('#'+id).querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.value===value));
}
function fail(){pending=resume=pair=false;$('#problem').hidden=false}
function apply(){
 if(v.readyState<1)return;
 pending=false;
 v.playbackRate=Number(state.speed);
 if(Math.abs(v.currentTime-at)>.0005)v.currentTime=at;
 if(resume){
  resume=false;
  v.play().catch(err=>{if(err.name!=='AbortError'&&err.name!=='NotAllowedError')fail()});
 }
}
