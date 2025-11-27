from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from pickup.models import Profile, PickupRequest
from datetime import date

User = get_user_model()

class AdminReportPDFTests(TestCase):
    def setUp(self):
        # create admin user
        self.username = 'adminuser'
        self.password = 'testpass123'
        self.user = User.objects.create_user(username=self.username, password=self.password, email='admin@example.com')
        # ensure profile role is admin
        Profile.objects.filter(user=self.user).update(role='admin')
        self.client = Client()
        logged_in = self.client.login(username=self.username, password=self.password)
        self.assertTrue(logged_in)

        # create a sample pickup
        citizen = User.objects.create_user(username='citizen1', password='pass123')
        PickupRequest.objects.create(citizen=citizen, address='123 Main St', waste_type='organic', date=date.today())

    def test_admin_report_pdf_returns_pdf(self):
        url = reverse('pickup:admin_report_pdf')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')
        # PDF should not be empty
        self.assertGreater(len(resp.content), 200)