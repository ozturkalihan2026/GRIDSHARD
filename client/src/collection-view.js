(function (root) {
  'use strict';
  const fields = {
    avatar_frame_id:['unlockedAvatarFrameIds','selected_avatar_frame_id'],
    profile_background_id:['unlockedProfileBackgroundIds','selected_profile_background_id'],
    team_emblem_id:['emblem_id'], team_frame_id:['frame_id'], team_name_color_id:['name_color_id'],
  };
  const labels = {
    season_road:['Sezon yolu','Season road'], season_leaderboard:['Sezon sıralaması','Season standings'],
    weekly_tournament:['Haftalık turnuva','Weekly tournament'], team_tournament:['Takım turnuvası','Team tournament'],
    shop:['Oyun parasıyla mağaza','Shop with game currency'],
  };
  function itemState(item, {cosmetics={},team={},language='tr'}={}) {
    const en=language==='en', at=en?1:0, tr=(a,b)=>en?b:a;
    const keys=fields[item.field];
    const player=keys?.length===2;
    const owned=!!keys && (player ? (cosmetics[keys[0]]||[]).includes(item.id)
      : !!team.team_id && (team.appearance_unlocked?.[keys[0]]||[]).includes(item.id));
    const equipped=owned && (player ? cosmetics[keys[1]]===item.id : team.appearance?.[keys[0]]===item.id);
    // Only server-published/retired provenance is an archive. An inert S2 plan
    // must never become a promised launch date, entitlement or equip operation.
    const history=(item.releases||[]).filter(r=>['published','retired'].includes(r.status));
    const sources=[...new Set(history.map(r=>labels[r.source]?.[at]).filter(Boolean))];
    const source=sources.join(' · ') || (item.inventoryPool==='shop' ? labels.shop[at]
      : item.field?.startsWith('team_') ? labels.team_tournament[at] : tr('Sezon ve etkinlik ödülü','Season and event reward'));
    return {
      id:item.id, name:en?item.nameEn:item.nameTr, owned,equipped,source,
      state:equipped?tr('Kuşanıldı','Equipped'):owned?tr('Kazanıldı · kozmetik ekranından kuşan','Owned · equip from cosmetics')
        :history.length?tr('Kilitli · bu ödül henüz kazanılmadı','Locked · this reward has not been earned')
          :tr('Kilitli · yeni dönem kaynağı henüz açılmadı','Locked · the next reward source has not opened'),
      track:item.field?.startsWith('team_')?tr('Takım katkısı · ücretsiz','Team contribution · free')
        :history.some(r=>r.source==='season_leaderboard')?tr('Sıralama prestiji · ücretsiz','Rank prestige · free')
          :tr('Ücretsiz edinim','Free acquisition'),
      archive:history.map(r=>`${labels[r.source]?.[at]||r.source} · ${r.periodId}`),
    };
  }
  const api={itemState}; root.GridshardCollectionView=api;
  if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
