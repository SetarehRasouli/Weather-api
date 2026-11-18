from django.db import models

# Create your models here.

class WeatherRecord(models.Model):
    recorded_at = models.DateTimeField(unique=True)
    temperature = models.FloatField(null=True)
    humidity = models.FloatField(null=True)
    pressure = models.FloatField(null=True)
    cloud_cover = models.FloatField(null=True)
    wind_speed = models.FloatField(null=True)
    precipitation = models.FloatField(null=True)

    class Meta:
        managed = False
        db_table = "weather_records"
        ordering = ["-recorded_at"]
