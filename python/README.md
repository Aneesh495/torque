# Torque Python SDK

A synchronous, standard-library client for an existing Torque reverse proxy's
administrative HTTP endpoint. Installing this package does not install or start
the proxy.

From a checkout, install the client with `python -m pip install ./python`.
With Torque already listening on its administrative port:

```python
from torque_client import TorqueAdminClient

client = TorqueAdminClient("http://127.0.0.1:9090", timeout=2.0)
if client.is_ready():
    print(client.get_stats().requests.total)
```

`is_ready()` queries `/ready`; `get_stats()` reads JSON from `/stats` and
returns typed request, bandwidth, latency, and connection metrics. Use the
configured administrative address for your own running instance.
