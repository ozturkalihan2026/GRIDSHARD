// Read-only instrumentation shared by emulation and the owned physical QA tab.
async function install(page){
  await page.evaluate(()=>{
    const a=window.recoilDensity={methods:{},peaks:{},owners:{},sounds:[],rigReads:0,frames:0,last:0,maxGap:0,active:true};
    const width=Object.getOwnPropertyDescriptor(HTMLElement.prototype,'offsetWidth');
    Object.defineProperty(HTMLElement.prototype,'offsetWidth',{...width,get(){
      if(this.classList.contains('module-device-rig'))a.rigReads++;
      return width.get.call(this);
    }});
    const peak=(name,value)=>a.peaks[name]=Math.max(a.peaks[name]||0,value);
    const sample=()=>{
      const v=a.owners.vfx,c=a.owners.canvas,m=a.owners.motion;
      if(v){peak('effects',v.effects.size);peak('strikes',v.strikes.size);peak('vfxSeen',v.seen.size);}
      if(c)for(const key of ['parts','rings','beams','shots','arcs','timers'])peak(key,c[key].length);
      if(m){peak('actions',m.actions.size);peak('motionSeen',m.seen.size);}
    };
    for(const [name,Type,method] of [['vfx',GridshardModuleVfx,'receive'],['motion',GridshardModuleMotion,'tick'],['canvas',GridshardModuleFxCanvas,'tick']]){
      const original=Type.prototype[method],s=a.methods[name]={calls:0,totalMs:0,maxMs:0,samples:[]};
      Type.prototype[method]=function(...args){a.owners[name]=this;const start=performance.now();
        try{return original.apply(this,args);}finally{const ms=performance.now()-start;s.calls++;s.totalMs+=ms;s.maxMs=Math.max(s.maxMs,ms);if(s.samples.length<4096)s.samples.push(ms);sample();}
      };
    }
    const admit=GridshardAudioDirector.prototype._admitSfxVoice;
    GridshardAudioDirector.prototype._admitSfxVoice=function(name){
      const result=admit.call(this,name);peak('routineStartsInWindow',this._routineSfxStarts.length);
      if(a.sounds.length<2048)a.sounds.push({name,admitted:result,at:Date.now()});return result;
    };
    const frame=now=>{if(!a.active)return;if(a.last)a.maxGap=Math.max(a.maxGap,now-a.last);a.last=now;a.frames++;requestAnimationFrame(frame);};
    requestAnimationFrame(frame);
  });
}

async function evidence(page){
  return page.evaluate(()=>{
    const a=recoilDensity,c=a.owners.canvas,v=a.owners.vfx,m=a.owners.motion;
    const methods=Object.fromEntries(Object.entries(a.methods).map(([key,s])=>{
      const sorted=[...s.samples].sort((a,b)=>a-b);
      return [key,{calls:s.calls,totalMs:s.totalMs,maxMs:s.maxMs,p95Ms:sorted[Math.floor(sorted.length*.95)]||0}];
    }));
    return {methods,peaks:{...a.peaks},frames:a.frames,maxGap:a.maxGap,rigReads:a.rigReads,
      soundAttempts:a.sounds.length,admittedSounds:a.sounds.filter(s=>s.admitted).length,
      candidateSoundAttempts:a.sounds.filter(s=>['module_recoil_cannon','recoil_cannon_hit'].includes(s.name)).length,
      current:{effects:v?.effects.size||0,strikes:v?.strikes.size||0,actions:m?.actions.size||0,
        coreIdleOnly:c?c.parts.every(p=>p.kind==='dot'&&p.grav===0&&p.max<=1000):true,
        canvasQueues:c?Object.fromEntries(['parts','rings','beams','shots','arcs','timers'].map(k=>[k,c[k].length])):{}},
      geometry:{cards:document.querySelectorAll('#board .module-card,#enemy-board .module-card').length,
        recoil:document.querySelectorAll('.vertical-circuit-arena [data-device="recoil_cannon"]').length,
        healthBars:document.querySelectorAll('.vertical-circuit-arena .module-health-bar,.vertical-circuit-arena .core-health-bar').length,
        canvases:document.querySelectorAll('#battle-effect-layer canvas.module-fx-canvas').length,
        imagesLoaded:[...document.querySelectorAll('.vertical-circuit-arena [data-device="recoil_cannon"] img')].every(n=>n.complete&&n.naturalWidth>0),
        bodyFits:document.documentElement.scrollWidth<=innerWidth+1},
      quality:document.body.dataset.graphics,
      scope:'Artificial 30-unit durability fixture; real server/renderer/audio admission. Host timing is diagnostic, not a hardware FPS guarantee.'};
  });
}

module.exports={install,evidence};
