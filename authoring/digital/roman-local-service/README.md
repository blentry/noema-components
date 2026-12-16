# Upgrading and rolling back a local Roman numeral service

The [definition](component.json) explicitly calls the previous and candidate wheel builds, then binds their results to the service run. Select this component as the root and supply `inputs.request`. Use the [qualification commands](../../README.md#qualify-a-fixed-component) with `--component roman-local-service` to check the selected revision.

The component installs both wheel files delivered by `roman-wheel` offline in fresh temporary installation directories. The service runs as a separate Python process on an ephemeral port at `127.0.0.1`. It exposes `GET /health` and `POST /encode`. Version 2 adds `POST /decode`.

The test starts v1, atomically replaces the `current` directory symlink to point to v2, and checks decoding and the reported version. It then rolls back to v1 and verifies that the new endpoint has disappeared and encoding still works. Each run cleans up the service process and installation directories.

The pinned SHA-256 digests are `68e285d9668bb2914c5b062cdcebfde52d88d5fec0f2034bcd1f7d64f403c0fb` for v1 and `00b3030dc23d8042bc0731daabf80f9eed9ce0cebd8b6ac2afb0de25c0ef9589` for v2. The deterministic builder in the neighboring `roman-wheel` directory generated both wheels. Copies are also stored in this directory's `resources/`. Each run installs the two packages in separate temporary targets and checks the running service over HTTP. The resources contain no simulated responses.

Both the local HTTP client and server use only the standard library. The run requires CPython 3.8+, pip and a local file system that supports directory symlinks. Qualification covers normal requests, single-process version changes and rollback. Concurrent upgrades, crash recovery and production deployment are outside its scope. The service binds only to the loopback address.

The fixed public verification request is `{ "roman": "MCMXCIV", "number": 1994 }`. The checker verifies the wheel digests, version sequence and responses. The oracle derives expected results independently from the published Roman numeral place-value rules without calling the service implementation.
