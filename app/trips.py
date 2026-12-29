from hashlib import sha256

from django.conf import settings
from django.core.cache import cache

from .fuel import MILES_PER_GALLON, find_stations_on_route, plan_fuel_stops
from .locations import find_location
from .routing import get_route

# About 1,000 points draw a smooth line and keep the response small.
MAX_POINTS_ON_MAP = 1000


def get_trip(start, finish):
    """Return the trip from the cache, or plan it if this is the first request."""
    text = f'{start.lower()}|{finish.lower()}'
    cache_key = 'trip-' + sha256(text.encode()).hexdigest()

    trip = cache.get(cache_key)
    if trip is None:
        trip = plan_trip(start, finish)
        cache.set(cache_key, trip, settings.ROUTE_CACHE_SECONDS)
    return trip


def plan_trip(start, finish):
    start_point = find_location(start)
    finish_point = find_location(finish)
    route_miles, points = get_route(start_point, finish_point)
    stations_on_route = find_stations_on_route(points, route_miles)
    stops = plan_fuel_stops(stations_on_route, route_miles)

    return {
        'start': start,
        'finish': finish,
        'distance_miles': round(route_miles, 1),
        'total_gallons': round(route_miles / MILES_PER_GALLON, 2),
        'total_fuel_cost': round(sum(stop['cost'] for stop in stops), 2),
        'fuel_stops': [describe_stop(stop) for stop in stops],
        'route': {
            'type': 'LineString',
            'coordinates': [[longitude, latitude] for latitude, longitude in keep_fewer_points(points)],
        },
    }


def describe_stop(stop):
    station = stop['station']
    return {
        'name': station.name,
        'address': station.address,
        'city': station.city,
        'state': station.state,
        'latitude': station.latitude,
        'longitude': station.longitude,
        'miles_from_start': round(stop['mile'], 1),
        'price_per_gallon': round(float(station.price), 3),
        'gallons': round(stop['gallons'], 2),
        'cost': round(stop['cost'], 2),
    }


def keep_fewer_points(points):
    step = len(points) // MAX_POINTS_ON_MAP + 1
    fewer_points = points[::step]
    if fewer_points[-1] != points[-1]:
        fewer_points.append(points[-1])
    return fewer_points
