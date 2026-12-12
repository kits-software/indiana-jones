# Trace comparisons and social figures

For an angular feature, ask whether the same surface shape follows both arms.
Use a [field plate job](field-plates.md) with a registered, public photograph
and height grid. Keep the proposed guide distinct from the numerical result.
The shape and threshold are analyst choices, not a way to date an earthwork.

## Compare two arms

Supply exactly three terrain-cell centres in order: end, bend, end.
Arm 1 runs from the bend to the first point, arm 2 to the last. Both start
at distance zero. Run from this skill directory, choosing a new directory:

```bash
python3 scripts/sample_trace.py --job case/job.json --out-dir case/check --min-drop-m 0.20
```

- Open `comparison.svg` for two plots at one scale. Red bars pass the test;
  grey bars show other positive differences. Empty space before an arm ends
  means no positive difference. Compare the source and unmarked relief too.
- Read `stations.csv` for all 13 heights per cut, including failed comparisons.
  The script bilinearly samples the raw grid every metre up to the last
  whole metre on each arm. Positive offsets follow (−ty, tx) for outward
  unit tangent (tx, ty) in east-right, south-down image coordinates.
- Each cut compares its lowest sample in [−4, +4] m with **both** ends
  at ±6 m. All tied minima must be strictly inside that window and at least
  the chosen threshold below the lower end. A run spans last minus first
  station: 25 consecutive stations span 24 m. The runs, thresholds, input
  and output hashes are in `manifest.json`.
- Check that the fixed 12 m window, 1 m spacing and source accuracy suit
  the question. Use another design for coarse grids, other widths or
  incomplete margins. The export accepts at most 10,000 stations total.
  The 20 cm default is an example, not a detection limit. Repeat with a
  stricter cutoff and nearby guides. Record the changes. A planar slope,
  field edge and under-canopy interpolation can alter the result.

## Choose a figure for the question

- **Where did we measure?** Pair the unmarked photo with a locator and
  contour plan. Mark section extents and actual sample locations separately
  from a conjectural perimeter. See [Caura, fig. 3](https://doi.org/10.3989/tp.2026.1113).
- **Is the notch part of a larger slope?** Show a full profile, box the
  interval and enlarge those very same samples. Keep direction and point
  IDs. State both exaggerations. See [Tyre, fig. 8](https://doi.org/10.1016/j.quascirev.2023.108463).
- **Where do the observations line up?** Register the image strip, heights
  and thresholds to one distance axis. Retain nulls and breaks. A shared
  axis need not mean independent data. Compare the aligned variables in
  [Marriner et al., fig. 15](https://www.ancientportsantiques.com/wp-content/uploads/Documents/PLACES/Levant/Tyr/Tyr-Marriner2008.pdf#page=18).

## Prepare an X/Twitter draft

For an unfamiliar location, try three matched frames. Let the research
question determine whether to keep the middle frame in plan or tilt it.

1. **Where?** Mark an identifiable settlement, a regional inset and the
   exact crop for the following view. Set coordinates, scale and precision
   in small monospaced type if labels are welcome. Say what the pin means.
2. **What shape?** To explain a slope, drape the licensed photo on the
   measured grid, using the same footprint and marks. State camera direction
   and vertical exaggeration. Do not drape imagined buildings as evidence.
3. **What did we measure?** Connect one labelled cross-section to its two
   ends on the relief. Keep interpolated values separate from accuracy.
   If a run reaches the sampling limit, call that limit out; do not make
   the last tested position the physical end of the feature.

For reuse across investigations, keep the same site, observation and
section identifiers in the map handoff, figures, numeric table and caption.
Reproject the mark back to the source grid and check at least one height
directly. A village reference, historic site name, measured point and
proposed building location are separate records even if the labels agree.

Show the post text and intended lead image together in chat. Write one
specific observation, its scope and a rival interpretation. For a text-free
image, explain the ink in the caption, including whether it marks all hits
or only the longest run. Supply alt text, the original and a labelled
research view. Keep the provider credit on the image where required;
otherwise keep it adjacent. Review the thumbnail and scan the public
exports. Nothing in this workflow posts to an account.
