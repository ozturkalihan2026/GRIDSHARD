"""Acceptance evidence must not conceal cap/leak failures or open a release."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
import pytest
from tools.report_recoil_density import OUTPUT, ROOT, WEBKIT_MOTION, validate, validate_case, validate_motion

pytestmark = pytest.mark.usefixtures('archived_recoil_density_sources')


class RecoilDensityReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads(OUTPUT.read_text(encoding='utf-8'))

    def test_recorded_matrix_matches_archived_sources(self):
        validate(self.report)

    def test_human_sound_approval_does_not_approve_balance_or_native_package(self):
        for flag in ('release_accepted','human_balance_accepted','packaged_native_accepted'):
            changed=deepcopy(self.report);changed[flag]=True
            with self.assertRaises(ValueError):validate(changed)

    def test_excess_voice_budget_cannot_be_hidden_by_a_fast_frame_time(self):
        changed=deepcopy(self.report['browser']['desktop-chromium']['density'])
        changed['busy']['peaks']['routineStartsInWindow']=4
        with self.assertRaisesRegex(ValueError,'cap exceeded'):validate_case(changed)

    def test_real_attack_leftovers_are_not_accepted_as_core_idle_motes(self):
        changed=deepcopy(self.report['browser']['desktop-chromium']['density'])
        changed['cleared']['current']['canvasQueues']['shots']=1
        with self.assertRaisesRegex(ValueError,'queues remained'):validate_case(changed)

    def test_moving_pedestal_cannot_count_as_successful_recoil(self):
        changed=deepcopy(self.report['physical_motion'])
        changed['samples'][0]['pedestal']='2px'
        with self.assertRaisesRegex(ValueError,'pedestal moved'):validate_motion(changed)

    def test_old_human_review_is_not_relabelled_as_a_new_presentation_review(self):
        changed=deepcopy(self.report)
        changed['human_acceptance']['render_source_hashes']['client/src/module-device-art.js']='old'
        with self.assertRaisesRegex(ValueError,'earlier presentation'):validate(changed)

    def test_historical_confirmation_cannot_be_claimed_for_new_music_sources(self):
        changed=deepcopy(self.report)
        changed['human_acceptance_current_source_match']=not changed['human_acceptance_current_source_match']
        with self.assertRaisesRegex(ValueError,'Historical approval'):validate(changed)

    def report_with_failed_webkit_motion(self):
        report = deepcopy(self.report)
        evidence = WEBKIT_MOTION.relative_to(ROOT).as_posix()
        motion = json.loads(WEBKIT_MOTION.read_text(encoding='utf-8'))['motion']
        report['browser_motion_accepted'] = False
        report['browser']['iphone-safari-emulated'].update(
            motion_status='failed', motion=deepcopy(motion), failed_motion_evidence=evidence,
        )
        failure = patch('tools.report_recoil_density.current_failed_motion', return_value=(evidence, motion))
        self.addCleanup(failure.stop)
        failure.start()
        return report

    def test_failed_webkit_gate_cannot_be_marked_accepted(self):
        changed=self.report_with_failed_webkit_motion()
        changed['browser_motion_accepted']=True
        with self.assertRaisesRegex(ValueError,'cannot be marked accepted'):validate(changed)

    def test_failed_capture_cannot_be_replaced_by_historical_success(self):
        changed=self.report_with_failed_webkit_motion()
        changed['browser']['iphone-safari-emulated']['motion']=deepcopy(changed['physical_motion'])
        with self.assertRaisesRegex(ValueError,'replaced or concealed'):validate(changed)

    def test_known_failure_cannot_be_relabelled_as_passing(self):
        changed=self.report_with_failed_webkit_motion()
        changed['browser_motion_accepted']=True
        row=changed['browser']['iphone-safari-emulated']
        row.update(motion_status='passed',motion=deepcopy(changed['physical_motion']))
        with self.assertRaisesRegex(ValueError,'relabelled'):validate(changed)


if __name__=='__main__':unittest.main()
