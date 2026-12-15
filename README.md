<p align="center">
  <img src="plugins/indiana-jones/assets/astra-companion-white.png" width="116" alt="A little white explorer in a brown felt hat with a gold star in one lens">
</p>

<h1 align="center">Indiana Jones</h1>

<p align="center">
  Historical research for Codex. Read a line of verse, trace a vanished town or test a clue in the landscape.
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#research-collections">Research collections</a> ·
  <a href="https://github.com/kliymkoffsky/archeo/blob/main/entries/001-castrum-ryn/paper/ryn-reszelski.pdf">Read the paper</a> ·
  <a href="#example-questions">Try a question</a> ·
  <a href="#research-foundations">Research papers</a> ·
  <a href="#citation">Cite</a>
</p>

## Where did Ryn Castle stand?

[A charter from 1351](https://github.com/kliymkoffsky/archeo/tree/main/entries/001-castrum-ryn/paper#sources-and-interpretation) names the castle but gives no plan of its walls.
East of Ryn Reszelski in northern Poland, a hollow follows part of a field
edge. Could the bend in the terrain belong to an enclosure?

<p align="center">
  <a href="https://github.com/kliymkoffsky/archeo/blob/main/entries/001-castrum-ryn/paper/01-location.png"><img src="https://raw.githubusercontent.com/kliymkoffsky/archeo/839b934ba0fdd667c233fdfd06830ecee0eaad44/entries/001-castrum-ryn/paper/01-location.png" width="32%" alt="I. Village and the 200 m survey square east of Ryn Reszelski"></a>
  <a href="https://github.com/kliymkoffsky/archeo/blob/main/entries/001-castrum-ryn/paper/02-terrain.png"><img src="https://raw.githubusercontent.com/kliymkoffsky/archeo/839b934ba0fdd667c233fdfd06830ecee0eaad44/entries/001-castrum-ryn/paper/02-terrain.png" width="32%" alt="II. Oblique relief model showing the bend and 24 m of low points"></a>
  <a href="https://github.com/kliymkoffsky/archeo/blob/main/entries/001-castrum-ryn/paper/03-sections.png"><img src="https://raw.githubusercontent.com/kliymkoffsky/archeo/839b934ba0fdd667c233fdfd06830ecee0eaad44/entries/001-castrum-ryn/paper/03-sections.png" width="32%" alt="III. Section A to A prime, with a 47 cm dip below the lower endpoint"></a>
</p>

For 24 m along one arm, the ground dips at least 20 cm below both sides
of every measured section. The other arm slopes away. A field drain could
explain the hollow. **The castle’s location remains unknown.**

[Read the two-page survey note](https://github.com/kliymkoffsky/archeo/blob/main/entries/001-castrum-ryn/paper/ryn-reszelski.pdf) ·
[Check the measurements and sources](https://github.com/kliymkoffsky/archeo/tree/main/entries/001-castrum-ryn/paper) ·
[Explore the Archeo fieldbook](https://github.com/kliymkoffsky/archeo/tree/c9dd919f1a4f7041f4aa8ee6739337a2856b3b72/entries/001-castrum-ryn/fieldbook)

Astra drives the research in this Codex example. Poland’s national elevation
survey supplies the terrain.

## Research collections

Indiana Jones is where we develop the methods. Two public notebooks show
what happened when we tried them. Each study gives you a way to check
the result yourself.

| Collection | Try a question | What we learned |
| --- | --- | --- |
| [Lost Poems](https://github.com/kliymkoffsky/lost-poems) | [Can you find Urbica’s name three times?](https://github.com/kliymkoffsky/lost-poems/tree/main/readings/003-urbica) | Seven verse initials address a woman whose epitaph survives in copies. A change of typesetting makes the pattern harder to see. |
| [Archeo](https://github.com/kliymkoffsky/archeo) | [Can we find a stronghold before we read the map?](https://github.com/kliymkoffsky/archeo/tree/main/studies/castle-search) | Of 24 terrain choices fixed before the names were revealed, one matched a recorded stronghold. Its historical identity remains open. |

[Read the research guide](plugins/indiana-jones/skills/research-historical-texts/references/research-guide.md)
for further examples, including a test of what the Egyptian word for
“seed” can tell us about the earliest widely accepted mention of Israel.

## Install

Register this repository as a Codex plugin marketplace, then install the
plugin:

```bash
codex plugin marketplace add kits-software/indiana-jones --ref main
codex plugin add indiana-jones@indiana-jones-lab
```

Start a new Codex task after installation so the plugin skills are loaded. In
the desktop app, open **Plugins**, choose **Indiana Jones Lab**, and select
**Indiana Jones**.

<details>
<summary><strong>Local development installation</strong></summary>

```bash
git clone https://github.com/kits-software/indiana-jones.git
cd indiana-jones
codex plugin marketplace add .
codex plugin add indiana-jones@indiana-jones-lab
```

</details>

## Example questions

Start with a place, a photograph, a passage or a record. You do not need to choose a
sensor or an archive first.

> Find a disputed line that changes the story. Show me the page, translate
> the words and check whether anyone has already made the argument.

> Does the hollow turn the corner? Compare both arms against the elevation
> grid and tell me what would change your interpretation.

> Which older field boundaries appear on the estate map? Show me how
> registration error affects the match with the aerial photograph.

> Prepare a short survey paper with a plan and a measured section. Then
> make three standalone figures with captions and alt text. Keep any
> historical reconstruction separate.

### What a useful answer should contain

- the place or text, period, and research question as understood;
- direct observations and attributed documentary evidence;
- the strongest interpretation and serious alternatives;
- uncertainty, source limitations, and sensitive-location handling;
- the next lawful, non-invasive check most likely to change the conclusion;
- a source-linked reconstruction when a visual answer is useful.

## What the plugin covers

| Historical research | Landscape analysis | Reporting and reconstruction |
| --- | --- | --- |
| Poems, manuscripts, inscriptions, translations, place-names, maps, archives, publications, museum catalogues, objects, finds, custody, trade, and local accounts | Terrain, aerial photography, multi-date optical imagery, LiDAR/DEM products, urban form, routes, water, geology, land use, and disturbance | Evidence registers, competing hypotheses, candidate atlases, annotated plates, public-safe reports, historical narratives, and uncertainty-labelled illustrations |

The complete implementation includes seven Codex skills, reproducible Python
utilities, an optional Node/MapLibre renderer, evidence and task graphs,
provenance records, and disclosure controls. See the
[technical plugin README](plugins/indiana-jones/README.md) for the architecture,
runtime requirements, tests, and proof-of-concept notes.

## Method

```mermaid
flowchart LR
  A["Place or text + question"] --> B["Documents, objects and landscape sources"]
  B --> C["Competing explanations"]
  C --> D["Evidence, provenance, and controls"]
  D --> E["Reading, report, candidate atlas, or reconstruction"]
```

An investigation follows five rules:

1. **Resolve the question before searching.** Identify the text or place, time range,
   ambiguity, and decision the research should support.
2. **Search across disciplines.** Combine records, maps, imagery, terrain,
   material evidence, environmental context, and community knowledge when
   they are relevant and available.
3. **Make explanations compete.** Test readings against other copies,
   grammar and earlier editions. Test archaeological interpretations against
   geology, agriculture, drainage, infrastructure, image artefacts, and later
   disturbance.
4. **Keep the evidence chain visible.** Separate source observations, derived
   measurements, interpretations, alternatives, and corroboration.
5. **Report the boundary of knowledge.** State what is not known and what
   evidence would materially change the assessment.

## Responsible discovery

A pattern, anomaly, or historical association is a **candidate**, not proof of
an archaeological site. Indiana Jones can identify plausible relationships and
places worth further professional study, but it must not turn visual
similarity into certainty.

- No permission is inferred for access, detecting, collection, flying,
  probing, or excavation.
- Exact points, AOIs, image locations, and image footprints remain visible as
  research evidence, and every point carries a clickable Google Maps link,
  unless a specific legal, custodian, community, source, or user restriction
  requires otherwise.
- Sources and transformations remain attributed, and their licences control
  reuse.
- Local and descendant communities are research partners and knowledge
  holders.
- Generated reconstruction art is interpretation, not documentary evidence
  or independent corroboration.
- Looting, trespass, covert investigation, and evasion of heritage law are
  outside the project.

Read [`SECURITY.md`](SECURITY.md) before reporting a potentially vulnerable
location.

## Project status

Indiana Jones is an **experimental version 0.1.0**. Today it can investigate a
place across public or explicitly authorized sources, preserve an auditable
evidence trail, and prepare spatially explicit reports. Exact desk-research
points and prospectivity are normal outputs; field action remains separately
permission-gated. The repository also contains transparent terrain and
multi-date optical baselines; these are research prototypes, not general-purpose
“lost site detectors.”

| Public development test | Result | Interpretation |
| --- | --- | --- |
| Whitley Castle terrain baseline | Target ranked 8th; 16.125 m error | Passed its development criterion, but the winning profile was selected after unblinding and is not held-out proof |
| Whitley Castle Sentinel-2 optical baseline | Nearest anomaly 191.150 m away | Missed the precommitted 160 m criterion; the negative result remains published |

Detailed provenance, criteria, and caveats are in the
[terrain](plugins/indiana-jones/skills/indiana-jones/references/poc-whitley-castle.md)
and
[optical](plugins/indiana-jones/skills/indiana-jones/references/poc-whitley-castle-optical.md)
proof-of-concept reports.

## Research foundations

### Papers behind the figures

These studies informed how we present evidence. They are not evidence
for the location of Ryn Castle.

| Paper | What to look for |
| --- | --- |
| [Escacena, Bermúdez Cordero & Gómez Peña (2026), Caura](https://doi.org/10.3989/tp.2026.1113) | [Figure 3](https://tp.revistas.csic.es/index.php/tp/article/download/1113/1387#page=5): a small locator beside a plan of the investigations. |
| [Brocard et al. (2024), the isthmus of Tyre](https://doi.org/10.1016/j.quascirev.2023.108463) | [Figures 2 and 8](https://www.ancientportsantiques.com/wp-content/uploads/Documents/AUTHORS/AdG/TyreCauseway-Brocard2024.pdf#page=7): relate a detailed section to the wider landform. |
| [Marriner, Morhange & Carayon (2008), Ancient Tyre and its harbours](https://doi.org/10.1016/j.jas.2007.09.003) | [Figures 14–15](https://www.ancientportsantiques.com/wp-content/uploads/Documents/PLACES/Levant/Tyr/Tyr-Marriner2008.pdf#page=18): locate the cores, then compare measurements at the same depth. |
| [Mederos Martín et al. (2025), Valencina de la Concepción](https://doi.org/10.30827/CPAG.v35i0.34985) | [Survey plans and sections](https://revistaseug.ugr.es/index.php/cpag/article/download/34985/30492): follow the same cut identifiers from plan to detail. |

### Scholarly works

| Author(s) | Publication | Contribution to the project |
| --- | --- | --- |
| Sarah H. Parcak (2009) | [*Satellite Remote Sensing for Archaeology*](https://doi.org/10.4324/9780203881460). Routledge. | Landscape-to-site satellite prospection and interpretation |
| Rachel S. Opitz and David C. Cowley, eds. (2013) | [*Interpreting Archaeological Topography: 3D Data, Visualisation and Observation*](https://www.oxbowbooks.com/9781842175163/interpreting-archaeological-topography/). Oxbow Books. | LiDAR, topographic evidence, 3D data, and interpretive practice |
| Žiga Kokalj and Ralf Hesse (2017) | [*Airborne Laser Scanning Raster Data Visualization: A Guide to Good Practice*](https://doi.org/10.3986/9789612549848). ZRC SAZU. | Reproducible visualization of archaeological terrain |
| Ralf Hesse (2010) | [“LiDAR-derived Local Relief Models—a new tool for archaeological prospection”](https://doi.org/10.1002/arp.374). *Archaeological Prospection* 17. | Local-relief modelling and its interpretive limits |
| Rebecca Bennett, Kate Welham, Ross A. Hill, and Andrew Ford (2012) | [“A Comparison of Visualization Techniques for Models Created from Airborne Laser Scanned Data”](https://doi.org/10.1002/arp.1414). *Archaeological Prospection* 19. | Comparison rather than reliance on one terrain visualization |
| Włodzimierz Rączkowski (2020) | [“Power and/or Penury of Visualizations: Some Thoughts on Remote Sensing Data and Products in Archaeology”](https://doi.org/10.3390/rs12182996). *Remote Sensing* 12. | The non-neutrality of acquisition, processing, and visualization |
| Justyna Kolenda and Włodzimierz Rączkowski (2018) | [“Anatomia pustki: o archeologicznym rekonesansie lotniczym w północno-wschodniej części Dolnego Śląska”](https://doi.org/10.23858/PA66.2018.012). *Przegląd Archeologiczny* 66. | Why non-detection may reflect method and evidence opportunity rather than past absence |

### Professional and ethical standards

| Responsible author or institution | Standard |
| --- | --- |
| Chartered Institute for Archaeologists (2020) | [*Standard and guidance for historic environment desk-based assessment*](https://www.archaeologists.net/sites/default/files/2023-11/CIfA-SandG-DBA-2020.pdf) |
| Elaine Jamieson, based on work by Stewart Ainsworth, Mark Bowden, David McOmish, and Trevor Pearson (2017) | [*Understanding the Archaeology of Landscapes: A Guide to Good Recording Practice*, 2nd ed.](https://historicengland.org.uk/images-books/publications/understanding-archaeology-of-landscapes/) Historic England Guidance HEAG142. |
| Simon Crutchley and Peter Crow (2018) | [*Using Airborne Lidar in Archaeological Survey: The Light Fantastic*](https://historicengland.org.uk/images-books/publications/using-airborne-lidar-in-archaeological-survey/) Historic England Guidance HEAG179. |
| Historic England (2026) | [*Standards and Guidance for Aerial Investigation and Mapping Projects*](https://historicengland.org.uk/images-books/publications/standards-guidance-aerial-investigation-mapping-projects/) Historic England Guidance HEAG337. |
| UNESCO General Conference (2011) | [*Recommendation on the Historic Urban Landscape*](https://www.unesco.org/en/legal-affairs/recommendation-historic-urban-landscape-including-glossary-definitions) |
| Hugh Denard, ed. (2009) | [*The London Charter for the Computer-based Visualisation of Cultural Heritage*, version 2.1](https://londoncharter.org/) |
| Archaeology Data Service | [*Sensitive Data* guidance](https://archaeologydataservice.ac.uk/help-guidance/how-to-prepare-data/sensitive-data/) |
| Stephanie Russo Carroll, Ibrahim Garba, Oscar L. Figueroa-Rodríguez, et al. (2020) | [“The CARE Principles for Indigenous Data Governance”](https://doi.org/10.5334/dsj-2020-043). *Data Science Journal* 19:43. |

The
[complete source register](plugins/indiana-jones/skills/indiana-jones/references/research.md#source-register)
includes books, technical specifications, authorities, and primary evaluation
studies with DOI or institutional links.

## Citation

If Indiana Jones contributes to research, teaching, software, or a
publication, cite:

> Klimkowski, Paweł. (2026). *Indiana Jones: Evidence-Led Archaeological
> Discovery for Codex* (Version 0.1.0) [Computer software]. Paweł Klimkowski.
> https://github.com/kits-software/indiana-jones

GitHub exposes the same authorship through **Cite this repository**, backed by
[`CITATION.cff`](CITATION.cff).

<details>
<summary><strong>BibTeX</strong></summary>

```bibtex
@software{klimkowski2026indianajones,
  author = {Paweł Klimkowski},
  title = {Indiana Jones: Evidence-Led Archaeological Discovery for Codex},
  year = {2026},
  publisher = {Paweł Klimkowski},
  version = {0.1.0},
  url = {https://github.com/kits-software/indiana-jones}
}
```

</details>

## Repository guide

| Path | Purpose |
| --- | --- |
| [Ryn Reszelski](https://github.com/kliymkoffsky/archeo/tree/main/entries/001-castrum-ryn/paper) | Survey paper, three figures, source notes and a reproducible terrain test |
| [`plugins/indiana-jones`](plugins/indiana-jones) | Installable Codex plugin and technical documentation |
| [`plugins/indiana-jones/skills`](plugins/indiana-jones/skills) | Discovery, planning, research, reporting, and reconstruction workflows |
| [`plugins/indiana-jones/rfcs`](plugins/indiana-jones/rfcs) | Research and architecture decisions |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Development workflow and validation commands |
| [`SECURITY.md`](SECURITY.md) | Software vulnerabilities and sensitive-location reporting |
| [`CITATION.cff`](CITATION.cff) | Machine-readable author and citation metadata |

Contributions from archaeologists, historians, geospatial researchers, museum
and archive professionals, heritage practitioners, local-history groups, and
engineers are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening
a pull request.

---

Indiana Jones is an independent, unofficial project. It is not affiliated with
or endorsed by Lucasfilm Ltd., Disney, or their affiliates.
