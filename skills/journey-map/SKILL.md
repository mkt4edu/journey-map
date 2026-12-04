---
name: journey-map
description: >
  Animated journey map from real CRM data (HubSpot first). The user names what they
  want to see (a pipeline, a campaign, a lifecycle, a workflow) and the skill draws
  it: step boxes joined by lines with flowing particles, where volume becomes flow
  density and whoever does not move on falls off the line and fades. One principle
  underneath: someone moves from one step to the next, and some touch came before.
  The skill finds where the data lives, measures whether it can answer the question,
  and says so when it cannot. Triggers: "journey map", "animated funnel", "pipeline
  flow", "what pushed the lead", "where do deals stop", "map this campaign",
  "Funnelytics-style map", "mapa de jornada", "funil animado".
---

# Journey Map

A map where you can *see* the pipeline move. Each dot that runs along a line is a
slice of that path's volume; each grey dot falling off a box is someone who stopped
there. What a table shows as a number, this shows as movement, which is why it works
in a meeting.

The engine is finished: `index.html` at the root of this plugin. It is driven by one
JSON block. **Your job is to find the numbers and write that JSON**, not to rewrite
the engine. The format is in `references/data-format.md`.

## The single principle

Everything this skill draws reduces to three things:

- **subject**: the unit that moves (contact, deal, applicant, ticket)
- **steps**: dated states the subject passes through
- **touches**: dated events with a channel label (email, WhatsApp, call, AI agent, ad)

And the question that gives the map its value: **which touch came right before each
move forward.** A B2B sales pipeline, a student enrollment funnel, a campaign and an
automation flow all fit: what changes is what counts as a step and what counts as a
touch, not the model.

## The interview: three questions, nothing more

Ask only what the user has not already said ("map our sales pipeline since 2024" needs
no questions).

1. **Which portal?** Use the HubSpot connector if one is attached. Otherwise ask for a
   private app token and tell the user to keep it in an environment variable, never in
   the chat.
2. **What to map?** Pipeline, campaign, lifecycle or list. Do not ask for the name from
   memory: list the options by volume and let the user pick.
3. **Which period?** Offer the current year, the last three years, and everything.

## Four phases

### 1. Survey the ground

Before collecting anything, learn the terrain. `references/hubspot-queries.md` has the
calls. What must be known:

- which pipelines have **movement** (not the ones with the most records: a pipeline
  with thousands of deals parked in the first stage tells no story);
- whether **stage history** exists: `hs_v2_date_entered_<stageId>`, or, when those
  properties are missing, `propertiesWithHistory=dealstage` in the batch read, which
  returns every change with its date and source;
- **where touches live and when they happened**: calls, notes, tasks, communications,
  meetings, email events. Count per period, not just in total: a portal with 100,000
  calls may have none in the year you are mapping.

For a deal pipeline, `connectors/hubspot/hubspot_pipeline.py` does phases 1 to 4 on
its own, with all three layers: sources, stages, and the last deal-associated touch
before one move forward (`--touch-at`). Run it first, read the coverage it reports,
then go further where it stops: touches that live only on the contact, WhatsApp
outside HubSpot, AI agents logged as notes.

### 2. Measure coverage before spending time

On a sample of about a hundred subjects, compute: **how many moves forward have at
least one touch before them?** That number decides the work.

High, and the map answers "what pushed them". Low, and the map becomes something else:
a picture of the funnel with a finding on top, which is a legitimate result and
sometimes the most useful thing you can deliver. What you do not do is find this out
after twenty minutes of collection: measure first and say what to expect.

### 3. Collect and attribute

Collect in phases with an on-disk cache, so a failure halfway does not throw away
what already arrived. Read the pagination and batch-limit traps in
`references/hubspot-queries.md` first; they have already cost time.

**The attribution rule:** for a move A→B, the push is the **last touch recorded in
the interval (entered A, entered B]**. With no touch in the interval, the move counts
as *"no recorded touch"*, which is a result with its own volume on the map, never a
hidden gap.

With the channel, keep **the touch's position in the subject's sequence** (1st, 2nd,
3rd, 4th or later). That answers "was it the first WhatsApp that unlocked it, or only
the third?".

### 4. Build

Copy `index.html` and replace the JSON inside `<script type="application/json"
id="journey-data">`. Escape `</` as `<\/` inside it. `references/data-format.md` has
every field. Save with a descriptive name, check it, and open it in the browser.

Keep `sim` out unless the map is a cohort funnel, where each step really is a
consequence of the previous one. Simulation on a snapshot of current state lies.

## Check before delivering

1. **Do the numbers match?** Compare two or three boxes with the original query.
2. **Do the particles flow?** A still screen means `tuning.flowGain` is too low for
   your scale.
3. **Does it fit?** The *fit* button must show everything.
4. **Does any label cover a box?** Long edge labels are the most common defect;
   shorten the text before touching the geometry.

## Design decisions that are not obvious

**Flow is compressed, not linear.** Emission rate is `gain × volume^0.62`. With a
linear scale, a path of 142 conversions next to one of 48,000 clicks gets one dot per
minute, and the last mile of the funnel, which is exactly what matters, disappears.
The true volume stays in the line width and the label, which are the honest sources.

**Drop-off is the product.** Most funnel tools show who moves on; what matters in the
meeting is who stopped. Every node with an exit gets a dotted line underneath with
grey particles that fade, and the label says *why* (`leakWhy`). A drop-off without a
written reason is a question without an answer.

**An unproven link has its own drawing.** When two sides obviously belong to the same
story but the CRM does not record the link (the classic case: the form is not
associated with the campaign), use `unproven: true, alert: true`. It is drawn dashed in
amber, with no particles, and the reason written on the line. That beats both bad
alternatives: pretending the link exists, or leaving it out and making the map
meaningless.

## What must always be written on the map

`source` is not decoration; it is what separates a diagnosis from an infographic. It
must say where the numbers came from (portal, object, property, date read), what the
number really means ("reached at least this step" is different from "is in this step
today", and a lifecycle stage is a snapshot of current state, not a flow over time),
and what was left out and why.

When something important could not be measured, prefer a `notice` box to silence.
Readers trust a map more when it admits its own limits.

## Files

- `../../index.html`: the engine, with a demo dataset in the JSON block.
- `../../connectors/hubspot/hubspot_pipeline.py`: deal pipeline to JSON, standard library only.
- `references/data-format.md`: every field of the JSON block, layout and calibration.
- `references/hubspot-queries.md`: ready-made API calls and the traps.
