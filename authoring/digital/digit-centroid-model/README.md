# Nearest-centroid classifier for UCI handwritten digits

Select the exact [component definition](component.json) and supply `inputs.request` through `advance`. The fixed case, checker and training resources are declared together. Follow the [qualification commands](../../README.md#qualify-a-fixed-component) with `--component digit-centroid-model` to evaluate the pinned revision.

Call `run(inputs, parameters)` with a `request` whose `queries` field contains one or more arrays of 64 integers. Each intensity must be between 0 and 16. The component computes 10 class mean vectors from the pinned training split of UCI's Optical Recognition of Handwritten Digits dataset. It assigns each query to the nearest centroid by squared Euclidean distance. It reports the confusion matrix and accuracy on the official 1797-row test split and returns a Base64-encoded JSON model file that can be pinned by digest.

The training and test files come directly from the official UCI ZIP archive. The component fits the model to this training set. The pinned files have the following SHA-256 digests.

| File | SHA-256 |
| --- | --- |
| `resources/optdigits.tra` | `e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd` |
| `resources/optdigits.tes` | `6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8` |
| `resources/optdigits-centroid-v1.json` | `45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea` |

`optdigits.names` documents 3823 training rows, 1797 test rows, 64 features in the range 0..16 and labels 0..9. It cites a published 1-NN benchmark of 98%. The nearest-centroid baseline scores lower than 1-NN on this split. An independent count of 1606/1797 correct predictions gives an accuracy of about 89.37%.

The dataset page lists the license as CC BY 4.0. Credit goes to E. Alpaydin and C. Kaynak, “Optical Recognition of Handwritten Digits”, UCI Machine Learning Repository, DOI `10.24432/C50P49`. The original UCI ZIP is `https://archive.ics.uci.edu/static/public/80/optical+recognition+of+handwritten+digits.zip` with SHA-256 `0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0`. Each extracted file has its own pinned digest. `resources/optdigits.names` preserves the licensing and citation information. The local component code has a separate MIT license and uses only the Python standard library.

The fixed training data and algorithm determine the case references. `check.py` recomputes the centroids, the confusion matrix for the entire holdout set and the predictions for the request. `oracle.py` independently computes the same results with a direct loop over squared losses. Neither calls `run.py`.
