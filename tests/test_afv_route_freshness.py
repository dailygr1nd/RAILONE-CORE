"""R1-AFV-001 / AFV-005: stale signed routing snapshots cannot authorize new work."""
from dataclasses import replace
from datetime import timedelta
import unittest

from railone_execution import PlanNotExecutableError
from tests import test_execution_plan_rtt as execution_fixtures
from tests import test_postgres_institutional_dispatch as dispatch_fixtures


class RouteFreshnessFalsificationTests(unittest.TestCase):
    def setUp(self):
        self.fx = execution_fixtures.ExecutionPlanAndRttTests()
        self.fx.setUp()

    def build(self, *, fast_expiry, slow_expiry=None):
        f = self.fx
        routes = [replace(f._route('FAST', latency_ms=100, cost_minor=100),
                          telemetry_expires_at=f.now + fast_expiry)]
        if slow_expiry is not None:
            routes.append(replace(f._route('SLOW', latency_ms=2000, cost_minor=400),
                                  telemetry_expires_at=f.now + slow_expiry))
        utt = f._accepted_utt()
        plan = f.planning.build_plan(utt_id=utt, candidates=routes,
                                     at=f.now + timedelta(seconds=20))
        return utt, plan

    def test_expiry_boundary_denies_rtt_without_consuming_attempt(self):
        utt, plan = self.build(fast_expiry=timedelta(seconds=30))
        with self.assertRaisesRegex(PlanNotExecutableError, 'ROUTE_TELEMETRY_NOT_CURRENT'):
            self.fx.attempts.start_next(utt_id=utt, at=self.fx.now+timedelta(seconds=30))
        self.assertEqual(self.fx.executions.require_plan_for_utt(utt), plan)

    def test_stale_top_ranked_route_does_not_block_fresh_alternative(self):
        utt, plan = self.build(fast_expiry=timedelta(seconds=30),
                               slow_expiry=timedelta(seconds=60))
        self.assertEqual(plan.ranked_routes[0].candidate.route_id, 'FAST')
        attempt = self.fx.attempts.start_next(utt_id=utt, at=self.fx.now+timedelta(seconds=30))
        self.assertEqual(attempt.route_id, 'SLOW')
        self.assertEqual(attempt.attempt_number, 1)
        self.assertEqual(attempt.utt_id, utt)

    def test_fresh_route_just_before_expiry_is_eligible(self):
        utt, _ = self.build(fast_expiry=timedelta(seconds=30))
        attempt = self.fx.attempts.start_next(utt_id=utt, at=self.fx.now+timedelta(seconds=29, microseconds=999999))
        self.assertEqual(attempt.route_id, 'FAST')

    def test_fractional_expiry_matches_signed_wire_seconds(self):
        utt, plan = self.build(fast_expiry=timedelta(seconds=30, microseconds=500000))
        with self.assertRaisesRegex(PlanNotExecutableError, 'ROUTE_TELEMETRY_NOT_CURRENT'):
            self.fx.attempts.start_next(utt_id=utt, at=self.fx.now+timedelta(seconds=30))
        self.assertEqual(self.fx.executions.require_plan_for_utt(utt), plan)

    def test_dispatch_denies_expired_route_before_endpoint_resolution(self):
        f = dispatch_fixtures.PostgresInstitutionalDispatchTests()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.provision_wrapper()
        # The signed route expires at now+300s. The preflight must reject
        # it before loading receiver/fence rows or resolving account secrets.
        calls = len(f.db._cursor.executed)
        with self.assertRaisesRegex(PermissionError, 'ROUTE_TELEMETRY_NOT_CURRENT'):
            f.dispatcher.dispatch(rtt_id=f.rtt_id, at=f.fixture.now+timedelta(minutes=5))
        f.adapter.submit.assert_not_called()
        f.endpoints.resolve.assert_not_called()
        self.assertEqual(len(f.db._cursor.executed), calls)
