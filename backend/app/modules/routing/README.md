# Routing

`osrm_adapter.py` asks OSRM for routes; `service.py` returns only what the provider sent, never an invented
route. `hazards.py` finds recorded hazards near each route and `evidence_scoring.py` scores them, the same way in
every environment. Several reports of one kind within 15 m count as one hazard. AI confidence is not severity.
The policy is EXPERIMENTAL and says so in every response.
