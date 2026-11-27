"""Finite daily schedule, server-owned runs and durable first-success receipts."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from . import challenge_rules as rule
from .game.engine import TICK_MS
from .liveops_control import paused
from .reward_delivery import apply_fixed_contents

class ChallengeError(ValueError):
    def __init__(self, status, text):
        super().__init__(text)
        self.status = status


def _commit(profile, state, persist, reward=None):
    """Caller holds the player unit of work. Keep local storage failures atomic too."""
    previous = profile.daily_challenge_state
    balance = profile.circuit_credits, profile.flux_shards
    try:
        profile.daily_challenge_state = state
        if reward:
            apply_fixed_contents(profile, reward)
        persist()
    except Exception:
        profile.daily_challenge_state = previous
        profile.circuit_credits, profile.flux_shards = balance
        raise


def _view_run(run, moment):
    view = deepcopy(run)
    if view['status'] == 'active' and moment >= datetime.fromisoformat(view['expires_at']):
        view['status'] = 'expired'
    return view


def view(profile, *, now):
    moment = now.astimezone(timezone.utc)
    state = profile.daily_challenge_state
    run = state.get('run')
    problem = rule.WEEK.get(moment.date())
    return {'available': problem is not None and not paused('daily_challenge'),
            'problem': _public_problem(problem) if problem else None,
            'server_now': moment.isoformat(),
            'run': _view_run(run, moment) if run else None,
            'journal': deepcopy(list(state.get('journal', {}).values()))}


def _public_problem(problem):
    return {'problem_id': problem.id, 'title_tr': problem.title_tr, 'title_en': problem.title_en,
            'objective_tr': problem.objective_tr, 'objective_en': problem.objective_en,
            'duration_ms': rule.TIME_LIMIT_MS, 'reward': dict(rule.FIRST_REWARD),
            **({'shield_scene': rule.shield_window_scene()} if problem.id == rule.PROBLEM_ID else {})}


def start(profile, *, now, persist):
    moment = now.astimezone(timezone.utc)
    state = deepcopy(profile.daily_challenge_state)
    previous = state.get('run')
    if previous and _view_run(previous, moment)['status'] == 'active':
        return {**deepcopy(previous), 'server_now': moment.isoformat()}
    if paused('daily_challenge'):
        raise ChallengeError(409, 'Yeni deney oturumları geçici olarak kapalı.')
    problem = rule.WEEK.get(moment.date())
    if problem is None:
        raise ChallengeError(404, 'Bugün için yayınlanmış deney bulunamadı.')

    run = {**_public_problem(problem), 'id': uuid4().hex, 'day': moment.date().isoformat(),
           'rule_revision': rule.RULE_REVISION, 'seed': problem.seed,
           'deck': list(problem.deck),
           'started_at': moment.isoformat(), 'expires_at': (moment + timedelta(milliseconds=rule.TIME_LIMIT_MS)).isoformat(),
           'status': 'active'}
    state['run'] = run
    _commit(profile, state, persist)
    return {**deepcopy(run), 'server_now': moment.isoformat()}


def _load_run(profile, run_id):
    state = deepcopy(profile.daily_challenge_state)
    run = state.get('run')
    if not run or run['id'] != run_id:
        raise ChallengeError(404, 'Bu hesaba ait deney oturumu bulunamadı.')
    return state, run


def resolve(profile, run_id, opening_card, *, now, persist):
    moment = now.astimezone(timezone.utc)
    state, run = _load_run(profile, run_id)
    if run['status'] in {'solved', 'failed'} and run.get('opening_card') == opening_card:
        return {**deepcopy(run), 'replayed': True}
    if _view_run(run, moment)['status'] != 'active':
        raise ChallengeError(409, 'Deney oturumu kapandı.')
    if opening_card not in run['deck']:
        raise ChallengeError(422, 'Kart bu deney destesine ait değil.')
    problem = rule.BY_ID.get(run['problem_id'])
    if problem is None or (run['rule_revision'], run['seed']) != (rule.RULE_REVISION, problem.seed):
        raise ChallengeError(409, 'Oturumun sabit kural sürümü hazır değil.')

    elapsed_ms = int((moment - datetime.fromisoformat(run['started_at'])).total_seconds() * 1000)
    tick_ms = max(0, elapsed_ms // TICK_MS * TICK_MS)
    result = rule.play(problem, opening_card, deploy_at_ms=tick_ms)
    run.update(status='solved' if result['solved'] else 'failed', opening_card=opening_card, result=result)
    reward = None
    if result['solved']:
        identity = f"{run['day']}:{run['problem_id']}"
        journal = state.setdefault('journal', {})
        entry = journal.get(identity)
        if entry is None:
            reward = dict(run['reward'])
            receipt = {'id': f'daily-challenge:{identity}', 'run_id': run['id'], 'contents': reward}
            entry = {'day': run['day'], 'problem_id': run['problem_id'], 'first_solved_at': moment.isoformat(),
                     'best_ms': result['at_ms'], 'receipt': receipt}
            journal[identity] = entry
        entry['best_ms'] = min(entry['best_ms'], result['at_ms'])
        run.update(receipt=entry['receipt'], first_success=reward is not None)
    _commit(profile, state, persist, reward)
    return deepcopy(run)


def cancel(profile, run_id, *, now, persist):
    state, run = _load_run(profile, run_id)
    view = _view_run(run, now.astimezone(timezone.utc))
    if view['status'] == 'active':
        run['status'] = 'cancelled'
        _commit(profile, state, persist)
        view['status'] = 'cancelled'
    return view
