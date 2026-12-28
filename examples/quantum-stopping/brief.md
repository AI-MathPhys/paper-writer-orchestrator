# Can a causal monitor attain every optimal reset deadline?

Study a finite channel K with a faithful stationary density w and a specified, freshly repeated isometric dilation. The monitor receives the whole emitted system. Its initial memory is independent of the input and any reference. It can act only on its memory and past or current emissions. There is no feedback into the system. Only the first success time is public. At time n require the success subchannel to equal a scalar q_n times D(X) = Tr(X) w on all inputs, including arbitrary references. Count every quantum system crossing the cut, allow unlimited classical memory and private discards, and account for a step counter separately.

## First proof test

With unnormalised input-first Choi matrices set B = I tensor w. Is p_n = max{p : J(K^n) >= p B} simultaneously attainable by one causal policy? Prove the upper bound by extending earlier success branches. Check whether a purified residual J(K^n) - p_n B permits a split after the next emission. Specify the isometry on the occupied support and its physical extension, even when the dilation is nonminimal or the residual vanishes. Establish the coherent upper bound and the precise almost-sure and mean-time conclusions. Compare the fixed target with optimisation over arbitrary replacement channels.

## Stronger test

For the two Kraus operators diag(8,4)/sqrt(65) and [[0,7],[1,0]]/sqrt(65), test the candidate stationary state diag(49,1)/50. At deadline two order words by first and second emission. Let F have columns vec(T_j T_i) in that order. If invertible, a nonzero exact reset forces the transposed success effect to be proportional to F^{-1} B F^{-dagger}. Can it be implemented when the first emission leaves only a classical record? Allow private randomisation, hidden Kraus paths, and arbitrary processing of the second emission. Test the necessity of separability, derive a quantitative approximate-reset bound and distinguish conditional state error from unnormalised success error.

For a scaling test replace the first Kraus matrix by diag(sqrt(1-s^2),sqrt(1-t^2)) and the second by [[0,t],[s,0]], with s=t/N and t=1/sqrt(2). Group k parallel copies by emission time. Test whether a local diagonal filter and maximally entangled overlap force full first-cut width for an N that may depend on k. Track how fast the success probability deteriorates. A first-cut result alone cannot establish a sharp all-time memory theorem.

## Review standard

The priority question is the cost of causal compatibility, including private pooling. Find the closest earlier results on strong stationary times, quantum Doeblin coefficients, domination of CP maps, sequential quantum memory and Schmidt-number witnesses. Distinguish fixed deadline and simultaneous stopping. Avoid a priority claim until the exact hypotheses have been compared. A finite numerical pass alone should never trigger drafting.
