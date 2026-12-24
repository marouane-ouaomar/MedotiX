# MedotiX · Python module report

Master’s programme in Data & AI, INPT. The project uses synthetic data for an academic and hackathon prototype. Development used AI assistance to implement, test and document the software. No student identity, grade or clinical validation is asserted.

## Research question

Can a shared appointment and inventory plan serve more scheduled requests than local queues when every visit needs an approved supply route? We compare strategies under identical generated demand. The model deliberately excludes diagnosis, therapy selection and compatibility decisions.

## Reproduce without a web server

Install the Python dependencies as described in [Deployement.md](Deployement.md). From the root run the following experiment.

```sh
python -m medotix.forecast --seed 26
python -m medotix.simulation
python -m pytest tests/test_engine.py tests/test_boundaries.py tests/test_workflow.py -q
python scripts/check_language_mix.py
```

The forecast command generates history and writes compact model coefficients and evaluation metadata. The second command writes [paired results](docs/results) for two seeds and a disrupted network. These commands need no Firebase connection. The program uses CPU time limits, so runtime and solver status should be checked on each machine.

## Architecture and object model

| Module | Responsibility |
| --- | --- |
| locations | Geographic projection, directory and freight distances |
| components and operations | Escaped server rendering of queues, stock checks and grouped capacity inputs |
| domain | Pydantic records, shared policy constants and ledger invariants |
| forecast | History, integrity checks, model selection, prediction and capacity risks |
| allocation | Feasible edges, local queues, sparse constraints and solution verification |
| simulation | Ordered events, stock accounting and metrics |
| impact | Replays a proposed batch and the corresponding local allocation |
| workflow | Role checks, commands, state transitions and human consent |
| repository and firebase | Token verification, Firestore snapshots, receipts and scoped feeds |
| presentation and network | Limited views, chart coordinates and route graph |
| main | FastAPI dependencies, response policies and Jinja rendering |

A Board owns dictionaries of Case, Slot and Stock objects indexed by stable keys. A Case extends Preference with trusted ownership, staff eligibility, priority, revision and an optional Proposal. The proposal contains a Choice and separate consent flags. Slot capacity equals remaining places plus reservations plus use. Stock availability subtracts held units and the protected floor. Board validation reconciles both ledgers before persistence.

A command describes a requested change. The server determines who is acting. Invalid fields are rejected, permission failures return 403 and revision conflicts return 409. A failed transition discards its isolated draft. Sorted queues, sets of occupied periods, dictionaries and counters let the two policies share validation without sharing mutable simulation state.

## Synthetic data

The generator uses NumPy seed 26, 31 site and service pairs and 364 consecutive days beginning 6 January 2025. A Poisson count has an imaging base from two to five by site, or two for day care. Weekly cosine variation has amplitude 1.4. A known two day referral event adds eight expected imaging requests at Bellevue every 28 days. The Poisson mean has a lower bound of 0.3. The first two projection days coincide with another event. This is synthetic calendar knowledge, not detection of an unexpected emergency.

The service catalogue fixes two kits per imaging visit and one abstract blood pack per day care visit. Historical usage follows the same rule. Pandas rejects missing and duplicate observations, unknown coverage, invalid counts, inconsistent usage and calendar gaps before ordering each series. There are 11284 observations. The scenario calendar maps the next generated sequence to the seeded week rather than learning from private accounts or actual dates.

## Forecast evaluation

Features are weekly sine and cosine, the known campaign, observations one and seven days earlier and the preceding seven day mean. Each feature vector uses a prefix ending before the prediction day. The first seven observations provide history. Each series has 357 usable examples. Model selection fits 273 training examples and uses 28 later validation examples. The lower validation MAE wins, with ties going to the weekly baseline. Ridge with alpha 2 refits on 301 examples before scoring 56 final dates. Both models use prior observed days for rolling daily evaluation. MAE averages absolute errors. RMSE takes the square root of mean squared errors.

| Series | Weekly MAE | Weekly RMSE | Ridge MAE | Ridge RMSE | Selected on validation |
| --- | ---: | ---: | ---: | ---: | --- |
| Bellevue day care | 1.554 | 2.142 | 1.151 | 1.548 | Ridge |
| Bellevue imaging | 3.768 | 5.286 | 2.050 | 2.608 | Ridge |
| Elmhurst day care | 1.054 | 1.470 | 0.890 | 1.145 | Ridge |
| Elmhurst imaging | 1.768 | 2.280 | 1.163 | 1.554 | Weekly |
| Metropolitan imaging | 1.464 | 1.955 | 0.980 | 1.253 | Ridge |

Elmhurst imaging illustrates why the test set must remain separate. Ridge performed better on that final interval, but validation selected the weekly baseline. Switching afterward would bias the report. After scoring, all history is available for a final fit. Future projections feed predictions back as lag inputs. The chart uses the 90th percentile of absolute daily errors as a descriptive band. It is not a calibrated interval for the recursive horizon. [Model artifact](medotix/forecast.json).

## Assignment problem

Each binary variable represents one eligible request assigned to a service window and its required supplier. Eligibility comes from staff and the demo catalogue. We remove edges outside the date, period, site, access and travel limits. A shipment requires one calendar day, an enabled authorized connection of at most 40 km in the New York demo, a valid expiry date and sufficient stock above reserve. The road graph uses directed NYC streets and nearby junctions. The allocation cost and patient distance filter use the same road matrix as the interactive map. The separate three hospital benchmark preserves its original grid and a 13 km limit for both strategies.

