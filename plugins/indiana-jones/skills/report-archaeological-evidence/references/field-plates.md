# Archaeological field plates

Use a field plate for a **mapped comparison**, not an imagined scene.
Ask a question the figures can help answer. Make one visual test per set.
For example: do two dark lines in local relief also follow a field boundary?

## Choose the evidence

- For one licensed frame without a registered height grid, use the existing
  paired annotation workflow. Do not invent heights, profile data or labels.
- For a photo and a registered elevation grid, use the renderer below.
  A second registered photo is optional. Do not describe an undated mosaic
  as earlier or later. A red overlay is a guide, never evidence by itself.
- For a structure in a particular period, keep the plan, excavated remains
  and reconstruction distinct. If a reader asks for a reconstruction, use
  `$illustrate-historical-reconstruction`. Put that image in a separate file
  with its period, evidence, conjectural choices and disclosure. Never feed
  generated pixels, a museum rebuilding or a stylized plate into this tool
  as measurements. Do not splice walls from different phases into one plan.

## Make the plate

1. Confirm public disclosure for the **entire** footprint, not just the
   marked feature. The script is for public data with explicit permission for
   derivative work and publication. Inspect registration, licence, visible
   credit requirements, ground classification, datum and no-data handling.
   Do not use restricted locations, private notes, screenshots of web maps,
   or images whose credits would be cropped. Only use text-free exports
   where an adjacent credit suffices. Keep the unmodified source files.
2. Stage inputs under the job directory. Start with the
   [job template](../assets/field-plate-template.json). Replace the sample
   values, hash each input and set the permission flags to true **only after
   checking the terms**. The template describes dimensions, not a real site.
3. Use grid-north-up, unrotated images and a projected grid in metres.
   `bounds` means outer edges [west, south, east, north] in easting/northing
   order, not metres at pixel centres. Reproject upstream if necessary.
   All sources must have the same edges and CRS. Different resolutions are
   fine. Built-in metre grids: EPSG:2180, 27700, 25828–25837 and WGS84 UTM.
   Other codes need pyproj. Mercator basemap grids are not supported.
   Equal dimensions alone do not prove registration. Check known
   landmarks before interpretation.
4. Use plain RGB PNG or JPEG files and a headerless row-major, little-endian
   Float32 terrain raster with one elevation in metres per cell. Give the
   vertical datum, delivered pixel size and date (or `unknown`). Write any
   unknown native resolution or resampling into the source notes.
5. Give focus, trace and section in **terrain cell centres**: first centre
   [0,0], x east, y south. For a known easting E, northing N, set
   x = (E − west) / pixelM − 0.5 and y = (north − N) / pixelM − 0.5.
   The focus locates a viewing window, not a site boundary. Use `radiusM`
   in metres. Only close a trace for a documented interpretation of a
   closed shape. Record its origin, precision, alternatives and the test
   that could rule it out. A–B chooses a section, not necessarily a ditch.
6. Run from the reporting skill directory with NumPy, Pillow and either
   DejaVu Sans/Serif or Arial/Georgia available. Choose an interval supported
   by the vertical accuracy. Give the check, limits and reason for the
   chosen interval in the optional `accuracyNote` field. If accuracy is
   unknown, say so and treat contours as exploratory. This is a figure,
   not a claim audit. Link the case ledger separately.
   If the crop cannot show the mark, reframe it.

```bash
python3 scripts/render_field_plate.py --job case/job.json --out-dir case/plate --interval-m 1
python3 scripts/validate_public_report.py case/plate/* --out case/public-check.json
```

The output directory must be new. The build scans its exports before
delivery. Manually check the full-size plate, thumbnail and source pairing.
The scan does not assess permissions, interpretation or disclosure in prose.
Use the normal spatial handoff alongside the plate for actual candidates.

## Read the result

- **plate.png**: a locator with a white crop box, matched aerial and local
  relief panels, independent scale bars, projected north, A–B height profile,
  evidence captions, credits and a next test. Heights use the original grid,
  not the contrast-enhanced relief. Light areas stand higher than nearby
  ground. The profile scale can differ vertically and horizontally.
- **01-source / 01-reveal**: matching wide photograph and circular terrain
  window. The window does not enlarge or move the ground.
- **02-photo / 03-relief / 04-reading**: matched detail, unmarked relief,
  then the same relief with contour and interpretation layers. White
  contours mark absolute grid levels, heavier every fifth interval. A fading
  red stroke draws attention to an open trace. Dashes mark a proposed closed
  boundary. Opacity does not encode confidence. Check the mark without ink.
- **05-comparison**, if supplied: the same detail crop from a second image.
  To enable it, copy the photo record into `sources.comparison`, change its
  role to `comparison` and supply independent provenance and permissions.
- **captions.txt / manifest.json**: keep them with the set. They retain
  source attribution, the input job, crop transforms, sampling, output
  hashes and the difference between observations and interpretation.
  Use the source and reading together when sharing plates. Do not infer
  separate corroboration from several graphics made from the same grid.

## Figure references

These are references for reasoning and layout, not source pixels for reuse.

- [Osuna Ruiz, Bedia García and Domínguez Rico, Huelva, figures 1–3,
  printed pages 178–179](https://drac.cultura.gencat.cat/bitstream/handle/20.500.12368/35952/Cer%C3%A0miques%20j%C3%B2nies%20d%27%C3%A8poca%20arcaica.pdf?sequence=1&isAllowed=y#page=180):
  separate excavation, museum rebuilding and phase-specific plan.
- [Khalfaoui et al., Tahaddart, figure 1](https://doi.org/10.1016/j.csr.2023.104958):
  move from region to catchment to local evidence and distinguish sampling
  types. A locator is not a measurement.
- [Ruiz et al., Tinto–Odiel, figure 3](https://doi.org/10.1016/j.geomorph.2013.09.008):
  let a stable spatial reference connect the panels. Keep proposed stages
  distinct from points actually sampled.
- [Archeo](https://github.com/kliymkoffsky/archeo#research-and-image-style)
  demonstrates the companion, text-free visual sequence and its separate
  reconstruction briefs.
