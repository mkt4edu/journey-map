# Data format

The map is one JSON object. Put it inside
`<script type="application/json" id="journey-data">` in `index.html`, load it with
`index.html?data=<url>`, or drop the file on the page. Only `nodes` and `edges` are
required.

```json
{
  "lang": "en",
  "currency": "USD",
  "title": "B2B SaaS pipeline",
  "subtitle": "hubspot 1234567",
  "source": "Where every number came from. **bold** and `code` work here.",
  "notice": "",
  "periods": [2024, 2025, 2026],
  "periodLabel": "Created in",
  "series": { "lead": [5700, 7220, 8710] },
  "values": { "won": [1232000, 1886400, 2812000] },
  "nodes": [ ... ],
  "edges": [ ... ],
  "leakWhy": { "lead": "never qualified" },
  "bands": [ {"x": -20, "y": -90, "w": 540, "h": 450, "t": "where they came from"} ],
  "legend": [ ["#FC019B", "moving on"], ["#AFAFAF", "stopped here"] ],
  "kpis": [ ... ],
  "summary": [ ... ],
  "sim": null,
  "tuning": { "flowExp": 0.62, "flowGain": 0.05, "flowMin": 0.32, "lineScale": 19 },
  "link": { "text": "open in HubSpot", "url": "https://app.hubspot.com/..." }
}
```

## Top level

| field | meaning |
|---|---|
| `lang` | `en` or `pt`: interface language |
| `locale`, `currency` | number and money formatting; defaults follow `lang` (`en-US`/USD, `pt-BR`/BRL) |
| `title`, `subtitle` | panel title and the small text next to the logo |
| `source` | **required in practice.** Where the numbers came from and what they mean |
| `notice` | amber box in the panel, for what could not be measured; `""` hides it |
| `periods` | time axis. Leave it out for a map without a period filter |
| `series`, `values` | `{key: [one number per period]}`. Every array must match `periods` in length |

## Nodes

```json
{"id":"lead", "name":"Lead", "kind":"lifecycle", "icon":"user", "x":320, "y":130, "type":"hub"}
```

| field | meaning |
|---|---|
| `id` | referenced by edges |
| `name`, `kind` | title and the small uppercase tag |
| `icon` | ads, search, globe, social, mail, chat, ref, ai, db, user, star, deal, phone, present, page, form, doc, check, money, cap, ticket, calendar, flow, wave, x, quest |
| `x`, `y` | free canvas position; a box is 174 × 76 |
| `v` or `s` | volume entering **from outside** (only on entry nodes): a number, or a key of `series` |
| `value` or `valueSeries` | money shown under the box: a number, or a key of `values` |
| `unit` | small text in the corner; use it when the unit is not people |
| `type` | `hub` (dark icon), `won` (green), `lost` (red), `open` (grey, dashed), `touch` (amber icon) |

The big number in each box is always **outside entry + sum of incoming edges**. You do
not set it: it is derived, and that is what guarantees the map adds up.

## Edges

```json
{"from":"lead", "to":"sql", "s":"sql", "sideOut":"r", "sideIn":"l"}
```

| field | meaning |
|---|---|
| `from`, `to` | node ids |
| `v` or `s` | volume: a number, or a key of `series` |
| `sideOut`, `sideIn` | `r`, `l`, `t`, `b`. Default right to left. Bottom to top makes a clean curve between rows |
| `won` | green particles; feeds the live counter |
| `lost` | red particles, dotted line |
| `aux` | not counted in the source node's exits (avoids double counting) |
| `unproven` | dashed, **no particles**; `label` becomes the whole line text. A link the data does not prove |
| `alert` | makes an unproven line amber, to shout that tracking is missing |
| `label` | text after the number |

Drop-off is computed: `in − sum of exits`, drawn as a dotted line under the box with
grey particles that fade. `leakWhy` gives each one its reason.

## KPIs and summary

`kpis` fills the header; `summary` fills the panel when nothing is selected (falls
back to `kpis`). Each item is `{"label", "value", "tone"}`, with `tone` one of
`accent`, `pos`, `neg`. `value` is an expression:

| expression | result |
|---|---|
| `in:<id>` / `out:<id>` / `leak:<id>` | that number of the node |
| `money:<id>` | the node's money value |
| `rate:<a>/<b>` | `in` of a divided by `in` of b, as a percentage |
| `sum:<a>+<b>+<c>` | sum of `in` |
| `entries` | everything that entered from outside |
| `live` | a counter that ticks up as green particles arrive (header only) |

## Simulation

```json
"sim": {
  "entryNodes": ["ads","org"], "leadNode": "lead", "endNode": "won",
  "ticket": 14000, "investment": [380000, 420000, 470000],
  "endLabel": "customers", "freeze": []
}
```

On *simulate*, each edge becomes a rate (share of what entered its source node) and
numbers cascade by relaxation, so loops converge. Click a box to change its rates;
outputs of one node are capped at 100% together. Changing the goal rescales the entry
nodes exactly, since everything is linear. `ticket` and `investment` take a number or
one per period. `freeze` lists nodes that get no controls. *Save scenario* downloads a
standalone HTML that reopens in that state.

Use it only on a cohort funnel, where each step really follows from the previous one.
On a snapshot of current state (how many leads exist today) it lies.

## Layout

Work in horizontal bands, one per layer of meaning, each with a dashed rectangle in
`bands`. Columns every 300–320 px and boxes every 84–110 px vertically work well. If a
map gets wider than about 4:1, break it into two stacked rows joined by a `b`→`t`
curve: it fits better, and a long curve with particles is the best-looking element of
the drawing.

## Calibration

- **`flowGain`**: particle volume. Aim for 80–120 dots per second in total. Large
  numbers (tens of thousands) want `0.03`; small ones (tens) want `0.09`.
- **`flowExp`**: compression. `0.62` works when the largest path is ~300× the
  smallest. For a narrow range (everything between 10 and 500) raise it to `0.72`.
- **`flowMin`**: floor, so no path looks dead.
- **`lineScale`**: line width is `√volume / lineScale`. Thousands: `19`. Hundreds: `6`.

Symptom → cause: still screen = `flowGain` too low; screen blurred with dots = too
high; one thick line and the rest invisible = `flowExp` too high for your range.