Each request has at most one edge. An owner cannot occupy two places in the same period. Slot totals cannot exceed remaining capacity. Weighted stock totals cannot exceed free quantities. Direct Euclidean coordinates are illustrative. There is one authorized supplier per resource class. The model selects a feasible destination and supply combination, without optimizing truck consolidation.

Priority level two has precedence over level one. Within that policy the objective maximizes visits and then minimizes the sum of logistical scores. The score adds ten times delay in days, distance from zone, one quarter of freight distance, two for changing hospitals and twice projected visits per remaining place capped at twenty. These are explicit scenario weights. A visit reward exceeds the maximum aggregate score, and the higher priority bonus exceeds all lower tier terms. The negative solver objective represents this reward convention.

SciPy passes a sparse constraint matrix to HiGHS. The live solve has a 1.5 second time limit and daily simulation solves have 0.45 seconds. The application checks integrality and verifies resource constraints. Time limits are reported separately from optimal solutions. Leaving demand unassigned is allowed. When every edge is excluded, the result is reported as no feasible routes. The empty allocation remains mathematically feasible.

Each recommendation identifies the snapshot, exact window, supplier, quantity, availability, alternative windows and required approvals. DecisionReview replays current assignments on copied counters and compares them with local scheduling. The scenario experiment below runs independently.

## Event simulation

The simulator builds one sorted stream of arrivals, withdrawals, planning, dispatch, receipt, expiry and replenishment events per seed. Both strategies replay it on separate instances. Volume increases for the first two days. Staff inputs, travel constraints, safety floors and expiry are identical. Requests have a single preferred visit day in this experiment. Simulated confirmations assume consent. Supply travels for one tick before use. A replenishment of 20 kits is scheduled at tick two unless the depot is disabled.

The conventional policy schedules in staff priority and arrival order at the origin, checking stock immediately. The coordinated policy considers all eligible destinations and forecast pressure. The comparison therefore measures the combined effect of wider access and allocation policy. It cannot isolate the causal value of prediction alone.

Waiting is one day for a next day visit. Open cases accrue time through the day after the horizon. Withdrawals leave the denominator. Coverage is served divided by eligible arrivals after withdrawals. Utilization divides visits by available capacity after outages. Unmet units sum the predefined requirements of unserved requests. Each shipment adds direct route distance once. Expiry counts lot balances discarded during the horizon.

| Scenario | Local served | Joint served | Mean days local and joint | P90 local and joint | Freight km local and joint |
| --- | ---: | ---: | --- | --- | --- |
| Seed 26 | 43 of 69 | 64 of 69 | 2.159 and 1.130 | 5 and 1 | 347.75 and 476.39 |
| Seed 41 | 41 of 77 | 66 of 77 | 2.481 and 1.429 | 6 and 2 | 333.77 and 485.73 |
| Double demand, Bellevue outage, both suppliers blocked | 0 of 134 | 0 of 134 | 4.269 and 4.269 | 6 and 6 | 0 and 0 |

The standard experiment left 77 and 56 places unused, 50 and 8 supply units unmet and 12 units expired in both runs. Local runtime was 0.015 seconds and joint runtime 0.157 seconds in the recorded run. All five coordinated daily solves reported optimal status. All stress days reported no feasible routes. [Standard](docs/results/standard.json) · [Repeat](docs/results/repeat.json) · [Stress](docs/results/stress.json).

| Zone in seed 26 | Requests | Local mean | Joint mean | Local P90 | Joint P90 |
| --- | ---: | ---: | ---: | ---: | ---: |
| West | 47 | 2.617 | 1.191 | 6 | 1.4 |
| Central | 19 | 1 | 1 | 1 | 1 |
| East | 3 | 2.333 | 1 | 4.2 | 1 |

The small East sample precludes a fairness conclusion. Two seeds and a stress case are demonstrations. Future experiments should vary assumptions systematically and report uncertainty across many replications.

## Persistence, verification and limits

Auth supplies a verified UID. The server loads membership from the Meridian network and defaults unprovisioned users to patient access. The browser has no direct Firestore rights. The repository reads a bounded weekly document, computes a draft and checks the version and membership again inside a transaction. A digest of the actor and retry key identifies a receipt. A different payload cannot reuse it. The ledger, event and audience specific feeds commit together. This avoids scans at demo scale but creates write contention beyond a small single network.

The 27 passing tests include 26 unit cases and an Auth and Firestore emulator walkthrough. Chrome exercised the appointment, map and supply controls separately. See [verification](IMPLEMENTATION_REPORT.md) for exact scope and remaining limitations.

The production measurement counted 112458 Python bytes among 159689 authored application bytes, **70.42%**. Authored HTML, CSS and JavaScript are included. Tests and utilities are reported separately. Original kit files, the Firebase SDK, datasets, generated JSON, caches, manifests and documentation do not enter the ratio. GitHub Linguist uses a different file selection and may report a different percentage.

The model assumes a fixed catalogue, direct routes, small batches, one supplier lot per resource and an artificial referral cycle. It cannot evaluate treatment choices, blood compatibility, staffing safety, emissions or real network performance. Multiweek scheduling, carrier capacity and broader external validation are research directions.
