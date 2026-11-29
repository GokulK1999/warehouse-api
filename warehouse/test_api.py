from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from .models import Pallet, Shuttle
from .tests import make_locations

PW = 'test-password-123'
PAYLOAD = {'pallet_number': 'P1', 'barcode': 'B1', 'item_name': 'Bolts',
           'quantity': 5, 'location': 'B2'}


class ApiBase(APITestCase):
    def setUp(self):
        make_locations()
        Shuttle.objects.create(identifier='SH-01', status='idle', battery_percent=80)
        self.admin = User.objects.create_user('adm', password=PW, role='admin')
        self.auditor = User.objects.create_user('aud', password=PW, role='auditor')
        self.tech = User.objects.create_user('tec', password=PW, role='technician')

    def as_user(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')


class AuthTests(ApiBase):
    def test_requires_login(self):
        self.assertEqual(self.client.get('/api/locations/').status_code, 401)

    def test_login_ok(self):
        r = self.client.post('/api/auth/login/', {'username': 'tec', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['user']['role'], 'technician')
        self.assertTrue(r.data['token'])

    def test_login_bad_password(self):
        r = self.client.post('/api/auth/login/', {'username': 'tec', 'password': 'nope'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_login_inactive_user(self):
        self.tech.is_active = False
        self.tech.save()
        r = self.client.post('/api/auth/login/', {'username': 'tec', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_logout_invalidates_token(self):
        self.as_user(self.tech)
        self.assertEqual(self.client.post('/api/auth/logout/').status_code, 204)
        self.assertEqual(self.client.get('/api/locations/').status_code, 401)

    def test_deactivated_user_token_rejected(self):
        self.as_user(self.tech)
        self.assertEqual(self.client.get('/api/locations/').status_code, 200)
        self.tech.is_active = False
        self.tech.save()
        self.assertEqual(self.client.get('/api/locations/').status_code, 401)


class WarehouseApiTests(ApiBase):
    def test_map_shape(self):
        self.as_user(self.auditor)
        r = self.client.get('/api/locations/')
        self.assertEqual(len(r.data), 25)
        a1 = [c for c in r.data if c['code'] == 'A1'][0]
        self.assertEqual(a1['state'], 'transfer')
        self.assertEqual(len([c for c in r.data if c['state'] == 'free']), 24)

    def test_all_roles_view_map_and_shuttle(self):
        for user in (self.admin, self.auditor, self.tech):
            self.as_user(user)
            self.assertEqual(self.client.get('/api/locations/').status_code, 200)
            r = self.client.get('/api/shuttle/')
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.data['battery_percent'], 80)

    def test_auditor_cannot_load_or_unload(self):
        self.as_user(self.auditor)
        self.assertEqual(self.client.post('/api/pallets/load/', PAYLOAD, format='json').status_code, 403)
        self.assertEqual(self.client.post('/api/locations/B2/unload/').status_code, 403)
        self.assertEqual(Pallet.objects.count(), 0)

    def test_technician_load_unload_flow(self):
        self.as_user(self.tech)
        r = self.client.post('/api/pallets/load/', PAYLOAD, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['location'], 'B2')

        cells = {c['code']: c for c in self.client.get('/api/locations/').data}
        self.assertEqual(cells['B2']['state'], 'occupied')
        self.assertEqual(cells['B2']['pallet']['pallet_number'], 'P1')

        again = self.client.post('/api/pallets/load/', dict(PAYLOAD, pallet_number='P2', barcode='B2'), format='json')
        self.assertEqual(again.status_code, 409)

        self.assertEqual(self.client.post('/api/locations/B2/unload/').status_code, 200)
        cells = {c['code']: c for c in self.client.get('/api/locations/').data}
        self.assertEqual(cells['B2']['state'], 'free')

    def test_admin_can_load(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.post('/api/pallets/load/', PAYLOAD, format='json').status_code, 201)

    def test_load_validation_400(self):
        self.as_user(self.tech)
        r = self.client.post('/api/pallets/load/', dict(PAYLOAD, quantity=0), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data['field'], 'quantity')
        r = self.client.post('/api/pallets/load/', dict(PAYLOAD, location='A1'), format='json')
        self.assertEqual(r.status_code, 400)

    def test_unload_empty_409(self):
        self.as_user(self.tech)
        self.assertEqual(self.client.post('/api/locations/C3/unload/').status_code, 409)