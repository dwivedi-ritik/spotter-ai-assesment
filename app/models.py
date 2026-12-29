from django.db import models


class City(models.Model):
    """A US city and where it is on the map."""

    # Upper case with no spaces, so "De Forest" and "DeForest" are the same.
    search_name = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    latitude = models.FloatField()
    longitude = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['search_name', 'state'], name='unique_city'),
        ]

    def __str__(self):
        return f'{self.search_name}, {self.state}'


class FuelStation(models.Model):
    """A truck stop from the fuel price file."""

    truckstop_id = models.IntegerField(unique=True)
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    price = models.DecimalField(max_digits=8, decimal_places=5)
    latitude = models.FloatField(db_index=True)
    longitude = models.FloatField(db_index=True)

    def __str__(self):
        return f'{self.name}, {self.city}, {self.state}'
