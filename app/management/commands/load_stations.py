import csv
from decimal import Decimal

import zipcodes
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from app.locations import clean_city_name
from app.models import City, FuelStation


class Command(BaseCommand):
    help = 'Load US cities and the fuel price file into the database.'

    @transaction.atomic
    def handle(self, *args, **options):
        cities = self.load_cities()
        self.load_stations(cities)

    def load_cities(self):
        """Save US cities. The zipcodes package has their positions, so no API is needed."""
        cities = {}
        for row in zipcodes.list_all():
            for name in [row['city'], *row['acceptable_cities']]:
                key = (clean_city_name(name), row['state'])
                if key not in cities:
                    cities[key] = City(
                        search_name=key[0],
                        state=key[1],
                        latitude=float(row['lat']),
                        longitude=float(row['long']),
                    )

        City.objects.all().delete()
        City.objects.bulk_create(cities.values(), batch_size=1000)
        self.stdout.write(f'Saved {len(cities)} cities.')
        return cities

    def load_stations(self, cities):
        stations = {}
        skipped = 0
        with open(settings.FUEL_PRICES_FILE, encoding='utf-8-sig', newline='') as file:
            for row in csv.DictReader(file):
                city = cities.get((clean_city_name(row['City']), row['State'].strip()))
                if city is None:
                    # The file also has stations in Canada.
                    skipped += 1
                    continue

                truckstop_id = int(row['OPIS Truckstop ID'])
                price = Decimal(row['Retail Price'])
                # Some stations are in the file more than once. Keep the lowest price.
                if truckstop_id in stations and stations[truckstop_id].price <= price:
                    continue

                stations[truckstop_id] = FuelStation(
                    truckstop_id=truckstop_id,
                    name=row['Truckstop Name'].strip(),
                    address=row['Address'].strip(),
                    city=row['City'].strip(),
                    state=row['State'].strip(),
                    price=price,
                    latitude=city.latitude,
                    longitude=city.longitude,
                )

        FuelStation.objects.all().delete()
        FuelStation.objects.bulk_create(stations.values(), batch_size=1000)
        self.stdout.write(f'Saved {len(stations)} stations. Skipped {skipped} rows outside the USA.')
