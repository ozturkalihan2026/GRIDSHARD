/* Local art review, never an ownership grant or game page. */
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('@playwright/test');
const root=path.resolve(__dirname,'..');
const art=path.join(root,'client/assets/ui/cosmetics-season-v1');
const uri=file=>`data:${file.endsWith('.svg')?'image/svg+xml':'image/webp'};base64,${fs.readFileSync(file).toString('base64')}`;
const profile=uri(path.join(root,'client/assets/ui/common-icons-v1/profile.webp'));
const rows=[['magnetic_bridge','Manyetik Köprü','Magnetic Bridge'],['copper_weave','Bakır Örgü','Copper Weave'],['broken_ring','Kırık Halka','Broken Ring']];
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1315,height:680},deviceScaleFactor:1});
  const cards=rows.map(([id,tr,en])=>{
   const frame=uri(path.join(art,id+'_frame.svg')),background=uri(path.join(art,id+'_background.svg'));
   return `<section><h2>${tr}</h2><p>${en} · Sezon koleksiyonu</p><div class="identity" style="background-image:url('${background}')"><div class="portrait"><img class="face" src="${profile}"><img class="frame" src="${frame}"></div><div class="name"><strong>Uç</strong><small>GRIDSHARD Efsanesi</small></div><b class="score">10.030 🏆</b></div><div class="sizes">${[88,64,44].map(size=>`<div style="width:${size}px;height:${size}px" class="portrait"><img class="face" src="${profile}"><img class="frame" src="${frame}"></div>`).join('')}</div><img class="source" src="${background}"><div class="swatches"><span>🔒 Kilitli · Gerçek renk önizlemesi</span><span>✓ Sahip olunan görünüm</span></div></section>`;
  }).join('');
  const reference=uri(path.join(root,'client/assets/ui/cosmetics-shop-v1/dockyard_latch.svg'));
  await page.setContent(`<style>body{margin:0;background:#071b2a;color:#e9f0e9;font:17px Arial}header{padding:22px 28px 12px}h1{margin:0;color:#ffe1a1;font-size:26px}header p{margin:8px 0;color:#a2c0cb}main{display:flex;gap:20px;padding:12px 28px}section{width:393px;box-sizing:border-box;background:#14344c;border:2px solid #42647a;border-radius:20px;padding:14px}h2{margin:0 0 4px;font-size:22px}p{font-size:13px;color:#9dc7ce;margin:0 0 20px}.identity{position:relative;display:flex;align-items:center;gap:12px;width:361px;height:128px;background-size:100% 100%;border-radius:15px;box-shadow:inset 0 2px #ffffff25,0 4px #051624;padding:12px;box-sizing:border-box}.portrait{position:relative;flex-shrink:0;width:80px;height:80px;display:grid;place-items:center}.portrait img{position:absolute;object-fit:contain}.face{width:70%;height:70%}.frame{width:114%;height:114%;inset:-7%}.name{padding-bottom:22px;min-width:0}.name strong{font-size:25px;text-shadow:0 2px #061826}.name small{display:block;font-size:12px;white-space:nowrap;color:#b7f1dd}.score{position:absolute;right:14px;bottom:15px;font-size:16px;color:#ffe2a2}.sizes{height:120px;display:flex;gap:28px;align-items:center;justify-content:center}.source{width:100%;height:116px;border-radius:12px}.swatches{display:flex;flex-direction:column;gap:10px;margin-top:15px;font-size:13px;color:#c5d3c8}footer{margin:4px 30px;display:flex;align-items:center;gap:16px;color:#b1c8d0;font-size:14px}footer img{width:66px;height:66px}</style><header><h1>GRIDSHARD · S2 sanat karşılaştırması</h1><p>Altı ayrı SVG · Geniş pahlar · Üst-sol ışık · Şeffaf portre açıklığı · Mevcut lacivert aile</p></header><main>${cards}</main><footer><img src="${reference}"><span>Mevcut Tersane Kilidi referansı · Çerçeve 128×128, zemin 640×240 · Bu sayfa ürün veya sahiplik arayüzü değildir.</span></footer>`);
  await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
  fs.mkdirSync(path.join(root,'qa_reports'),{recursive:true});
  await page.screenshot({path:path.join(root,'qa_reports/cos05-artboard.png'),fullPage:true});
  const alpha=await page.evaluate(async frames=>{const out=[];for(const src of frames){const img=new Image();img.src=src;await img.decode();const c=document.createElement('canvas');c.width=c.height=128;c.getContext('2d').drawImage(img,0,0);out.push(c.getContext('2d').getImageData(64,64,1,1).data[3]);}return out;},rows.map(([id])=>uri(path.join(art,id+'_frame.svg'))));
  if(alpha.some(a=>a!==0))throw new Error('Portrait aperture is not transparent');
  process.stdout.write(JSON.stringify({artboard:'qa_reports/cos05-artboard.png',centerAlpha:alpha})+'\n');
 }finally{await browser.close();}
})().catch(e=>{process.stderr.write(e.stack+'\n');process.exitCode=1;});
