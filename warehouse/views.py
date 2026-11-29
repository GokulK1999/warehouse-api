from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAuditor, IsTechnician

from .dashboard import occupancy_history, storage_total
from .models import Location, Pallet, Shuttle
from .serializers import PalletSerializer, ShuttleSerializer
from .services import ServiceError, load_pallet, unload_pallet


def service_error_response(exc):
    body = {'detail': exc.message}
    if exc.field:
        body['field'] = exc.field
    return Response(body, status=exc.status_code)


class LocationMapView(APIView):
    """All 25 cells with state and, if occupied, pallet details. Any logged-in role."""

    def get(self, request):
        in_stock = {
            p.location_id: p
            for p in Pallet.objects.filter(unloaded_at__isnull=True)
            .select_related('location', 'loaded_by')
        }
        cells = []
        for loc in Location.objects.all():
            pallet = in_stock.get(loc.id)
            if loc.is_transfer_point:
                state = 'transfer'
            else:
                state = 'occupied' if pallet else 'free'
            cells.append({
                'code': loc.code, 'column': loc.column, 'row': loc.row,
                'is_transfer_point': loc.is_transfer_point,
                'state': state,
                'pallet': PalletSerializer(pallet).data if pallet else None,
            })
        return Response(cells)


class LoadView(APIView):
    permission_classes = [IsTechnician]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            pallet = load_pallet(
                user=request.user,
                pallet_number=data.get('pallet_number'),
                barcode=data.get('barcode'),
                item_name=data.get('item_name'),
                quantity=data.get('quantity'),
                location_code=data.get('location'),
            )
        except ServiceError as exc:
            return service_error_response(exc)
        return Response(PalletSerializer(pallet).data, status=201)


class UnloadView(APIView):
    permission_classes = [IsTechnician]

    def post(self, request, code):
        try:
            pallet = unload_pallet(user=request.user, location_code=code)
        except ServiceError as exc:
            return service_error_response(exc)
        return Response(PalletSerializer(pallet).data)


class ShuttleView(APIView):
    def get(self, request):
        shuttle = Shuttle.objects.first()
        if shuttle is None:
            return Response({'detail': 'No shuttle configured.'}, status=404)
        return Response(ShuttleSerializer(shuttle).data)
    

class DashboardView(APIView):
    """Auditors and admins only."""
    permission_classes = [IsAuditor]

    def get(self, request):
        now = timezone.now()
        total = storage_total()
        in_stock = list(
            Pallet.objects.filter(unloaded_at__isnull=True)
            .select_related('location', 'loaded_by')
            .order_by('location__row', 'location__column'))
        recent = (Pallet.objects.filter(unloaded_at__isnull=False)
                  .select_related('location', 'loaded_by')
                  .order_by('-unloaded_at')[:10])
        occupied = len(in_stock)
        return Response({
            'generated_at': now,
            'total_storage': total,
            'occupied': occupied,
            'free': total - occupied,
            'utilisation_percent': round(100 * occupied / total, 1) if total else 0,
            'history': occupancy_history(7, now),
            'in_stock_pallets': PalletSerializer(in_stock, many=True).data,
            'recently_unloaded': PalletSerializer(recent, many=True).data,
        })    