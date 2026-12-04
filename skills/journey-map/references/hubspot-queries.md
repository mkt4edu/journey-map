# HubSpot queries

Two routes: the **MCP connector** (fast, no credentials to handle, limited scope) and
the **v3 API** with a private app token (everything, but one token per portal).

Rule of thumb: start with the connector. When it answers *"requires additional
permissions"*, go to the API. Never replace missing data with an estimate.

```bash
curl -s -H "Authorization: Bearer $HUBSPOT_TOKEN" https://api.hubapi.com/account-info/v3/details
```

A valid token with a missing scope returns **403 "hasn't been granted all required
scopes"**; an invalid token returns **401**. The difference saves time: 403 means the
key is fine and a checkbox is missing.

Scopes this skill uses: `crm.objects.contacts.read`, `crm.objects.deals.read`,
`crm.schemas.deals.read`, `crm.objects.owners.read`, `sales-email-read`,
`marketing.campaigns.read`, `marketing-email`, `business-intelligence`, `forms`,
`automation`.

## 1. Survey the ground

```
GET  /crm/v3/pipelines/deals          → pipelines and stages, in funnel order
POST /crm/v3/objects/deals/search     → count per pipeline (limit 1, read `total`)
GET  /crm/v3/properties/deals         → do hs_v2_date_entered_* exist?
GET  /crm/v3/schemas                  → custom objects
```

Pick the pipeline with **movement between stages**, not the one with most records.

## 2. Stage history

The normal route is `hs_v2_date_entered_<stageId>`: note the `v2`, and note it is the
**stage id**, not its label. "Reached at least stage N" = entered it or any later
stage.

**When those properties are missing**, use the raw history, which always exists:

```
POST /crm/v3/objects/deals/batch/read
{ "properties": ["dealstage","createdate"],
  "propertiesWithHistory": ["dealstage"],
  "inputs": [{"id":"..."}] }
```

It returns every change with `timestamp`, `value` and `sourceType`
(AUTOMATION_PLATFORM, CRM_UI, INTEGRATION). It is better than the aggregated
properties: it gives the **real sequence**, including skipped and backward moves.

**This batch limit is 50, not 100.** With 100 it returns 400, and if your code
swallows the error you end up with a handful of records and do not notice.

Keep the lost stage out of the cumulative chain: a deal lost in the first call entered
"lost" without passing the rest, and counting it inflates every earlier stage. Treat
it as a separate exit.

Portals often keep "lost-like" stages open ("No interest", "No-show"). Ask, and treat
them as lost (`--lost` in the connector).

## 3. Where touches live

```
POST /crm/v3/objects/{calls|notes|tasks|communications|meetings}/search   → volume
POST /crm/v4/associations/contacts/{object}/batch/read                     → who touched whom
POST /crm/v3/objects/{object}/batch/read                                   → date and channel
GET  /email/public/v1/events                                               → email, per contact
```

**Count per period, not only in total.** A portal can hold 100,000 calls and have
none in the year you are mapping. The total misleads; the time series does not.

| touch | where to look |
|---|---|
| call | `calls` · `hs_call_status` separates answered from no answer |
| AI agent | often lands in `notes`; identify it by a pattern in the body (bot name, `Agent:`) |
| WhatsApp | `communications` with `hs_communication_channel_type = WHATS_APP`, **or** `notes`, **or** outside HubSpot |
| task | `tasks` · `hs_task_type = CALL` |
| email | `/email/public/v1/events` (per contact) or `/marketing/v3/emails/statistics/list` (aggregate) |

WhatsApp varies the most between portals. Find where it is before concluding it does
not exist, and if it is outside the CRM, say so in the map's `notice`.

**`hs_timestamp` can be empty.** Fall back to `hs_createdate` when dating a touch, or
the attribution silently drops everything without the field.

## 4. Contacts, source and lifecycle

`hs_analytics_source` gives the source; `first_conversion_event_name` and
`recent_conversion_event_name` say which form brought the person. That is often where
you discover that the real capture happens in another system.

Watch the unit: one contact can have several deals. If deals outnumber contacts, say
so on the label ("6,422 deals · 1.4 per contact") instead of letting the reader think
conversion went over 100%.

## 5. Campaign

The inventory comes from the `CAMPAIGN` object's own counters:
`hs_landing_pages_count`, `hs_marketing_emails_count`, `hs_form_count`,
`hs_automation_platform_flows_count`. Budget and spend live in
`hs_spend_items_sum_amount` and `hs_budget_items_sum_amount`: empty means **there is
no cost per lead or ROAS**, and the map says so.

```
GET /marketing/v3/campaigns/{guid}/reports/metrics        → sessions, new and influenced contacts
GET /marketing/v3/campaigns/{guid}/assets/MARKETING_EMAIL → the emails, by name
GET /marketing/v3/emails/{id}                             → state: AUTOMATED, DRAFT, PUBLISHED
GET /marketing/v3/emails/statistics/list                  → sent, delivered, opened, clicked
```

**An email counter measures a folder, not effort.** Check each email's `state`: often
half are drafts, tests or clones created after the campaign ended. Separating what was
sent from what never went out is frequently the strongest finding.

## 6. Traps

- **`emailIds` is a repeated parameter**, not a comma string: `emailIds=1,2,3` returns
  400; `emailIds=1&emailIds=2` works.
- **`startTimestamp` in `/emails/statistics/list` is ISO 8601**, not epoch ms.
- **Email statistics without `emailIds` cover the whole portal**, not the campaign.
- **Search pagination:** `limit` max 100, ceiling of 10,000 results per query. Follow
  `paging.next.after` to the end, check `total`, and split the date window when a
  query would pass 10,000.
- **A stage with a GUID id may have no date-entered property.** Without history, it
  cannot enter the cumulative chain; say so on the map.
- **Deals skip stages.** "Entered stage X" counts are not monotonic; only the
  cumulative is.
- **`closedate` is not on every deal.** Filtering by it silently drops records.
  Compare with the unfiltered count and report the difference.
- **"Won" is not "won today".** "Entered closed-won" and "is in closed-won" differ,
  because deals get reopened. Say which one you used.
- **The swallowed error is the worst of all.** If a request helper returns an error
  dictionary instead of raising, print it and stop the loop. A batch that fails
  silently becomes a plausible, wrong number, and a plausible wrong number is the one
  result this skill must never produce.
