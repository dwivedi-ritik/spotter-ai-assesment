import polyline
import requests
from django.conf import settings

METERS_IN_MILE = 1609.344


class RouteNotFound(Exception):
    pass


def get_route(start, finish):
    """Get the driving route from the free OSRM API. This is one API call.

    Returns the distance in miles and the route as a list of
    (latitude, longitude) points.
    """
    start_latitude, start_longitude = start
    finish_latitude, finish_longitude = finish
    # OSRM wants longitude first.
    places = f'{start_longitude},{start_latitude};{finish_longitude},{finish_latitude}'

    response = requests.get(
        f'{settings.ROUTE_API_URL}/{places}',
        # Polyline is a short text form of the route. It downloads faster than GeoJSON.
        params={'overview': 'full', 'geometries': 'polyline'},
        headers={'User-Agent': settings.API_USER_AGENT},
        timeout=settings.API_TIMEOUT_SECONDS,
    )
    # OSRM sends status 400 when there is no road between the two places.
    if response.status_code == 400:
        raise RouteNotFound('There is no driving route between these places.')
    response.raise_for_status()

    route = response.json()['routes'][0]
    miles = route['distance'] / METERS_IN_MILE
    return miles, polyline.decode(route['geometry'])
