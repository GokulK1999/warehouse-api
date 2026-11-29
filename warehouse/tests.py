from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Location, Pallet
from .services import Conflict, NotFound, ValidationFailed, load_pallet, unload_pallet

User = get_user_model()


def make_locations():
    for r in range(1, 6):
        for c in 'ABCDE':
            Location.objects.create(code=f'{c}{r}', column=c, row=r, is_transfer_point=(c == 'A' and r == 1))


class ServiceTests(TestCase):
    def setUp(self):
        make_locations()
        self.user = User.objects.create_user('tech', password='x' * 12, role='technician')

    def load(self, **kw):
        args = dict(user=self.user, pallet_number='P1', barcode='B1',
                    item_name='Bolts', quantity=5, location_code='B2')
        args.update(kw)
        return load_pallet(**args)

    def test_load_success(self):
        p = self.load()
        self.assertEqual(p.location.code, 'B2')
        self.assertIsNone(p.unloaded_at)

    def test_load_occupied_location_conflicts(self):
        self.load()
        with self.assertRaises(Conflict):
            self.load(pallet_number='P2', barcode='B2')

    def test_load_to_a1_rejected(self):
        with self.assertRaises(ValidationFailed):
            self.load(location_code='A1')

    def test_load_unknown_location(self):
        with self.assertRaises(NotFound):
            self.load(location_code='Z9')

    def test_duplicate_pallet_number_and_barcode(self):
        self.load()
        with self.assertRaises(Conflict):
            self.load(location_code='C3', barcode='B9')
        with self.assertRaises(Conflict):
            self.load(location_code='C3', pallet_number='P9')

    def test_bad_quantity(self):
        for bad in (0, -1, 1.5, '3', True, 10**7):
            with self.assertRaises(ValidationFailed):
                self.load(quantity=bad)

    def test_blank_fields(self):
        with self.assertRaises(ValidationFailed):
            self.load(pallet_number='   ')

    def test_unload_then_reload_same_pallet_number(self):
        self.load()
        unload_pallet(user=self.user, location_code='B2')
        again = self.load()  # same number, barcode and location allowed after unload
        self.assertEqual(Pallet.objects.count(), 2)
        self.assertIsNone(again.unloaded_at)

    def test_unload_empty_conflicts(self):
        with self.assertRaises(Conflict):
            unload_pallet(user=self.user, location_code='B2')

    def test_unload_a1_rejected(self):
        with self.assertRaises(ValidationFailed):
            unload_pallet(user=self.user, location_code='A1')


from django.db import IntegrityError, transaction


class DatabaseGuardTests(TestCase):
    """Bypass the service and insert directly: the database itself must refuse."""

    def setUp(self):
        make_locations()
        self.user = User.objects.create_user('tech', password='x' * 12)
        self.loc = Location.objects.get(code='B2')

    def make(self, **kw):
        args = dict(pallet_number='P1', barcode='B1', item_name='x', quantity=1,
                    location=self.loc, loaded_by=self.user)
        args.update(kw)
        return Pallet.objects.create(**args)

    def test_db_refuses_second_in_stock_pallet_in_same_location(self):
        self.make()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(pallet_number='P2', barcode='B2')

    def test_db_refuses_zero_quantity(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(quantity=0)