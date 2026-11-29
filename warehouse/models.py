from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Location(models.Model):
    code = models.CharField(max_length=2, unique=True)  # e.g. "B2"
    column = models.CharField(max_length=1)             # A-E
    row = models.PositiveSmallIntegerField()            # 1-5
    is_transfer_point = models.BooleanField(default=False)  # True only for A1

    class Meta:
        ordering = ['row', 'column']

    def __str__(self):
        return self.code


class Pallet(models.Model):
    pallet_number = models.CharField(max_length=50)
    barcode = models.CharField(max_length=100)
    item_name = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField()
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name='pallets')
    loaded_at = models.DateTimeField(default=timezone.now)
    unloaded_at = models.DateTimeField(null=True, blank=True)
    loaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    unloaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name='+')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['location'], condition=Q(unloaded_at__isnull=True),
                name='one_in_stock_pallet_per_location'),
            models.UniqueConstraint(
                fields=['pallet_number'], condition=Q(unloaded_at__isnull=True),
                name='unique_in_stock_pallet_number'),
            models.UniqueConstraint(
                fields=['barcode'], condition=Q(unloaded_at__isnull=True),
                name='unique_in_stock_barcode'),
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name='pallet_quantity_positive'),
        ]

    def __str__(self):
        return f'{self.pallet_number} @ {self.location}'


class Shuttle(models.Model):
    class Status(models.TextChoices):
        IDLE = 'idle', 'Idle'
        BUSY = 'busy', 'Busy'
        CHARGING = 'charging', 'Charging'
        OFFLINE = 'offline', 'Offline'

    identifier = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IDLE)
    battery_percent = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(battery_percent__lte=100), name='battery_percent_max_100'),
        ]

    def __str__(self):
        return self.identifier