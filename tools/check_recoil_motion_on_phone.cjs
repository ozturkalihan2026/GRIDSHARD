const {chromium}=require('@playwright/test');
const fs=require('node:fs'),path=require('node:path');
async function sampleMotion(page,duration=7000){
  return page.evaluate(duration=>new Promise(resolve=>{
    const samples=[];const start=performance.now();
    const frame=()=>{
      const r=document.querySelector('#board [data-device="recoil_cannon"]');
      if(r){const head=r.querySelector('.module-recoil-sled'),foot=r.querySelector('.module-recoil-pedestal');
        samples.push({at:performance.now()-start,heading:r.dataset.heading,phase:r.dataset.phase,
          translate:getComputedStyle(head).translate,animation:getComputedStyle(head).animationName,
          pedestal:getComputedStyle(foot).translate,src:head.getAttribute('src')});}
      if(performance.now()-start<duration)requestAnimationFrame(frame);
      else resolve({quality:document.body.dataset.graphics,reduced:matchMedia('(prefers-reduced-motion:reduce)').matches,
        hidden:document.hidden,samples});
    };requestAnimationFrame(frame);
  }),duration);
}
async function main(){
  const browser=await chromium.connectOverCDP('http://127.0.0.1:9235');
  try{
    const page=browser.contexts().flatMap(c=>c.pages()).find(p=>p.url()==='http://127.0.0.1:8893/__e2e/recoil/phone?e2e=1');
    if(!page)throw Error('Owned phone QA tab missing');
    const result=await sampleMotion(page);
    fs.writeFileSync(path.resolve(__dirname,'../qa_reports/card01-phone-motion.json'),JSON.stringify(result,null,2)+'\n');
    console.log(JSON.stringify({quality:result.quality,reduced:result.reduced,hidden:result.hidden,
      frames:result.samples.length,phases:[...new Set(result.samples.map(s=>s.phase))],
      headings:[...new Set(result.samples.map(s=>s.heading))],
      movingFrames:result.samples.filter(s=>!['none','0px','0px 0px','0% 0%'].includes(s.translate)).length,
      animations:[...new Set(result.samples.map(s=>s.animation))]}));
  }finally{await browser.close();}
}
module.exports={sampleMotion};
if(require.main===module)main().catch(e=>{console.error(e.message);process.exitCode=1;});
