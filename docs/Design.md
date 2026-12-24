# New York network map

The map is the opening screen. Pick a hospital to see its supply links or select a hub to see the hospitals it serves. Search by hospital, street or borough. Use the list as a keyboard alternative to the pins. The Connections switch hides the lines. The square control resets the view.

Green crosses mark eight hospitals. Blue and red markers distinguish the two simulated suppliers. Curves show relationships. They do not follow roads. Staff see current quantities only for their own routes. Active referrals connect the sending and receiving hospitals. The administrator can see the network totals. The public map contains no appointment or order records.

The desktop directory sits beside the map. On a phone it sits below the map. The staff workspace uses a single main action, collapsible request details and a separate supply queue. The inventory and capacity screens group adjustments by supplier or day. The map and fonts load from the app itself.

## Geography and sources

Hospital names, addresses and coordinates come from the [New York State health facility registry](https://health.data.ny.gov/Health/Health-Facility-General-Information/vn5v-hh5r). The local map uses [NYC shorelines](https://data.cityofnewyork.us/d/gthc-hcne), [park properties](https://data.cityofnewyork.us/d/enfh-gkve), [street centerlines](https://data.cityofnewyork.us/d/inkn-q76z) and simplified surrounding [county boundaries](https://github.com/plotly/datasets/blob/master/geojson-counties-fips.json). The city datasets are available through [NYC Open Data](https://opendata.cityofnewyork.us/). The locally rendered image needs no map API, subscription or external tile server.

The upper left reference is 40.86 north, 74.09 west. One degree spans 4000 horizontal or 5280 vertical image units. The calculation of distance uses a separate local approximation of 84.45 km per longitude degree and 111.1 km per latitude degree. Travel starts at a synthetic zone center. Distances are straight line estimates for a classroom exercise.

No institution participates in this simulation. All service offerings, access rules, stock levels, routes, staff accounts and clinical activity are fictional.
