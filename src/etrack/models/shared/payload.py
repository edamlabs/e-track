"""models/shared/payload: Payload — what a framework handed a frame, as it handed it.

Serves 5 entities: api, logic, processors, providers/adapters, providers/drivers.
"""

from collections.abc import Mapping

### Anything at all is the contract: a source reports the framework's own objects (messages, documents, dataclasses,
### dates) and the sink's encoder canonicalizes them on the way out — decoding never happens here. `object`, not `Any`:
### the values are read only through their encoder, and msgspec, which validates the record, takes `object` as "any" —
### a union of every encodable kind is not a type it accepts (at most one str-like member).
type Payload = Mapping[str, object]

### The same, while it is built: a run's annotations gather key by key before they are carried.
type Bag = dict[str, object]
