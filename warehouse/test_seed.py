import os
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from accounts.models import User
from warehouse.dashboard import occupancy_history
from warehouse.models import Location, Pallet, Shuttle

ENV = {
    'EVAL_ADMIN_USERNAME': 'seed_admin', 'EVAL_ADMIN_PASSWORD': 'seed-admin-pass-1',
    'EVAL_AUDITOR_USERNAME': 'seed_auditor', 'EVAL_AUDITOR_PASSWORD': 'seed-auditor-pass-1',
    'EVAL_TECHNICIAN_USERNAME': 'seed_tech', 'EVAL_TECHNICIAN_PASSWORD': 'seed-tech-pass-1',
}


def seed(env=ENV):
    with mock.patch.dict(os.environ, env):
        call_command('seed_demo', stdout=StringIO())


class SeedTests(TestCase):
    def test_creates_accounts_with_roles(self):
        seed()
        self.assertEqual(User.objects.get(username='seed_admin').role, 'admin')
        self.assertEqual(User.objects.get(username='seed_auditor').role, 'auditor')
        tech = User.objects.get(username='seed_tech')
        self.assertEqual(tech.role, 'technician')
        self.assertTrue(tech.check_password('seed-tech-pass-1'))

    def test_is_idempotent(self):
        seed()
        seed()
        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(Location.objects.count(), 25)
        self.assertEqual(Shuttle.objects.count(), 1)
        self.assertEqual(Pallet.objects.count(), 12)

    def test_keeps_non_demo_data(self):
        seed()
        admin = User.objects.get(username='seed_admin')
        Pallet.objects.create(pallet_number='REAL-1', barcode='REAL-B1', item_name='x',
                              quantity=1, location=Location.objects.get(code='D3'), loaded_by=admin)
        seed()
        self.assertTrue(Pallet.objects.filter(pallet_number='REAL-1').exists())
        self.assertEqual(Pallet.objects.count(), 13)

    def test_updates_changed_password(self):
        seed()
        seed(dict(ENV, EVAL_TECHNICIAN_PASSWORD='rotated-tech-pass-2'))
        tech = User.objects.get(username='seed_tech')
        self.assertTrue(tech.check_password('rotated-tech-pass-2'))
        self.assertFalse(tech.check_password('seed-tech-pass-1'))
        self.assertEqual(User.objects.count(), 3)

    def test_missing_env_fails_without_changes(self):
        env = {k: v for k, v in ENV.items() if k != 'EVAL_AUDITOR_PASSWORD'}
        with mock.patch.dict(os.environ, env):
            os.environ.pop('EVAL_AUDITOR_PASSWORD', None)
            with self.assertRaises(CommandError):
                call_command('seed_demo', stdout=StringIO())
        self.assertEqual(User.objects.count(), 0)

    def test_history_matches_documented_values(self):
        seed()
        self.assertEqual([p['occupied'] for p in occupancy_history()], [2, 4, 6, 7, 8, 8, 8])


class HealthTests(TestCase):
    def test_health_ok_without_login(self):
        r = self.client.get('/health/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {'status': 'ok'})