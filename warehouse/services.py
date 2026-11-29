from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Location, Pallet


class ServiceError(Exception):
    """Base class. status_code maps to the HTTP status the view returns."""
    status_code = 400

    def __init__(self, message, field=None):
        super().__init__(message)
        self.message = message
        self.field = field


class ValidationFailed(ServiceError):
    status_code = 400


class Conflict(ServiceError):
    status_code = 409


class NotFound(ServiceError):
    status_code = 404


MAX_QUANTITY = 1_000_000


def _clean_text(value, field, max_len):
    value = (value or '').strip()
    if not value:
        raise ValidationFailed(f'{field} is required.', field)
    if len(value) > max_len:
        raise ValidationFailed(f'{field} must be at most {max_len} characters.', field)
    return value


def _get_storage_location(code):
    code = (code or '').strip().upper()
    try:
        location = Location.objects.select_for_update().get(code=code)
    except Location.DoesNotExist:
        raise NotFound(f'Location {code or "(blank)"} does not exist.', 'location')
    if location.is_transfer_point:
        raise ValidationFailed('A1 is the transfer point and cannot store pallets.', 'location')
    return location


def load_pallet(*, user, pallet_number, barcode, item_name, quantity, location_code):
    pallet_number = _clean_text(pallet_number, 'pallet_number', 50)
    barcode = _clean_text(barcode, 'barcode', 100)
    item_name = _clean_text(item_name, 'item_name', 200)

    if isinstance(quantity, bool) or not isinstance(quantity, int):
        raise ValidationFailed('quantity must be a whole number.', 'quantity')
    if quantity < 1 or quantity > MAX_QUANTITY:
        raise ValidationFailed(f'quantity must be between 1 and {MAX_QUANTITY}.', 'quantity')

    try:
        with transaction.atomic():
            location = _get_storage_location(location_code)

            if Pallet.objects.filter(location=location, unloaded_at__isnull=True).exists():
                raise Conflict(f'Location {location.code} is already occupied.', 'location')
            if Pallet.objects.filter(pallet_number=pallet_number, unloaded_at__isnull=True).exists():
                raise Conflict(f'Pallet number {pallet_number} is already in the warehouse.', 'pallet_number')
            if Pallet.objects.filter(barcode=barcode, unloaded_at__isnull=True).exists():
                raise Conflict(f'Barcode {barcode} is already in the warehouse.', 'barcode')

            return Pallet.objects.create(
                pallet_number=pallet_number, barcode=barcode, item_name=item_name,
                quantity=quantity, location=location, loaded_by=user)
    except IntegrityError:
        # Race lost: another request inserted between our check and our insert.
        raise Conflict('That location, pallet number or barcode was just taken by another operation. Refresh and retry.')


def unload_pallet(*, user, location_code):
    try:
        with transaction.atomic():
            location = _get_storage_location(location_code)
            try:
                pallet = Pallet.objects.select_for_update().get(
                    location=location, unloaded_at__isnull=True)
            except Pallet.DoesNotExist:
                raise Conflict(f'Location {location.code} is already empty.', 'location')
            pallet.unloaded_at = timezone.now()
            pallet.unloaded_by = user
            pallet.save(update_fields=['unloaded_at', 'unloaded_by'])
            return pallet
    except IntegrityError:
        raise Conflict('The location changed during this operation. Refresh and retry.')