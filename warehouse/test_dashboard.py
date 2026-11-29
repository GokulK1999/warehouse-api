from datetime import timedelta

from django.utils import timezone

from .models import Location, Pallet
from .test_api import ApiBase


class DashboardTests(ApiBase):
    def pallet(self, code, n, **kw):
        args = dict(pallet_number=f'P{n}', barcode=f'B{n}', item_name='x', quantity=1,
                    location=Location.objects.get(code=code), loaded_by=self.tech)
        args.update(kw)
        return Pallet.objects.create(**args)

    def test_only_auditor_and_admin(self):
        self.as_user(self.auditor)
        self.assertEqual(self.client.get('/api/dashboard/').status_code, 200)
        self.as_user(self.admin)
        self.assertEqual(self.client.get('/api/dashboard/').status_code, 200)
        self.as_user(self.tech)
        self.assertEqual(self.client.get('/api/dashboard/').status_code, 403)

    def test_counts(self):
        self.pallet('B2', 1)
        self.pallet('C3', 2)
        self.as_user(self.auditor)
        d = self.client.get('/api/dashboard/').data
        self.assertEqual((d['total_storage'], d['occupied'], d['free']), (24, 2, 22))
        self.assertEqual(d['utilisation_percent'], 8.3)
        self.assertEqual(len(d['in_stock_pallets']), 2)

    def test_history_shape_and_today_matches_current(self):
        self.pallet('B2', 1)
        self.as_user(self.auditor)
        h = self.client.get('/api/dashboard/').data['history']
        self.assertEqual(len(h), 7)
        dates = [p['date'] for p in h]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(dates[-1], timezone.localdate().isoformat())
        self.assertEqual(h[-1]['occupied'], 1)
        self.assertTrue(all(p['occupied'] + p['free'] == 24 for p in h))

    def test_history_reflects_backdated_pallet(self):
        now = timezone.now()
        self.pallet('B2', 1, loaded_at=now - timedelta(days=3),
                    unloaded_at=now - timedelta(days=1), unloaded_by=self.tech)
        self.as_user(self.auditor)
        h = self.client.get('/api/dashboard/').data['history']
        self.assertEqual([p['occupied'] for p in h], [0, 0, 0, 1, 1, 0, 0])

    def test_recently_unloaded_listed_separately(self):
        self.pallet('B2', 1, unloaded_at=timezone.now(), unloaded_by=self.tech)
        self.as_user(self.auditor)
        d = self.client.get('/api/dashboard/').data
        self.assertEqual(len(d['in_stock_pallets']), 0)
        self.assertEqual(len(d['recently_unloaded']), 1)