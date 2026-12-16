# Local qualification report for digital components

The recorded retest on 2026-12-12 used Ubuntu 24.04 x86_64 and CPython 3.12.3. It executed the fixed cases and independent local unit tests. The results below apply to those recorded inputs and tools. Current qualification uses each component's `component.json` through `operate(operation="qualify")` and the [qualification driver](../../tools/qualify_library.py). Follow the [authoring commands](../README.md). The [qualification criteria](../../docs/qualification/basis.md) describe the scientific comparisons for each component.

## Results

| Component directory | Independent cases | Unit tests | Result |
|---|---:|---:|---|
| `digit-centroid-model` | 1 | 2 | Passed. The fixed split contained 3823 training rows and 1797 test rows. The classifier correctly identified 1606 test digits for an accuracy of 0.8937117418. The output model had SHA-256 `45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea`. |
| `roman-wheel` | 2 | 2 | Passed. Both wheels were built and installed offline with pip. Tests checked the 27 canonical Exercism cases and decoding round trips in version 2. |
| `survey-data-product` | 2 | 2 | Passed. The generated SQLite file contained 32768 bytes. SQLite integrity_check returned `ok` and the foreign key check found no errors. Both SQL reports matched independent calculations from the CSV files. |
| `roman-local-service` | 1 | 6 | Passed. The local loopback HTTP service ran version `1.0.0 → 2.0.0 → 1.0.0`. Decoding worked after the upgrade. After rollback the new decoding route returned 404. |

All 6 cases and 12 unit tests passed. The service tests covered upgrades, rollback, erroneous probes, missing or corrupt build artifacts and rejection of swapped versions.

## Pinned material digests

- UCI `optdigits.tra` `e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd`
- UCI `optdigits.tes` `6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8` (two missing digits restored by hashing the original file)
- Fitted digit model `45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea`
- Exercism canonical data `27861b656f2add62bc13300a8e21dd82d27f176382f1acc86079ec2321f83c7f`
- Survey CSV digests are listed in `survey-data-product/run.py` and `survey-data-product/README.md`.
- SQLite product `52764c2db95c0de5ba1e4ffcf12ae1db5f430c88cf2644854ae76f759939472b`
- v1 wheel `68e285d9668bb2914c5b062cdcebfde52d88d5fec0f2034bcd1f7d64f403c0fb`
- v2 wheel `00b3030dc23d8042bc0731daabf80f9eed9ce0cebd8b6ac2afb0de25c0ef9589`

Each component README gives the precise scope of the data or model, sources, licenses, derivation of the reference values and replay instructions. The UCI nearest-centroid baseline scored below the k-NN benchmark in the dataset description. Survey is a teaching snapshot. The wheel and SQLite binary digests depend on the build inputs and environment used here. Each implementation checks its own digests.
