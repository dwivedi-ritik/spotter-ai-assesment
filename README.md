# Fuel Route API

Give it a start and a finish in the USA. It returns the driving route, low cost
places to buy fuel on the way, the total fuel cost, and a link to a map.

Built with Django 6.1 and Django Ninja.

## Run it

You need Python 3.12 or newer.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py load_stations
python manage.py runserver
```

`load_stations` takes about 2 seconds and does not need the internet.

## Use it

```
GET http://127.0.0.1:8000/api/route/?start=New York, NY&finish=Los Angeles, CA
```

Short example of the response:

```json
{
  "map_url": "http://127.0.0.1:8000/api/route/map/?start=...&finish=...",
  "start": "Dallas, TX",
  "finish": "Houston, TX",
  "distance_miles": 239.8,
  "total_gallons": 23.98,
  "total_fuel_cost": 66.08,
  "fuel_stops": [{"name": "...", "city": "...", "price_per_gallon": 2.756, "gallons": 23.98, "cost": 66.08}],
  "route": {"type": "LineString", "coordinates": [[-96.79, 32.78]]}
}
```

Open `map_url` in a browser to see the route and the fuel stops.
You can also import `postman_collection.json` into Postman, or try the API in the
browser at http://127.0.0.1:8000/api/docs

## How it works

1. **Find the places.** "City, ST" is looked up in our own database, so no API
   call is needed. Any other text, like a full address, uses the free Nominatim API.
2. **Get the route.** One call to the free OSRM API.
3. **Find stations.** Keep the stations within 10 miles of the route.
4. **Choose the stops.** At each stop:
   - If a cheaper station is in range, buy just enough fuel to get there.
   - If not, and the finish is in range, buy just enough fuel to finish.
   - If not, fill the tank and go to the cheapest station in range.
5. **Save the result.** The same trip is kept in the cache for one day, so the map
   page and repeated requests do not call the API again.

A "City, ST" trip uses **one** external call. With two full addresses it uses three.

## Things to know

- The price file has no map positions, so each station is placed at the center of
  its city. The real station can be a few miles away.
- Some stations are in the file more than once with different prices. The lowest
  price is used. Stations in Canada are skipped.
- The first stop is the cheapest station in the first 50 miles. It also pays for the
  miles driven to reach it, so the total covers fuel for the whole trip.
- Stops are at least 100 miles apart when possible. This can cost a little more than
  the lowest possible price, but it avoids many tiny stops that save only a few cents.

## Where to look in the code

| File | What it does |
| --- | --- |
| `app/api.py` | The API and the map page |
| `app/trips.py` | Puts all the steps together |
| `app/locations.py` | Finds the start and finish |
| `app/routing.py` | Gets the route from OSRM |
| `app/fuel.py` | Finds stations and chooses the stops |
| `app/management/commands/load_stations.py` | Loads the price file |
