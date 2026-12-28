# A causal quantum stopping test for the mathematical physics workflow

Start from the checkout. All calculations run locally without provider credentials. The main numerical example uses NumPy, installed with Matplotlib. The interval calculation also needs python-flint (tested with 0.9.0).

```sh
python -m unittest discover -s tests -p test_quantum_stopping.py -v
python examples/quantum-stopping/monitor.py
python examples/quantum-stopping/cayley.py
python -m pwo init local/quantum-probe --profile mathematical-physics --venue CMP --formalization off --source examples/quantum-stopping/brief.md
```

The last command prepares a CMP research workspace. It does not run live agents or assert that the claims are novel. The example is deliberately separate from the scripted teaching paper. Running only the tests without python-flint skips the interval certificate.

## What the checks distinguish

* The numerical monitor acts causally. At each step it rotates the failed branch and the new emission, checks both subchannels on an entangled input via Choi matrices and carries the actual failure columns into the next step. The tests compare a separate word expansion, a complex stationary state, redundant emission labels, immediate success, a periodic channel and an invalid stationary state.
* The exact rational test concerns the first cut of a two-emission qubit channel. It verifies a normalized pair of Kraus matrices, a faithful fixed point, an inverse word matrix, an attainable success probability and a negative partial-transpose witness. The filtered tensor test compares exact overlap expressions with explicitly constructed matrices.
* The optional ball-arithmetic calculation checks the six-output example at deadlines two, seven and eleven. It encloses the fixed point and bounds the generalized eigenvalues using bordered Hermitian elimination. The final Gram inequality applies when a refined first label stays readable and every successful subbranch must reset separately. Private pooling does not obey this last premise.

The concrete tests check finite identities. The general causal construction, the interpretation of the private-memory witness and the asymptotic scaling argument require mathematical review. Floating-point rank thresholds in monitor.py are diagnostic, particularly near a degenerate eigenvalue. Neither the step counter nor fresh ancillas used within a single step count as persistent coherent memory.
