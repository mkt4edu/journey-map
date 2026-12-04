# Journey Map

**See your pipeline move.** An animated journey map built from real CRM data, in three
layers: **where people came from**, **how they moved through the pipeline**, and
**which touch came right before each step forward**. Volume becomes flow, and whoever
does not move on falls off the line and fades.

[**Open the live demo →**](https://mkt4edu.github.io/journey-map/) · [Leia em português](README.pt-BR.md)

![Journey Map demo](docs/demo.gif)

Free and open source, made by [Mkt4edu](https://mkt4edu.com) and [4RevOps](https://4revops.com). MIT licensed. One HTML file, no build,
no dependencies, no tracking. Your data never leaves your browser.

## Try it in 30 seconds

```bash
git clone https://github.com/mkt4edu/journey-map && cd journey-map
python3 -m http.server 8000      # any static server works
# open http://localhost:8000/?data=examples/higher-ed.json
```

Or just double-click `index.html`: it opens with the built-in demo, and you can drop
any journey `.json` on the page.

## Three layers, one map

| layer | question it answers | in the demo |
|---|---|---|
| **Sources** | where did they come from? | paid ads, organic search, referral |
| **Journey** | how far did they get, and where did they stop? | lead → sales qualified → opportunity → won or lost |
| **Touches** | what came right before each move forward? | email sequence, SDR call, AI agent, no recorded touch |

## Why

A funnel table tells you that 1.9% of leads became customers. It does not tell you
**where they stopped** or **what pushed the ones who moved on**. This map shows both:

- **Drop-off is the product.** Every step has a dotted line underneath where grey
  particles fall and fade, labelled with the reason ("never qualified", "still open").
- **What came right before each move.** Split a transition by the last touch in the
  interval (email, call, WhatsApp, AI agent) and "no recorded touch" shows up as its
  own path, never as a hidden gap.
- **Links the data does not prove are drawn as such.** A form that is not associated
  with the campaign becomes a dashed amber line with the reason written on it, instead
  of a fake connection or a missing one.
- **It says where every number came from.** A source note is part of the format. A
  map that admits its limits is a diagnosis; one that does not is an infographic.

Flow is compressed (`volume^0.62`) so the last mile of the funnel stays visible next to
the top; the true volume is always in the line width and the label.

## Three ways to use it

### 1. Draw from a JSON file

Open the [demo](https://mkt4edu.github.io/journey-map/) and drop a `.json` file on the
page, or point it at a URL: `index.html?data=https://.../my-journey.json`. To share a
single file, paste your JSON into the `journey-data` block inside `index.html`.

```json
{
  "title": "My pipeline",
  "source": "HubSpot portal 123, deals created in 2026, read on Dec 4.",
  "nodes": [
    {"id": "lead", "name": "Lead", "x": 0,   "y": 0, "v": 1000, "type": "hub"},
    {"id": "sql",  "name": "SQL",  "x": 300, "y": 0},
    {"id": "won",  "name": "Won",  "x": 600, "y": 0, "type": "won"}
  ],
  "edges": [
    {"from": "lead", "to": "sql", "v": 180},
    {"from": "sql",  "to": "won", "v": 24, "won": true}
  ],
  "leakWhy": {"lead": "never qualified", "sql": "still open"}
}
```

Full format, including periods, money, KPIs and simulation: [docs/data-format.md](docs/data-format.md).
Examples: [B2B SaaS](examples/saas-b2b.json) · [higher-ed enrollment](examples/higher-ed.json) ([open it](https://mkt4edu.github.io/journey-map/?data=examples/higher-ed.json)).

### 2. Generate it from HubSpot

A standard-library Python script reads one deal pipeline and writes all three layers,
split per creation year:

- **sources** from each deal's Original Traffic Source (`hs_analytics_source`), the
  largest five shown and the rest grouped;
- **journey**: stages in order, "reached at least this stage", won and lost exits,
  whatever is still open as drop-off;
- **touches**: for one move forward (the first one by default, or `--touch-at`), the
  last call, email, meeting, note or message associated with the deal and dated
  between entering the previous stage and entering the next. Deals with nothing in
  that window become **"No recorded touch"**, and the map states the coverage, for
  example *"9% of the moves had a recorded touch right before them"*.

```bash
export HUBSPOT_TOKEN=pat-...     # private app token, read scopes listed at the top of the script
python3 connectors/hubspot/hubspot_pipeline.py                      # lists your pipelines
python3 connectors/hubspot/hubspot_pipeline.py --pipeline default --since 2024 --html my-pipeline.html
python3 connectors/hubspot/hubspot_pipeline.py --pipeline default --touch-at "Demo scheduled" --html demo-touches.html
```

It uses `hs_v2_date_entered_*` when the portal has it and falls back to the raw stage
history when it does not. Stages your team keeps open but that mean "lost" go in
`--lost "No interest,No-show"`. Every layer is checked to add up to its stage before
the file is written; if it does not, the script stops instead of drawing a wrong map.
Run with `--help` for everything.

### 3. Let Claude Code build it

The repository is also a Claude Code plugin with a skill that does the whole job: it
asks three questions, surveys the portal, **measures whether the data can answer the
question before collecting it**, attributes each move to the last touch before it, and
writes the map.

```bash
claude plugin marketplace add mkt4edu/journey-map
claude plugin install journey-map@4revops
```

Then ask: *"map our sales pipeline since 2024 and show what pushed deals forward."*
The method is in [skills/journey-map/SKILL.md](skills/journey-map/SKILL.md) and the
HubSpot traps it avoids in [hubspot-queries.md](skills/journey-map/references/hubspot-queries.md).

## Features

- Pan, zoom, drag boxes, click to inspect any step
- Period filter: every number, line width and particle rate follows the selection
- Simulation mode for cohort funnels: change a rate or a goal and watch it cascade;
  save the scenario as a standalone HTML
- English and Portuguese interface, any currency
- Works offline as a single file; no data is sent anywhere

## How it works

- **One file, about 63 KB.** `index.html` holds the engine, the styles and the demo
  data. No framework and no build step. The only outside requests are the Poppins
  font and a JSON file you point it at with `?data=`.
- **Three render layers.** Boxes are plain HTML, so text stays sharp and selectable.
  Lines are SVG paths. Particles run on a 2D canvas, sampled along each path with
  `getPointAtLength` and driven by `requestAnimationFrame`.
- **Honest scaling.** Line width and particle rate follow `volume^0.62`, so a step
  with 24 deals stays visible next to one with 10,000. The label always shows the
  real number.
- **The data is a plain JSON file**: nodes, edges, drop-off reasons and one required
  sentence saying where the numbers came from. Format in
  [docs/data-format.md](docs/data-format.md).
- **The HubSpot connector** is about 480 lines of Python 3.8+ using only the standard
  library. It works around the 10,000-result cap of the search API by splitting
  queries, and it refuses to write a map whose layers do not add up.

## Honest limits

- The map is a snapshot of the moment the data was read. It does not refresh by itself.
- The HubSpot script covers deal pipelines and reads touches associated with the
  deal. Touches that live only on the contact, WhatsApp kept outside HubSpot, or an
  AI agent logged as a note need the Claude Code skill, because every portal stores
  them somewhere different.
- It is built for the desktop. On a phone it shows the map but not the side panel.

## Contributing

Issues and pull requests are welcome, in English or Portuguese. Good places to start:

- **Connectors for other CRMs**: Pipedrive, Salesforce, RD Station. Write a script
  that outputs the JSON format and the page draws it.
- **A mobile layout** for the side panel.
- **Tests for the connector** against recorded API responses.
- **Your own map as an example**, anonymised, in `examples/`.

Found a number that does not add up? Open an issue with the JSON (no personal data)
and we will look.

## About Mkt4edu and 4RevOps

Journey Map is made by the team behind **[Mkt4edu](https://mkt4edu.com)** (education)
and **[4RevOps](https://4revops.com)** (every other market), a HubSpot partner that has
implemented the CRM in more than 250 companies in 5 countries. We build CRM
implementations, revenue operations and AI agents connected to the CRM.

We built this map for our own client diagnostics: one meeting with a moving pipeline
on the screen does more than a 40-page report. We opened it because the method
(measure before you collect, attribute each step to the touch before it, and write
down what the data cannot prove) matters more than the code.

## License

[MIT](LICENSE)
