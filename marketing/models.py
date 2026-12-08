from django.db import models


class SocialPost(models.Model):

    PLATFORM_CHOICES = [
        ('Instagram', 'Instagram'),
        ('Facebook', 'Facebook'),
        ('Pinterest', 'Pinterest'),
    ]

    product_name = models.CharField(max_length=100)

    image = models.ImageField(upload_to='jewellery/')

    caption = models.TextField()

    platform = models.CharField(
        max_length=50,
        choices=PLATFORM_CHOICES
    )

    scheduled_time = models.DateTimeField()

    published = models.BooleanField(default=False)

    def __str__(self):
        return self.product_name