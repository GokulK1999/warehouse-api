import os
from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from rest_framework.authtoken.models import Token

from accounts.models import User
from warehouse.models import Location, Pallet, Shuttle

ACCOUNTS = [('ADMIN', 'admin'), ('AUDITOR', 'auditor'), ('TECHNICIAN', 'technician')]

# (pallet number, item, quantity, location, loaded N days ago, unloaded N days ago or None)
DEMO_PALLETS = [
    ('DEMO-001', 'Steel bolts M8', 500, 'B1', 6, None),
    ('DEMO-002', 'Copper wire spool', 40, 'C1', 6, 3),
    ('DEMO-003', 'Hydraulic hoses', 120, 'D1', 5, None),
    ('DEMO-004', 'Packaging film', 75, 'E1', 5, 2),
    ('DEMO-005', 'LED panels', 200, 'A2', 4, None),
    ('DEMO-006', 'Bearings 6204', 1000, 'B2', 4, 1),
    ('DEMO-007', 'Brake pads', 300, 'C2', 3, None),
    ('DEMO-008', 'Safety gloves', 600, 'D2', 3, 1),
    ('DEMO-009', 'Cable ties', 2500, 'E2', 2, None),
    ('DEMO-010', 'Paint cans', 90, 'A3', 2, None),
    ('DEMO-011', 'Air filters', 150, 'B3', 1, None),
    ('DEMO-012', 'Gaskets', 800, 'C3', 1, None),
]
LOAD_HOUR, UNLOAD_HOUR = 9, 15


class Command(BaseCommand):
    help = 'Create or update demo accounts, locations, shuttle and sample history. Safe to re-run.'

    def handle(self, *args, **options):
        creds = self._read_credentials()
        with transaction.atomic():
            users = self._seed_users(creds)
            self._seed_locations()
            self._seed_shuttle()
            self._seed_pallets(users['technician'])
        self.stdout.write(self.style.SUCCESS('Demo data ready.'))

    def _read_credentials(self):
        creds, missing = [], []
        for prefix, role in ACCOUNTS:
            username = os.environ.get(f'EVAL_{prefix}_USERNAME', '').strip()
            password = os.environ.get(f'EVAL_{prefix}_PASSWORD', '')
            if not username:
                missing.append(f'EVAL_{prefix}_USERNAME')
            if not password:
                missing.append(f'EVAL_{prefix}_PASSWORD')
            creds.append((username, password, role))
        if missing:
            raise CommandError('Missing environment variables: ' + ', '.join(missing))
        names = [c[0].lower() for c in creds]
        if len(set(names)) != 3:
            raise CommandError('The three demo usernames must be different.')
        return creds

    def _seed_users(self, creds):
        users = {}
        for username, password, role in creds:
            user, created = User.objects.get_or_create(username=username, defaults={'role': role})
            user.role = role
            user.is_active = True
            user.is_staff = user.is_superuser = (role == 'admin')
            if created or not user.check_password(password):
                user.set_password(password)
                Token.objects.filter(user=user).delete()   # old sessions die on a password change
            user.save()
            users[role] = user
            self.stdout.write(f'{"Created" if created else "Updated"} {role} account "{username}"')
        return users

    def _seed_locations(self):
        for row in range(1, 6):
            for col in 'ABCDE':
                Location.objects.get_or_create(
                    code=f'{col}{row}',
                    defaults={'column': col, 'row': row,
                              'is_transfer_point': col == 'A' and row == 1})

    def _seed_shuttle(self):
        Shuttle.objects.get_or_create(
            identifier='SHUTTLE-01', defaults={'status': 'idle', 'battery_percent': 87})

    def _seed_pallets(self, technician):
        today = timezone.localdate()
        tz = timezone.get_current_timezone()

        def at(days_ago, hour):
            return timezone.make_aware(
                datetime.combine(today - timedelta(days=days_ago), time(hour)), tz)

        created = 0
        for index, (number, item, qty, code, loaded_ago, unloaded_ago) in enumerate(DEMO_PALLETS, 1):
            if Pallet.objects.filter(pallet_number=number).exists():
                continue   # already seeded: leave it alone
            location = Location.objects.get(code=code)
            in_stock = unloaded_ago is None
            if in_stock and Pallet.objects.filter(location=location, unloaded_at__isnull=True).exists():
                self.stdout.write(self.style.WARNING(f'Skipped {number}: {code} is occupied.'))
                continue
            Pallet.objects.create(
                pallet_number=number, barcode=f'890100{index:06d}', item_name=item,
                quantity=qty, location=location,
                loaded_at=at(loaded_ago, LOAD_HOUR), loaded_by=technician,
                unloaded_at=None if in_stock else at(unloaded_ago, UNLOAD_HOUR),
                unloaded_by=None if in_stock else technician)
            created += 1
        self.stdout.write(f'Demo pallets created: {created}')