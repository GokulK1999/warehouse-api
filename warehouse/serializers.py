from rest_framework import serializers

from .models import Pallet, Shuttle


class PalletSerializer(serializers.ModelSerializer):
    location = serializers.CharField(source='location.code', read_only=True)
    loaded_by = serializers.CharField(source='loaded_by.username', read_only=True)

    class Meta:
        model = Pallet
        fields = ['id', 'pallet_number', 'barcode', 'item_name', 'quantity',
                  'location', 'loaded_at', 'loaded_by', 'unloaded_at']
        read_only_fields = fields


class ShuttleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shuttle
        fields = ['identifier', 'status', 'battery_percent']
        read_only_fields = fields