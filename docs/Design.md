# New York network map

Search the directory by facility, street or borough. Select a hospital for its supply connections. Choose a supplier link to trace a delivery, or use the destination selector to compare road distances to another hospital. The square control clears filters and returns to all facilities. The same controls work in the public and signed in views.

## Map coverage

[Leaflet](https://leafletjs.com/) renders a global [OpenStreetMap](https://www.openstreetmap.org/copyright) basemap. The browser requests tiles for the current view and sends the page origin. No appointment, staff or order details are passed to the tile service. The map remains visible beyond the area with hospital data. The New York facilities group into a city marker at regional zoom.

The public tile service has [usage limits](https://operations.osmfoundation.org/policies/tiles/) and no service guarantee. This classroom demo uses normal browser caching. No tile downloads for offline use or automated tile scans are performed. When tiles are missing the app shows simplified [Natural Earth country boundaries](https://www.naturalearthdata.com/about/terms-of-use/) and local [NYC shorelines](https://data.cityofnewyork.us/d/gthc-hcne) with neighboring [county outlines](https://github.com/plotly/datasets/blob/master/geojson-counties-fips.json). This fallback provides geographic context, with less detail than the connected map. Leaflet 1.9.4 and its [license](../medotix/static/vendor/leaflet-LICENSE.txt) are bundled.

## Hospitals and relationships

The 16 hospitals use coordinates from the [New York State health facility registry](https://health.data.ny.gov/Health/Health-Facility-General-Information/vn5v-hh5r). The system filter groups 11 facilities listed by [NYC Health + Hospitals](https://www.nychealthandhospitals.org/queenspsych/nychh-facts/) and three listed by [Northwell Health](https://jobs.northwell.edu/about_us/). Brooklyn Hospital Center and Flushing Hospital remain visible in the full directory. The filter covers only the two named systems.

The two hubs, 31 supply links, referrals, staff, service offerings and capacity figures are fictional. No affiliation with this application is implied. Blue links originate at Queens Supply Depot and red links at Brooklyn Blood Hub. Active referrals appear for the authorized teams. Public visitors can compare travel distances without seeing records or real patient locations.

## Route model

The Python builder reads the municipal [NYC Street Centerline](https://data.cityofnewyork.us/d/inkn-q76z) dataset, keeps active vehicular streets, bridges, tunnels, highways, ramps and turn segments, and builds a graph using traffic direction and junction level. It uses Dijkstra's algorithm to find the shortest modeled road distance between nearby street junctions. The operational planner uses the same results for six synthetic origin zones, service eligibility and freight. The simulated freight ceiling is 40 km to include all boroughs. The separate original benchmark retains its own three hospital grid and 13 km ceiling.

The stored results cover 240 directed hospital comparisons, 32 possible hub journeys and 96 zone distances. One hub journey is excluded from the demo catalogue because Metropolitan offers imaging only. The selected roads can differ from the OpenStreetMap background. Estimates exclude driveway access, turn restrictions, vehicle restrictions, live closures and traffic. No time estimate or navigation guidance is provided.

To refresh the shipped data from the repository root, create the local working directory if needed and run the following commands. The download is optional and uses the public dataset. Review the reported snapping distances before publishing changes.

```sh
python -m scripts.build_routes .local/traffic.json --download
python -m pytest tests/test_roads.py
```

The map tests block external tiles. Run `python tests/map_browser.py` against the local app to check zoom, route selection, filters and fallback coverage on desktop and mobile.
