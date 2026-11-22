from django.shortcuts import render
from .forecasting import ForecastUnavailable, make_forecast
from django.db import connection
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import WeatherRecord
from .serializers import WeatherRecordSerializer
# Create your views here.

@api_view(["GET"])
def health(request):
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        return Response({"status": "ok", "database": "up"})

    except Exception:
        return Response({"status": "error", "database": "down"}, status=503)




@api_view(["GET"])
def latest(request):
    record = WeatherRecord.objects.order_by("-recorded_at").first()
    if record is None:
        return Response({"detail": "No data yet."}, status=404)
    return Response(WeatherRecordSerializer(record).data)


@api_view(["GET"])
def history(request):
    try:
        limit = int(request.query_params.get("limit", 24))
    except ValueError:
        return Response({"detail": "limit must be an integer."}, status=400)
    limit = max(1, min(limit, 500))
    records = WeatherRecord.objects.order_by("-recorded_at")[:limit]
    return Response(WeatherRecordSerializer(records, many=True).data)


@api_view(["GET"])
def forecast(request):
    try:
        return Response(make_forecast())
    except ForecastUnavailable as e:
        return Response({"detail": str(e)}, status=503)