from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone

from .models import Location, Pallet


def storage_total():
    return Location.objects.filter(is_transfer_point=False).count()


def occupancy_at(moment):
    """Pallets in stock at `moment`: loaded by then and not yet unloaded."""
    return (Pallet.objects.filter(loaded_at__lte=moment)
            .filter(Q(unloaded_at__isnull=True) | Q(unloaded_at__gt=moment))
            .count())


def occupancy_history(days=7, now=None):
    """One point per local (Asia/Kolkata) day, oldest first.

    A day's value = occupied storage locations at the END of that day
    (23:59:59.999999 local). Today's value is as of `now`.
    One in-stock pallet occupies exactly one storage location, so counting pallets
    equals counting occupied locations.
    """
    now = now or timezone.now()
    tz = timezone.get_current_timezone()
    today = timezone.localtime(now, tz).date()
    total = storage_total()
    points = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        end_of_day = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz) - timedelta(microseconds=1)
        occupied = occupancy_at(min(end_of_day, now))
        points.append({'date': day.isoformat(), 'occupied': occupied, 'free': total - occupied})
    return points