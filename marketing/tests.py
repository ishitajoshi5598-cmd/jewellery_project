import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import SocialPost

TEMP_MEDIA = tempfile.mkdtemp()


def make_image():
    buf = io.BytesIO()
    Image.new('RGB', (10, 10), 'gold').save(buf, 'PNG')
    return SimpleUploadedFile('ring.png', buf.getvalue(), content_type='image/png')


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DashboardTests(TestCase):

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def test_dashboard_loads(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No posts yet.')

    def test_create_post(self):
        response = self.client.post(reverse('dashboard'), {
            'product_name': 'Gold Ring',
            'image': make_image(),
            'caption': 'Shiny new ring',
            'platform': 'Instagram',
            'scheduled_time': '2026-12-10T10:00',
        })
        self.assertRedirects(response, reverse('dashboard'))
        self.assertEqual(SocialPost.objects.count(), 1)
        page = self.client.get(reverse('dashboard'))
        self.assertContains(page, 'Gold Ring')
