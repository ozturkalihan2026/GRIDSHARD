const {test,expect,devices}=require('@playwright/test');
const {createAuthenticatedClient,api}=require('./helpers');
const {waitForParticipantReady}=require('./ui-helpers');
const fs=require('node:fs'),path=require('node:path'),{createHash}=require('node:crypto');

// Two automated clients of the real protocol. This is integration evidence,
// never a human balance judgement or an admission to the production roster.
test('recoil self-wear and normal counterfire agree on both PvP clients after reconnect',async({browser,baseURL},info)=>{
  test.skip(process.env.GRIDSHARD_E2E_RECOIL_CANNON!=='1','Owned future-card loopback fixture only');
  test.setTimeout(150000);
  const options=info.project.name.includes('android')?devices['Pixel 7']:{};
  const suffix=Date.now()+'-'+Math.random().toString(16).slice(2,8);
  const clients=[];
  try{
    for(const side of ['a','b']){
      const client=await createAuthenticatedClient(browser,baseURL,`recoil-pvp-${side}-${suffix}`,options);clients.push(client);
      await waitForParticipantReady(client.page,60000);
      await client.context.route('**/src/canon-data.js',async route=>{
        const [original,card]=await Promise.all([route.fetch(),client.page.request.get('/__e2e/recoil/catalog',{
          headers:{'x-gridshard-e2e':'recoil-local-only'}})]);
        expect(card.ok()).toBe(true);
        await route.fulfill({response:original,body:(await original.text())+
          '\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'+JSON.stringify(await card.json())+']);\n'});
      });
      const prepared=await client.page.request.post(`/__e2e/recoil/${client.playerId}/prepare`,{
        headers:{'x-gridshard-e2e':'recoil-local-only'}});
      expect(prepared.ok()).toBe(true);
      await client.page.reload();await waitForParticipantReady(client.page,60000);
      await client.page.evaluate(()=>{
        window.__recoilPvp={events:[],reconnects:0,final:null};
        const apply=RelayPvPClientState.prototype.applyServerEnvelope;
        RelayPvPClientState.prototype.applyServerEnvelope=function(message){
          const result=apply.call(this,message),audit=window.__recoilPvp;
          if(message.type==='reconnect_state')audit.reconnects++;
          if(this.resultDeliveryReady&&this.finalResult){
            const r=this.finalResult;audit.final={winner:r.winner_player_id,loser:r.loser_player_id,reason:r.finish_reason};
          }
          for(const event of result.events||[])audit.events.push(event);
          if(message.type==='match_finished')audit.final={winner:message.payload.winner_player_id,
            loser:message.payload.loser_player_id,reason:message.payload.finish_reason};
          return result;
        };
      });
    }
    const [a,b]=clients;
    await api(a,'POST',`/social/${a.playerId}/requests`,{player_id:a.playerId,target_player_id:b.playerId,request_id:`friend:${suffix}`});
    await api(b,'POST',`/social/${b.playerId}/requests/accept`,{player_id:b.playerId,requester_id:a.playerId,request_id:`accept:${suffix}`});
    const invited=await api(a,'POST',`/social/${a.playerId}/battle-invites`,{player_id:a.playerId,opponent_id:b.playerId,request_id:`invite:${suffix}`});
    const invite=invited.battle_invites.find(r=>r.opponent_id===b.playerId&&r.status==='pending');expect(invite).toBeTruthy();
    const accepted=await api(b,'POST',`/social/${b.playerId}/battle-invites/${invite.invite_id}/accept`,{player_id:b.playerId,request_id:`battle:${suffix}`});
    expect(accepted.battle.match_type).toBe('friend_battle');expect(accepted.battle.ranked_eligible).toBe(false);
    expect(await Promise.all(clients.map(c=>c.page.evaluate(async battle=>Boolean((await __GRIDSHARD_TEST_API.launchSocialBattle(battle)).ok),accepted.battle)))).toEqual([true,true]);
    for(const c of clients){
      await expect(c.page.locator('body')).toHaveAttribute('data-online-status','battle');
      await expect(c.page.locator('#battle-start-countdown')).toBeHidden({timeout:10000});
    }
    await expect.poll(()=>a.page.evaluate(()=>__GRIDSHARD_TEST_API.deployModule('recoil_cannon')),{timeout:15000}).toBe(true);
    for(const c of clients)await expect.poll(()=>c.page.evaluate(()=>__recoilPvp.events.filter(e=>e.type==='module_recoil').length),{timeout:12000}).toBeGreaterThan(0);
    const cannonId=await a.page.evaluate(()=>__recoilPvp.events.find(e=>e.type==='module_recoil').data.module_id);
    const before=await a.page.evaluate(()=>({time:__GRIDSHARD_TEST_API.getOnlineBattleState().elapsedMs,reconnects:__recoilPvp.reconnects}));
    await a.page.evaluate(()=>__GRIDSHARD_TEST_API.dropOnlineConnection());
    await expect.poll(()=>a.page.evaluate(()=>__recoilPvp.reconnects),{timeout:15000}).toBeGreaterThan(before.reconnects);
    await expect.poll(()=>a.page.evaluate(()=>__GRIDSHARD_TEST_API.getOnlineBattleState().elapsedMs)).toBeGreaterThan(before.time);
    await expect(a.page.locator('#battle-start-countdown')).toBeHidden();
    // Legal starter counterplay, without changing HP, AI, targets or time.
    for(let i=0;i<3;i++)await expect.poll(()=>b.page.evaluate(()=>__GRIDSHARD_TEST_API.deployModule('laser')),{timeout:15000}).toBe(true);
    for(const c of clients)await expect.poll(()=>c.page.evaluate(id=>__recoilPvp.events.some(e=>e.type==='module_destroyed'&&e.data.module_id===id),cannonId),{timeout:45000}).toBe(true);
    await a.page.waitForTimeout(3500);
    const observed=await Promise.all(clients.map(c=>c.page.evaluate(()=>__recoilPvp)));
    const wears=observed.map(o=>o.events.filter(e=>e.type==='module_recoil'));
    expect(wears[0].length).toBeGreaterThan(0);expect(wears[0]).toEqual(wears[1]);
    for(const o of observed){
      expect(new Set(o.events.map(e=>e.cursor)).size).toBe(o.events.length);
      const death=o.events.find(e=>e.type==='module_destroyed'&&e.data.module_id===cannonId);
      for(const wear of o.events.filter(e=>e.type==='module_recoil')){
        expect(wear.cursor).toBeLessThan(death.cursor);
        // Self-wear leaves one HP; enemy fire can make the next fee partial.
        const fee=Math.min(16,Math.max(0,wear.data.hp_before-1));
        expect(wear.data.requested_hp).toBe(16);expect(wear.data.hp_loss).toBe(fee);
        expect(wear.data.hp_before-wear.data.hp_after).toBe(fee);
        expect(wear.data.hp_after).toBeGreaterThanOrEqual(1);
        expect(wear.data.counts_as_enemy_damage).toBe(false);
      }
    }
    await a.page.locator('#battle-forfeit-button').evaluate(button=>button.click());
    for(const c of clients){
      await expect(c.page.locator('.post-match-panel')).toBeVisible({timeout:15000});
      expect(c.pageErrors).toEqual([]);
    }
    const finals=await Promise.all(clients.map(c=>c.page.evaluate(()=>__recoilPvp.final)));
    expect(finals[0]).toEqual(finals[1]);expect(finals[0]).toEqual({winner:b.playerId,loser:a.playerId,reason:'player_forfeit'});
    const root=path.resolve(__dirname,'..');
    const proof={origin:'automated_pvp',human_balance_accepted:false,project:info.project.name,
      source_sha256:Object.fromEntries(['client/src/app.js','client/src/module-device-art.js','client/src/gridshard-audio.js',
        'server/app/main.py','server/app/game/recoil_cannon.py','e2e/recoil-cannon-pvp.spec.js'].map(p=>[p,
          createHash('sha256').update(fs.readFileSync(path.join(root,p),'utf8').replace(/\r\n/g,'\n')).digest('hex')])),
      observations:observed.map(o=>({reconnects:o.reconnects,events:o.events.filter(e=>['module_recoil','module_destroyed'].includes(e.type))})),finals};
    fs.mkdirSync(path.join(root,'qa_reports'),{recursive:true});
    fs.writeFileSync(path.join(root,`qa_reports/recoil-pvp-${info.project.name}.json`),JSON.stringify(proof,null,2)+'\n');
    await info.attach('automated-two-client-recoil',{body:JSON.stringify(proof),contentType:'application/json'});
  }finally{await Promise.all(clients.map(c=>c.context.close()));}
});
