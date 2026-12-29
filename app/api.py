from typing import Annotated
from urllib.parse import urlencode

import requests
from django.shortcuts import render
from django.urls import reverse
from ninja import NinjaAPI
from ninja.errors import HttpError
from pydantic import StringConstraints

from .fuel import NoFuelStation
from .locations import LocationNotFound
from .routing import RouteNotFound
from .trips import get_trip

api = NinjaAPI(title='Fuel Route API', urls_namespace='api')

Place = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def get_trip_or_error(start, finish):
    try:
        return get_trip(start, finish)
    except (LocationNotFound, RouteNotFound, NoFuelStation) as error:
        raise HttpError(404, str(error))
    except requests.RequestException:
        raise HttpError(502, 'The map service is not working right now. Please try again.')


@api.get('/route/')
def route(request, start: Place, finish: Place):
    """Return the route, the fuel stops and the total fuel cost."""
    trip = get_trip_or_error(start, finish)
    places = urlencode({'start': trip['start'], 'finish': trip['finish']})
    map_url = request.build_absolute_uri(f'{reverse("api:route-map")}?{places}')
    return {'map_url': map_url, **trip}


@api.get('/route/map/', url_name='route-map')
def route_map(request, start: Place, finish: Place):
    """Show the same trip on a map in the browser."""
    return render(request, 'app/map.html', {'trip': get_trip_or_error(start, finish)})
