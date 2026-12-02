const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../src/app.js'), 'utf8');
const between = (start, end) => {
  const i = source.indexOf(start), j = source.indexOf(end, i);
  assert.ok(i >= 0 && j > i, start);
  return source.slice(i, j);
};
const loaders = [
  ['team', 'teamState', 'teamViewReads', '  async function loadTeamView()', '  function setFriendsStatus('],
  ['social', 'socialState', 'socialViewReads', '  async function loadSocialView(', '  function parseGridshardDeepLink('],
  ['events', 'eventsState', 'eventViewReads', '  async function loadEventsView()', '  async function registerEvent('],
  ['daily', 'dailyMetaState', 'dailyMetaReads', '  async function loadDailyMetaState(', '  async function rollDailyMeta('],
  ['leaderboard', 'leaderboardPayload', 'leaderboardReads', '  async function loadLeaderboard()', '  function openLeaderboard('],
];

function fixture(spec) {
  const pending = [], paints = [], startup = [], nodes = new Map();
  const get = id => {
    if (!nodes.has(id)) nodes.set(id, {textContent:'',open:true,shown:0,
      showModal() { this.open = true; this.shown++; }, setAttribute() {}});
    return nodes.get(id);
  };
  get('review-access-dialog').open = false;
  get('daily-meta-dialog').open = false;
  const request = (url, response = false) => new Promise((resolve, reject) => pending.push({url, reject,
    resolve:payload => resolve(response ? {ok:true, json:async () => payload} : payload)}));
  const context = vm.createContext({
    document:{hidden:false,getElementById:get,body:{dataset:{appScreen:spec[0]}}}, participantPlayerId:'own',
    teamState:null, socialState:null, eventsState:null, dailyMetaState:null, leaderboardPayload:null,
    requestJsonWithDeadline:url => request(url),
    fetchWithDeadline:async (url, _options, _timeout, consume) => {
      const response=await request(url, true); return consume ? consume(response) : response;
    },
    renderTeamSections() {}, setTeamActionStatus() {}, setFriendsStatus() {},
    renderTeamHub:() => paints.push('team'), renderFriendsScreen:() => paints.push('social'),
    renderEventsHub:() => paints.push('events'), renderDailyMetaCard:() => paints.push('daily-card'),
    activityView:{refresh:() => paints.push('activity')},
    renderDailyMetaDialog:() => paints.push('daily'), renderLeaderboard:() => paints.push('leaderboard'),
    loadDailyMetaState:() => paints.push('daily-load'), afterStartup:fn => startup.push(fn),
  });
  const [, state, owner, start, end] = spec;
  vm.runInContext(between('  function createViewReadOwner(', '  const teamViewReads =')
    + `const ${owner}=createViewReadOwner(()=>${state});`
    + between(start,end) + `;this.load=${start.match(/function (\w+)/)[1]};`, context);
  return {context,pending,paints,startup,get,state};
}

for (const spec of loaders) {
  test(`${spec[0]}: out-of-order reads and stale errors cannot replace the latest data/UI`, async () => {
    const f = fixture(spec);
    const old = f.context.load(), latest = f.context.load();
    const payload = {name:'latest'};
    f.pending[1].resolve(payload); assert.equal((await latest).ok, true);
    const count = f.paints.length;
    f.pending[0].resolve({name:'old'}); assert.equal((await old).stale, true);
    assert.equal(f.context[f.state], payload); assert.equal(f.paints.length, count);
    const failedOld = f.context.load(), next = f.context.load();
    f.pending[3].resolve(payload); await next;
    f.pending[2].reject(new Error('stale-error')); assert.equal((await failedOld).stale, true);
    for (const node of ['team-connection-state','event-action-status','daily-meta-dialog-status','leaderboard-status'])
      assert.notEqual(f.get(node).textContent, 'stale-error');
  });

  test(`${spec[0]}: account switch discards a pending reply before state/UI/child work`, async () => {
    const f = fixture(spec), pending = f.context.load();
    assert.match(f.pending[0].url, /own/, 'the URL captures the initiating account');
    f.context.participantPlayerId = 'other';
    f.pending[0].resolve({name:'previous-account'});
    assert.equal((await pending).stale, true);
    assert.equal(f.context[f.state], null); assert.equal(f.paints.length, 0);
    assert.equal(f.startup.length, 0);
  });

  test(`${spec[0]}: a read cannot overwrite a newer mutation's state object`, async () => {
    const f = fixture(spec), pending = f.context.load();
    const mutation = {name:'mutation'}; f.context[f.state] = mutation;
    f.pending[0].resolve({name:'before-mutation'});
    assert.equal((await pending).stale, true);
    assert.equal(f.context[f.state], mutation); assert.equal(f.paints.length, 0);
  });
}

test('closed/hidden leaderboard may refresh its cache, never its detached or invisible UI', async () => {
  const f = fixture(loaders[4]);
  const closed = f.context.load(); f.get('leaderboard-dialog').open = false;
  f.pending[0].resolve({name:'cached'}); assert.equal((await closed).ok, true);
  assert.equal(f.context.leaderboardPayload.name, 'cached'); assert.equal(f.paints.length, 0);
  const hidden = f.context.load(); f.get('leaderboard-dialog').open = true; f.context.document.hidden = true;
  f.pending[1].resolve({name:'hidden'}); await hidden; assert.equal(f.paints.length, 0);
});

