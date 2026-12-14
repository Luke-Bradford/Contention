// Local contact sheets from the individual Blender renders for visual checks.
const {chromium}=require('playwright');
const path=require('node:path');
const fs=require('node:fs');
const {pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
(async()=>{
 const out=path.resolve(__dirname,'../../../Saved/Court/Field/Motorpool/Yard');
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const p=await browser.newPage({viewport:{width:1440,height:820}});
  async function render(sheet,html){
   fs.writeFileSync(sheet,'<!doctype html><meta charset="utf-8">'+html);
   await p.goto(pathToFileURL(sheet).href);
   await p.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())));
   await p.screenshot({path:sheet.replace('.html','.png'),fullPage:true});
  }
  for(const pair of ['adc edp','psa scu','dsa iof']){
   const names=fs.readdirSync(out).filter(n=>pair.split(' ').includes(n.slice(0,3))&&n.endsWith('-base.png'));
   const sheet=path.join(out,pair.replace(' ','-')+'.html');
   await render(sheet,'<style>body{background:#192021;margin:0;display:grid;grid-template-columns:repeat(4,1fr);color:white;font:16px system-ui}img{width:100%;display:block}div{text-align:center;padding:4px}</style>'+names.map(n=>'<div><img src="'+n+'">'+n.slice(0,-9)+'</div>').join(''));
  }
  const studies=JSON.parse(execFileSync('python',['-c',
   'import json; from pool_gallery import drawings, STUDIES; art=dict(drawings()); print(json.dumps([(k,v[0],*art[k][:5]) for k,v in STUDIES.items()]))'
  ],{cwd:__dirname,encoding:'utf8'}));
  function tileAspect(src,cols,rows){
   const png=fs.readFileSync(path.join(out,src+'.png'));
   return (png.readUInt32BE(16)*rows)/(png.readUInt32BE(20)*cols);
  }
  const css=`<style>
   body{margin:0;padding:16px 20px;background:#192021;color:#eef1ed;font:18px system-ui}
   article{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;align-items:center}
   section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
   h2{color:#c3cbbc;font:600 18px system-ui;margin:0 0 4px;letter-spacing:1px}
   b{display:block;padding:8px 0 5px}img{width:100%;display:block}div{overflow:hidden}
   </style>`;
  await render(path.join(out,'compare.html'),css+
   '<article><h2>CONCEPT</h2><h2>PREVIOUS MODEL</h2><h2>REVISED MODEL</h2></article>'+
   studies.map(([key,label,src,x,y,cols,rows])=>
    `<b>${label}</b><article><div style="aspect-ratio:${tileAspect(src,cols,rows)};width:100%;min-height:0"><img src="${src}.png" style="width:${cols*100}%;transform:translate(${-100*x/cols}%,${-100*y/rows}%)"></div>
    <img src="Fleet01/${key}-base.png"><img src="${key}-base.png"></article>`
   ).join(''));
  await render(path.join(out,'field.html'),css+'<section>'+studies.map(([key,label])=>
   `<div><b>${label}</b><img src="${key}-field.png"></div>`).join('')+'</section>');
 }finally{await browser.close()}
})();
