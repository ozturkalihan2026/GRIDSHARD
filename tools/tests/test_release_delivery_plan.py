"""Regression checks for drift that could make the connected plan misleading."""
from copy import deepcopy
import json
import re
import unittest
from unittest.mock import Mock, patch

from tools import release_delivery_plan as plan


class ReleaseDeliveryPlanTests(unittest.TestCase):
    def setUp(self):
        self.calendar = json.loads(plan.SOURCE.read_text(encoding='utf-8'))
        self.backlog = json.loads(plan.BACKLOG.read_text(encoding='utf-8'))

    def test_scope_drift_is_rejected(self):
        self.calendar['releases'][0]['content'] = 'Different scope'
        with self.assertRaisesRegex(ValueError, 'scope differs'):
            plan.validate(self.calendar, self.backlog)

    def test_new_event_requires_a_separate_identity_window_and_release_gate(self):
        mutations = [
            (lambda r, first: r.pop('new_event'), 'distinct new event'),
            (lambda r, first: r['new_event'].update(id=first['new_event']['id']), 'distinct new event'),
            (lambda r, first: r['new_event'].update(ends_on='2028-01-01'), 'window must fit'),
            (lambda r, first: r['new_event'].update(package_id='S5-KUPON'), 'required delivery package'),
        ]
        for change, error in mutations:
            with self.subTest(error=error):
                releases = deepcopy(self.calendar)
                change(releases['releases'][4], releases['releases'][2])
                with self.assertRaisesRegex(ValueError, error):
                    plan.validate(releases, self.backlog)

    def test_free_economy_support_is_in_the_release_gate_and_production_schedule(self):
        release=next(r for r in self.calendar['releases'] if r['version']=='2.5.0')
        gate=next(t for t in self.backlog['tasks'] if t['id']=='RELEASE-02')
        self.assertIn('ECON-02',gate['depends_on'])
        self.assertIn('ECON-02',release['work_items'])
        self.assertTrue(any('ECON-02' in phase['tasks'] for phase in release['work_schedule']))
        plan.validate(self.calendar,self.backlog)

    def test_generated_status_uses_current_deployment_and_active_release(self):
        from tools.development_checklist import render,validate
        self.backlog['deployment_status'].update(server_release='9.1.4', android_code=81)
        self.backlog['active_development'].update(target_version='9.2.0', target_release_on='2027-03-15')
        output = render(self.backlog, validate(self.backlog))
        self.assertIn('Kayıtlı sunucu 9.1.4, Android code81', output)
        self.assertIn('Aktif geliştirme 9.2.0', output)
        self.assertIn('2027-03-15', output)
        self.assertNotIn('Aktif geliştirme 9.1.4', output)

    def test_same_day_final_acceptance_requires_an_explicit_expedited_decision(self):
        release = self.calendar['releases'][0]
        self.assertEqual(release['tests_start_on'], release['target_release_on'])
        self.assertEqual(release['expedited_patch']['previous_target_release_on'], '2026-11-23')
        plan.validate(self.calendar, self.backlog)
        # Both sources must be changed: removing the exception from just one
        # source is rejected as drift, removing both restores the normal rule.
        release.pop('expedited_patch')
        matching = next(r for r in self.backlog['release_plan'] if r['version'] == '2.4.0')
        matching.pop('expedited_patch')
        with patch('tools.release_calendar.json.loads', return_value=self.backlog):
            with self.assertRaisesRegex(ValueError, 'Invalid development/release sequence'):
                plan.validate(self.calendar, self.backlog)

    def test_required_audio_cannot_be_detached_from_release_gate(self):
        gate = next(t for t in self.backlog['tasks'] if t['id'] == 'RELEASE-01')
        gate['depends_on'] = [t for t in gate['depends_on'] if t not in {'AUDIO-01', 'AUDIO-02'}]
        with self.assertRaisesRegex(ValueError, 'outside release gate'):
            plan.validate(self.calendar, self.backlog)

    def test_unscheduled_audio_is_rejected(self):
        for phase in self.calendar['releases'][0]['work_schedule']:
            phase['tasks'] = [t for t in phase['tasks'] if t != 'AUDIO-02']
        with self.assertRaisesRegex(ValueError, 'Unscheduled work'):
            plan.validate(self.calendar, self.backlog)

    def test_outside_window_is_rejected(self):
        self.calendar['releases'][0]['work_schedule'][0]['starts_on'] = '2026-11-03'
        with self.assertRaisesRegex(ValueError, 'Invalid release phase'):
            plan.validate(self.calendar, self.backlog)

    def test_wrong_brief_or_backlink_is_rejected(self):
        broken = deepcopy(self.calendar)
        broken['releases'][0]['delivery_document'] = 'docs/planning/releases/2.5.0.md'
        with self.assertRaisesRegex(ValueError, 'brief paths differ'):
            plan.validate(broken, self.backlog)
        next(t for t in self.backlog['tasks'] if t['id'] == 'AUDIO-01')['planned_releases'] = []
        with self.assertRaisesRegex(ValueError, 'backlinks differ'):
            plan.validate(self.calendar, self.backlog)

    def test_optional_license_is_not_a_required_gate(self):
        optional = next(p for p in self.calendar['releases'][2]['delivery_packages'] if p['kind'] == 'optional')
        self.assertEqual(optional['tasks'], ['REWARD-05'])
        # Validation requires gate coverage for required packages, while this pilot can remain unshipped.
        plan.validate(self.calendar, self.backlog)
        optional['kind'] = 'required'
        with self.assertRaisesRegex(ValueError, 'outside release gate'):
            plan.validate(self.calendar, self.backlog)

    def test_all_generated_links_resolve_including_checklist_anchors(self):
        outputs = {plan.INDEX: plan.render_index(self.calendar['releases'], self.backlog)}
        outputs.update({plan.ROOT / r['delivery_document']: plan.render_brief(r, self.backlog)
                        for r in self.calendar['releases']})
        for origin, content in outputs.items():
            for href in re.findall(r'\]\(([^)]+)\)', content):
                path, _, anchor = href.partition('#')
                target = (origin.parent / path).resolve()
                self.assertTrue(target.exists(), (origin, href))
                if anchor:
                    self.assertIn(f'id="{anchor}"', target.read_text(encoding='utf-8'))

    def test_local_evidence_presence_cannot_change_generated_briefs(self):
        original = plan.repository_path
        def render(local_exists):
            def resolve(path):
                if path.split('/', 1)[0] in {'artifacts', 'qa_reports', 'deliverables'}:
                    return Mock(exists=lambda: local_exists)
                return original(path)
            with patch.object(plan, 'repository_path', resolve):
                return [plan.render_brief(release, self.backlog) for release in self.calendar['releases']]
        self.assertEqual(render(True), render(False))


if __name__ == '__main__':
    unittest.main()
