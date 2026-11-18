from rest_framework import serializers
from .models import WeatherRecord

class WeatherRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeatherRecord
        fields = [
           "id", "recorded_at", "temperature", "humidity",
            "pressure", "cloud_cover", "wind_speed", "precipitation",
        ]