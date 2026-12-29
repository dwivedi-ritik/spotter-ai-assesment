import requests
from django.conf import settings

from .models import City


class LocationNotFound(Exception):
    pass


def clean_city_name(name):
    return name.upper().replace(' ', '')


def find_location(text):
    """Return (latitude, longitude) for a place in the USA."""
    return find_city(text) or search_online(text)


def find_city(text):
    """Look up a "City, ST" place in our own database. No API call is needed."""
    parts = text.split(',')
    if len(parts) != 2:
        return None

    city = City.objects.filter(
        search_name=clean_city_name(parts[0]),
        state=parts[1].strip().upper(),
    ).first()
    if city is None:
        return None
    return city.latitude, city.longitude


def search_online(text):
    """Look up a full address with the free Nominatim API."""
    response = requests.get(
        settings.SEARCH_API_URL,
        params={'q': text, 'format': 'json', 'limit': 1, 'addressdetails': 1},
        headers={'User-Agent': settings.API_USER_AGENT},
        timeout=settings.API_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    places = response.json()
    if not places or places[0]['address'].get('country_code') != 'us':
        raise LocationNotFound(f'Could not find "{text}" in the USA.')
    return float(places[0]['lat']), float(places[0]['lon'])
