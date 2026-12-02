"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {RelayPvPClientState, RelayWebSocketConnectionManager} = require("../src/relay-client.js");

test("a rejected command leaves the battle live and stale results cannot roll it back", () => {
  const state = new RelayPvPClientState({playerId:"a", sessionId:"match"});
  const board = {session_id:"match", status:"running", tick:10};
  state.applySnapshot(board);
  assert.equal(state.applyServerEnvelope({version:2, type:"error", payload:{code:"protocol_error"}}).ok, false);
  assert.equal(state.phase, "battle");
  assert.equal(state.applySnapshot({...board, tick:11, session_id:"other"}), false);
  const finished = {...board, tick:11, status:"finished", result_delivery_pending:false};
  state.applySnapshot(finished);
  assert.equal(state.applySnapshot({...finished, result_delivery_pending:true}), false);
  assert.equal(state.snapshot, finished);
});
for (const code of [4401, 4403, 4404]) {
  test(`terminal socket close ${code} cannot reconnect or resend commands`, () => {
    const timers = [];
    const socket = {readyState:0};
    const state = new RelayPvPClientState({playerId:"a", sessionId:"match"});
    const manager = new RelayWebSocketConnectionManager({pvpState:state, createWebSocket:()=>socket,
      setTimer:(fn, ms)=>timers.push({fn,ms}), clearTimer:()=>{}});
    manager.connect("ws://test");
    manager.outgoingQueue.push("pending");
    socket.onclose({code});
    assert.equal(manager.status,"error");
    assert.equal(state.phase,"error");
    assert.equal(timers.length,0);
    assert.equal(manager.outgoingQueue.length,0);
    assert.equal(manager.socket,null);
  });
}
