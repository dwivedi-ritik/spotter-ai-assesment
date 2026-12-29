from collections import defaultdict
from math import asin, cos, floor, radians, sin, sqrt

from .models import FuelStation

MAX_RANGE_MILES = 500  # given in the assignment
MILES_PER_GALLON = 10  # given in the assignment

# Station positions are city centers, so the real station can be a few miles away.
MAX_MILES_FROM_ROUTE = 10
# The first fill up should be close to the start of the trip.
FIRST_STOP_MILES = 50
# Without this, the plan has many tiny stops that save only a few cents.
MIN_MILES_BETWEEN_STOPS = 100
# One point every 2 miles is enough to find stations within 10 miles of the route.
MILES_BETWEEN_POINTS = 2
# Half a degree is always more than 10 miles in the USA, so a close station
# is always in the same box as the route point or in the box next to it.
BOX_SIZE_DEGREES = 0.5

EARTH_RADIUS_MILES = 3958.8


class NoFuelStation(Exception):
    pass


def get_distance(point_a, point_b):
    """Straight line distance in miles between two (latitude, longitude) points."""
    latitude_a, longitude_a, latitude_b, longitude_b = map(radians, (*point_a, *point_b))
    a = (
        sin((latitude_b - latitude_a) / 2) ** 2
        + cos(latitude_a) * cos(latitude_b) * sin((longitude_b - longitude_a) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(a))


def get_box(point):
    latitude, longitude = point
    return floor(latitude / BOX_SIZE_DEGREES), floor(longitude / BOX_SIZE_DEGREES)


def group_points_by_box(points, route_miles):
    """Keep one route point every 2 miles and group them by map box.

    Each saved item is (mile on the route, point).
    """
    miles_at_points = [0]
    for previous, point in zip(points, points[1:]):
        miles_at_points.append(miles_at_points[-1] + get_distance(previous, point))

    # Make the last point match the road distance given by the map API.
    scale = route_miles / miles_at_points[-1] if miles_at_points[-1] else 1

    boxes = defaultdict(list)
    last_saved_mile = None
    for point, mile in zip(points, miles_at_points):
        mile = mile * scale
        if last_saved_mile is None or mile - last_saved_mile >= MILES_BETWEEN_POINTS:
            boxes[get_box(point)].append((mile, point))
            last_saved_mile = mile
    return boxes


def find_stations_on_route(points, route_miles):
    """Return (mile on the route, station) for each station close to the route."""
    boxes = group_points_by_box(points, route_miles)
    latitudes = [latitude for latitude, longitude in points]
    longitudes = [longitude for latitude, longitude in points]
    stations = FuelStation.objects.filter(
        latitude__range=(min(latitudes) - BOX_SIZE_DEGREES, max(latitudes) + BOX_SIZE_DEGREES),
        longitude__range=(min(longitudes) - BOX_SIZE_DEGREES, max(longitudes) + BOX_SIZE_DEGREES),
    )

    stations_on_route = []
    for station in stations:
        place = (station.latitude, station.longitude)
        row, column = get_box(place)
        close_points = [
            (get_distance(place, point), mile)
            for near_row in (row - 1, row, row + 1)
            for near_column in (column - 1, column, column + 1)
            for mile, point in boxes.get((near_row, near_column), [])
        ]
        if not close_points:
            continue
        distance, mile = min(close_points)
        if distance <= MAX_MILES_FROM_ROUTE:
            stations_on_route.append((mile, station))

    return sorted(stations_on_route, key=lambda item: (item[0], item[1].price))


def choose_first_stop(stations_on_route):
    """Pick the cheapest station near the start, or the nearest one if none is near."""
    near_start = [item for item in stations_on_route if item[0] <= FIRST_STOP_MILES]
    if near_start:
        return min(near_start, key=lambda item: item[1].price)
    return stations_on_route[0]


def choose_next_stop(reachable, current_price, can_reach_finish):
    """Pick the next stop. Returns None when we should drive to the finish."""
    for mile, station in reachable:
        if station.price < current_price:
            return mile, station
    if can_reach_finish:
        return None
    if not reachable:
        raise NoFuelStation('There is a part of this route with no fuel station for 500 miles.')
    return min(reachable, key=lambda item: item[1].price)


def plan_fuel_stops(stations_on_route, route_miles):
    """Choose where to stop and how much fuel to buy to keep the total cost low.

    At each stop:
    1. If a cheaper station is in range, buy just enough fuel to get there.
    2. If not, and the finish is in range, buy just enough fuel to finish.
    3. If not, fill the tank and go to the cheapest station in range.

    The first stop also pays for the miles driven to reach it, so the total
    covers the fuel for the whole trip.
    """
    if not stations_on_route or stations_on_route[0][0] > MAX_RANGE_MILES:
        raise NoFuelStation('There is no fuel station close to the start of this route.')

    stop_mile, station = choose_first_stop(stations_on_route)
    current_mile = 0  # the first stop pays for fuel from mile 0
    fuel_miles = 0  # how many miles we can drive with the fuel in the tank
    stops = []

    while True:
        in_range = [
            item for item in stations_on_route
            if stop_mile < item[0] <= current_mile + MAX_RANGE_MILES
        ]
        # Use a closer station only when there is no other choice.
        reachable = [
            item for item in in_range
            if item[0] >= stop_mile + MIN_MILES_BETWEEN_STOPS
        ] or in_range
        miles_left = route_miles - current_mile
        next_stop = choose_next_stop(reachable, station.price, miles_left <= MAX_RANGE_MILES)

        if next_stop is None:
            miles_needed = miles_left
        elif next_stop[1].price < station.price:
            miles_needed = next_stop[0] - current_mile
        else:
            miles_needed = MAX_RANGE_MILES

        miles_to_buy = max(0, miles_needed - fuel_miles)
        gallons = miles_to_buy / MILES_PER_GALLON
        stops.append({
            'station': station,
            'mile': stop_mile,
            'gallons': gallons,
            'cost': gallons * float(station.price),
        })

        if next_stop is None:
            return stops

        next_mile, next_station = next_stop
        fuel_miles += miles_to_buy - (next_mile - current_mile)
        current_mile = stop_mile = next_mile
        station = next_station
