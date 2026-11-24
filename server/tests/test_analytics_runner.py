import asyncio
from app.analytics_runner import ObservedPvPTickRunner
from app.game.pvp_session import PvPSessionService
from app.game.pvp_websocket import PvPWebSocketAdapter

def running():
    service=PvPSessionService();session=service.create_session('observation-match')
    for p in ('a','b'):
        service.join(session.session_id,p)
        session.engine.grant_module(p,f'{p}-core','core')
        session.engine.set_initial_active_module(p,f'{p}-core',2,1)
    service.start(session.session_id);return service,session

def test_real_first_tick_observed_once_and_sink_failure_does_not_stop_combat():
    async def scenario():
        service,session=running();calls=[]
        def observe(s):calls.append(s.engine.state.tick);raise RuntimeError('optional sink failed')
        runner=ObservedPvPTickRunner(service,PvPWebSocketAdapter(service),match_started_callback=observe)
        await runner.run_ticks(session.session_id,4)
        assert calls==[1] and session.engine.state.tick==4
    asyncio.run(scenario())

def test_first_tick_finish_observes_start_before_authoritative_completion():
    async def scenario():
        service,session=running();order=[]
        session.engine.state.players['b'].modules['b-core'].hp=0
        runner=ObservedPvPTickRunner(service,PvPWebSocketAdapter(service),
            match_started_callback=lambda s:order.append('started'),
            match_finished_callback=lambda state:order.append('committed'))
        await runner.run_single_tick(session.session_id)
        assert order==['started','committed']
        assert not runner._first_ticks
    asyncio.run(scenario())
