# Third-party notices and license scope

The repository's [MIT License](LICENSE) applies to the original software and documentation that the project maintainers are entitled to license. It does not supersede third-party copyright, licenses, attribution requirements or dataset access terms.

## Conference style files

- `writing/neurips_2026.sty` is the NeurIPS 2026 submission style file. Its existing header credits Roman Garnett and the authors of `nips15submit_e.sty`, including MK and drstrip@sandia. The existing attribution is retained. See the [NeurIPS 2026 Main Track Handbook](https://neurips.cc/Conferences/2026/MainTrackHandbook) for the official style and formatting instructions. The repository does not claim ownership of or relicense upstream conference template material. Manuscript profiles are working examples and do not imply endorsement by any venue.

## Example data and derived illustrations

- `examples/commuting/inputs/benchmark.csv` is a small extract of public aggregate measurements from Aurélien Pélissier, *Certify the Decision, Not the Outcome: Bayesian Experimental Design on Search Graphs* ([arXiv:2612.02877](https://arxiv.org/abs/2612.02877)). The original source and scope are documented in [source.md](examples/commuting/inputs/source.md) and [project.json](examples/commuting/project.json), including the [pinned data file](https://github.com/AI-MathPhys/dag-cert/blob/4ad9933337e2e5cfbd36c0c409bff8edc76a751b/results/bayesian_ucd_v1/v16_growing_scaling/v16_growing_scaling_summary.csv#L22-L25). Consult the source repository for its applicable terms. `docs/assets/graphical-abstract.png` and `docs/assets/figure-1.png` illustrate this teaching example; the [visual workflow](docs/visual-workflow.md) documents their provenance.
- User-imported research results, external datasets, papers, models and manuscript files are not covered by this project's software license. Obtain and retain their original terms and provenance. Do not redistribute restricted or confidential material in public examples, issues or research archives.

## Dependencies and model services

The Python dependencies in [requirements.txt](requirements.txt) and any optional tools are separate projects governed by their own licenses. The model-provider CLIs and services used by the optional live mode are not bundled or licensed by this project; use them under their own terms.