test('queued daily-meta presentation cannot reopen the dialog after an account or data change', async () => {
  for (const change of ['account','state']) {
    const f = fixture(loaders[3]), pending = f.context.load({present:true});
    f.pending[0].resolve({requires_roll:true}); await pending;
    assert.equal(f.startup.length, 1);
    if (change === 'account') f.context.participantPlayerId = 'other';
    else f.context.dailyMetaState = {requires_roll:false,selected:true};
    f.startup[0](); assert.equal(f.get('daily-meta-dialog').shown, 0);
  }
});

test('a profile read started before a reward claim cannot roll back its receipt', async () => {
  const {RelayAccountDataLoader, RelayProfileClientState} = require('../src/relay-client.js');
  const requests = [];
  const profileState = new RelayProfileClientState();
  const loader = new RelayAccountDataLoader({
    playerId:'own', profileState,
    requestJson:(url, options) => new Promise(resolve => requests.push({url, options, resolve})),
  });
  const read = loader.loadProfile();
  const claim = loader.claimEngagementReward('login', 1, 'login-1');
  requests[1].resolve({player_id:'own', engagement:{flux_shards:5}});
  assert.equal((await claim).ok, true);
  requests[0].resolve({player_id:'own', engagement:{flux_shards:0}});
  assert.equal((await read).stale, true);
  assert.equal(profileState.profile.engagement.flux_shards, 5);
});

test('settings writes run in submission order and a read waits for the newest write', async () => {
  const {RelayAccountDataLoader, RelaySettingsClientState} = require('../src/relay-client.js');
  const pending = [];
  const settingsState = new RelaySettingsClientState();
  const loader = new RelayAccountDataLoader({
    playerId:'own', settingsState,
    requestJson:(_, options) => new Promise(resolve => pending.push({options, resolve})),
  });
  const first = loader.saveSettings({language:'en'});
  const second = loader.saveSettings({language:'tr'});
  const read = loader.loadSettings();
  assert.equal(pending.length, 1);
  pending[0].resolve({player_id:'own', language:'en'});
  await first;
  assert.equal(JSON.parse(pending[1].options.body).language, 'tr');
  pending[1].resolve({player_id:'own', language:'tr'});
  await second;
  assert.equal(pending.length, 3);
  assert.equal(pending[2].options, undefined);
  pending[2].resolve({player_id:'own', language:'tr'});
  assert.equal((await read).ok, true);
});

test('mailbox polling and opening share a read and a late reply cannot open another screen', async () => {
  let resolve, requests = 0, opens = 0, engineerReads = 0;
  const dialog = {open:false, showModal() { opens++; this.open = true; }};
  const context = vm.createContext({
    participantPlayerId:'own', inboxMutationVersion:0, navigationRevision:0,
    rewardInboxState:null, inboxDismissBusy:false, inboxClaimBusy:false, engineerChoicesPrimed:false,
    document:{hidden:false, getElementById:id => id === 'reward-inbox-dialog' ? dialog : null},
    requestJsonWithDeadline:() => { requests++; return new Promise(done => { resolve = done; }); },
    engineerChoices:{load:() => { engineerReads++; return new Promise(() => {}); }},
    renderRewardInbox(){}, releaseAnnouncement:{offer(){}, unavailable(){}}, maybeAutoLaunchAcceptedInvite(){},
    setRewardInboxTab(){}, preferredRewardInboxTab:() => 'reward', markInboxNoticesSeen(){},
  });
  vm.runInContext(between('  let inboxReadFlight = null;', '  // Sezon yolu hücresi'), context);
  const poll = context.loadRewardInbox({quiet:true});
  const open = context.loadRewardInbox({open:true});
  assert.equal(requests, 1);
  context.navigationRevision++;
  resolve({messages:[]});
  await Promise.all([poll, open]);
  assert.equal(opens, 0);
  assert.ok(engineerReads > 0);
  assert.ok(context.rewardInboxState);
  const visible = context.loadRewardInbox({open:true});
  resolve({messages:[]});
  await visible;
  assert.equal(opens, 1, 'the optional engineer request does not delay the mailbox');
});

test('a conversation acknowledged after a failed write stays retryable and must be visible', async () => {
  const seen = [], thread = [{sender_id:'peer', message_id:'m1'}];
  const context = vm.createContext({
    participantPlayerId:'own', navigationRevision:0, activeFriendsTab:'messages',
    activeDirectMessagePeerId:'peer', directMessageLoadSequence:0, directMessagesCache:[],
    directMessageLoadedPeerId:null, directMessageSeenMarks:new Map(), directMessageSeenPending:new Set(),
    document:{hidden:false, body:{dataset:{appScreen:'friends'}}},
    socialState:{}, renderDirectMessageThread(){}, renderFriendsScreen(){}, setFriendsStatus(){},
    loadSocialView(){}, directMessageConversations:() => [], socialRequestId:() => 'request-id',
    requestJsonWithDeadline:async (url, options) => {
      if (!options?.method) return {messages:thread};
      seen.push(url);
      if (seen.length === 1) throw new Error('offline');
      return {};
    },
  });
  vm.runInContext(between('  async function loadDirectMessageThread()', '  async function sendDirectMessage('), context);
  const closed = context.loadDirectMessageThread();
  context.navigationRevision++;
  context.document.body.dataset.appScreen = 'menu';
  await closed;
  assert.equal(seen.length, 0);
  context.document.body.dataset.appScreen = 'friends';
  await context.loadDirectMessageThread();
  assert.equal(context.directMessageSeenMarks.has('peer'), false);
  await context.loadDirectMessageThread();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(seen.length, 2);
  assert.equal(context.directMessageSeenMarks.get('peer'), 'm1');
});
