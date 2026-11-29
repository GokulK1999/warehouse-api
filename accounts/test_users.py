from rest_framework.authtoken.models import Token

from accounts.models import User
from warehouse.test_api import PW, ApiBase

NEW_PW = 'another-strong-pw-1'


class UserAdminTests(ApiBase):
    def create(self, **kw):
        body = {'username': 'newbie', 'password': NEW_PW, 'role': 'technician'}
        body.update(kw)
        return self.client.post('/api/users/', body, format='json')

    def test_unauthenticated_401(self):
        self.assertEqual(self.client.get('/api/users/').status_code, 401)

    def test_non_admin_forbidden(self):
        for user in (self.auditor, self.tech):
            self.as_user(user)
            self.assertEqual(self.client.get('/api/users/').status_code, 403)
            self.assertEqual(self.create().status_code, 403)
        self.assertFalse(User.objects.filter(username='newbie').exists())

    def test_list_users_hides_password(self):
        self.as_user(self.admin)
        r = self.client.get('/api/users/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 3)
        self.assertNotIn('password', r.data[0])

    def test_create_technician_and_login(self):
        self.as_user(self.admin)
        r = self.create()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['role'], 'technician')
        self.client.credentials()
        login = self.client.post('/api/auth/login/', {'username': 'newbie', 'password': NEW_PW}, format='json')
        self.assertEqual(login.status_code, 200)

    def test_cannot_create_admin(self):
        self.as_user(self.admin)
        self.assertEqual(self.create(role='admin').status_code, 400)

    def test_rejects_weak_passwords(self):
        self.as_user(self.admin)
        for bad in ('short1', 'has space inside pass', 'x' * 129, '123456789012'):
            r = self.create(password=bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn('password', r.data)
        self.assertFalse(User.objects.filter(username='newbie').exists())

    def test_duplicate_username_case_insensitive(self):
        self.as_user(self.admin)
        self.assertEqual(self.create(username='TEC').status_code, 400)

    def test_change_role(self):
        self.as_user(self.admin)
        r = self.client.patch(f'/api/users/{self.tech.id}/', {'role': 'auditor'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.tech.refresh_from_db()
        self.assertEqual(self.tech.role, 'auditor')

    def test_invalid_role_and_empty_patch_rejected(self):
        self.as_user(self.admin)
        url = f'/api/users/{self.tech.id}/'
        self.assertEqual(self.client.patch(url, {'role': 'admin'}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {}, format='json').status_code, 400)

    def test_deactivate_cuts_access_and_reactivate_restores(self):
        self.as_user(self.tech)
        self.assertEqual(self.client.get('/api/locations/').status_code, 200)
        self.as_user(self.admin)
        url = f'/api/users/{self.tech.id}/'
        self.assertEqual(self.client.patch(url, {'is_active': False}, format='json').status_code, 200)
        self.as_user(self.tech)
        self.assertEqual(self.client.get('/api/locations/').status_code, 401)
        self.as_user(self.admin)
        self.client.patch(url, {'is_active': True}, format='json')
        self.as_user(self.tech)
        self.assertEqual(self.client.get('/api/locations/').status_code, 200)

    def test_admin_accounts_are_protected(self):
        other = User.objects.create_user('adm2', password=PW, role='admin')
        self.as_user(self.admin)
        for target in (other, self.admin):
            r = self.client.patch(f'/api/users/{target.id}/', {'is_active': False}, format='json')
            self.assertEqual(r.status_code, 403)
            target.refresh_from_db()
            self.assertTrue(target.is_active)

    def test_reset_password_revokes_tokens(self):
        self.as_user(self.tech)               # creates the technician's token
        self.as_user(self.admin)
        r = self.client.post(f'/api/users/{self.tech.id}/password/', {'password': NEW_PW}, format='json')
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Token.objects.filter(user=self.tech).exists())
        self.client.credentials()
        ok = self.client.post('/api/auth/login/', {'username': 'tec', 'password': NEW_PW}, format='json')
        old = self.client.post('/api/auth/login/', {'username': 'tec', 'password': PW}, format='json')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(old.status_code, 401)

    def test_unknown_user_404(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.patch('/api/users/9999/', {'role': 'auditor'}, format='json').status_code, 404)
        self.assertEqual(self.client.post('/api/users/9999/password/', {'password': NEW_PW}, format='json').status_code, 404)