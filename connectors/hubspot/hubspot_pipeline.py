#!/usr/bin/env python3
"""
HubSpot deal pipeline -> Journey Map JSON.

Reads one deal pipeline with the HubSpot CRM API and writes a journey file that
index.html can draw, in three layers:

  1. sources  where each deal came from (Original Traffic Source)
  2. journey  one box per stage, "reached at least this stage", won and lost exits,
              whatever is still open shown as drop-off
  3. touches  for one move forward (by default the first one), the LAST touch
              recorded between entering the previous stage and entering the next:
              call, email, meeting, note, WhatsApp... or "no recorded touch"

Volumes are split per creation year so the page can filter by period.
Standard library only. Your token never leaves your machine except to call
api.hubapi.com.

    export HUBSPOT_TOKEN=pat-...                        # private app token, scopes below
    python3 hubspot_pipeline.py                         # lists pipelines
    python3 hubspot_pipeline.py --pipeline default --since 2024 --html my-pipeline.html
    python3 hubspot_pipeline.py --pipeline default --touch-at "Demo scheduled" --out map.json

Scopes: crm.objects.deals.read, crm.schemas.deals.read, and for touches
crm.objects.contacts.read, sales-email-read (emails) plus read access to calls,
meetings, notes and communications.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

API = "https://api.hubapi.com"
SEARCH_CAP = 9_900          # HubSpot search stops at 10,000 results per query
ENGINE = pathlib.Path(__file__).resolve().parents[2] / "index.html"
TOUCH_TYPES = ["calls", "emails", "meetings", "notes", "communications"]

TEXT = {
    "en": {
        "won": "Closed won", "lost": "Closed lost", "stage": "deal stage", "kind_won": "customer",
        "open": "still open here", "created": "Created in", "deals": "Deals", "win": "Created → won",
        "revenue": "Won amount", "loop": "Live count", "flow": "moving to the next stage",
        "leak": "still open", "lg_won": "won", "lg_lost": "lost",
        "kind_src": "original source", "kind_touch": "last touch before", "band_src": "where they came from",
        "band_touch": "what came right before “{stage}”",
        "src": {"ORGANIC_SEARCH": "Organic search", "PAID_SEARCH": "Paid search", "EMAIL_MARKETING": "Email marketing",
                "SOCIAL_MEDIA": "Organic social", "REFERRALS": "Referrals", "OTHER_CAMPAIGNS": "Other campaigns",
                "DIRECT_TRAFFIC": "Direct traffic", "OFFLINE": "Offline sources", "PAID_SOCIAL": "Paid social",
                "AI_REFERRALS": "AI referrals", "": "Unknown source", "_other": "Other sources"},
        "touch": {"calls": "Call", "emails": "Email", "meetings": "Meeting", "notes": "Note", "WHATS_APP": "WhatsApp",
                  "SMS": "SMS", "LINKEDIN_MESSAGE": "LinkedIn message", "communications": "Message",
                  "_none": "No recorded touch", "_nodate": "Stage date missing"},
        "source": ("Real data from HubSpot portal **{portal}**, deal pipeline **{pipeline}**, read on {date}. "
                   "{n} deals created from {since}. A box counts deals that **reached at least** that stage "
                   "(entered it or any later open stage); a won deal counts as having passed every open stage. "
                   "Stage history comes from {how}. Won and lost use the deal's **current** stage. "
                   "Sources use the deal's `hs_analytics_source`."),
        "touch_rule": (" Touches: for each deal that reached **{stage}**, the last call, email, meeting, note or "
                       "message associated with the deal and dated after it entered **{prev}** and up to when it "
                       "entered **{stage}**."),
        "coverage": ("**{pct}% of the moves into “{stage}” had a recorded touch right before them.** "
                     "{none} of {total} had none: either nobody touched them, or the touch happened outside the CRM."),
    },
    "pt": {
        "won": "Ganho", "lost": "Perdido", "stage": "etapa do negócio", "kind_won": "cliente",
        "open": "ainda abertos aqui", "created": "Criados em", "deals": "Negócios", "win": "Criado → ganho",
        "revenue": "Valor ganho", "loop": "Contador ao vivo", "flow": "avançando de etapa",
        "leak": "ainda aberto", "lg_won": "ganho", "lg_lost": "perdido",
        "kind_src": "fonte original", "kind_touch": "último toque antes", "band_src": "de onde vieram",
        "band_touch": "o que veio logo antes de “{stage}”",
        "src": {"ORGANIC_SEARCH": "Busca orgânica", "PAID_SEARCH": "Busca paga", "EMAIL_MARKETING": "E-mail marketing",
                "SOCIAL_MEDIA": "Social orgânico", "REFERRALS": "Indicações", "OTHER_CAMPAIGNS": "Outras campanhas",
                "DIRECT_TRAFFIC": "Tráfego direto", "OFFLINE": "Fontes offline", "PAID_SOCIAL": "Social pago",
                "AI_REFERRALS": "Indicação de IA", "": "Fonte não informada", "_other": "Outras fontes"},
        "touch": {"calls": "Ligação", "emails": "E-mail", "meetings": "Reunião", "notes": "Nota", "WHATS_APP": "WhatsApp",
                  "SMS": "SMS", "LINKEDIN_MESSAGE": "LinkedIn", "communications": "Mensagem",
                  "_none": "Sem toque registrado", "_nodate": "Sem data de etapa"},
        "source": ("Dados reais do portal HubSpot **{portal}**, pipeline de negócios **{pipeline}**, lidos em {date}. "
                   "{n} negócios criados desde {since}. Cada caixa conta os negócios que **chegaram pelo menos** "
                   "àquela etapa (entraram nela ou numa etapa aberta posterior); negócio ganho conta como tendo "
                   "passado por todas as etapas abertas. Histórico de etapa: {how}. Ganho e perdido usam a etapa "
                   "**atual** do negócio. Fonte: `hs_analytics_source` do negócio."),
        "touch_rule": (" Toques: para cada negócio que chegou a **{stage}**, a última ligação, e-mail, reunião, nota "
                       "ou mensagem associada ao negócio, com data depois da entrada em **{prev}** e até a entrada "
                       "em **{stage}**."),
        "coverage": ("**{pct}% dos avanços para “{stage}” tiveram um toque registrado logo antes.** "
                     "{none} de {total} não tiveram: ou ninguém tocou, ou o toque aconteceu fora do CRM."),
    },
}
ICON = {"calls": "phone", "emails": "mail", "meetings": "calendar", "notes": "doc", "WHATS_APP": "chat",
        "SMS": "chat", "LINKEDIN_MESSAGE": "social", "communications": "chat", "_none": "quest", "_nodate": "quest",
        "ORGANIC_SEARCH": "search", "PAID_SEARCH": "ads", "PAID_SOCIAL": "ads", "SOCIAL_MEDIA": "social",
        "EMAIL_MARKETING": "mail", "REFERRALS": "ref", "AI_REFERRALS": "ai", "DIRECT_TRAFFIC": "globe",
        "OFFLINE": "db", "OTHER_CAMPAIGNS": "flow", "": "quest", "_other": "flow"}


class HubSpot:
    def __init__(self, token):
        self.token = token

    def call(self, method, path, body=None):
        """One request with retry on 429/5xx. Errors are raised, never swallowed:
        a batch that fails silently turns into a plausible, wrong number."""
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(6):
            req = urllib.request.Request(API + path, data=data, method=method, headers={
                "Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read() or b"{}")
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                detail = e.read().decode(errors="replace")[:400]
                hint = {401: "token is invalid or expired",
                        403: "token is valid but a scope is missing (see the scopes at the top of this file)"}.get(e.code, "")
                raise SystemExit(f"HubSpot {method} {path} -> HTTP {e.code} {hint}\n{detail}")
        raise SystemExit(f"HubSpot {method} {path}: too many retries")


def when(value):
    """HubSpot dates arrive as ISO strings or epoch milliseconds."""
    if not value:
        return None
    s = str(value)
    if s.isdigit():
        return dt.datetime.fromtimestamp(int(s) / 1000, dt.timezone.utc)
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def pick_pipeline(hs, wanted):
    pipelines = hs.call("GET", "/crm/v3/pipelines/deals")["results"]
    if not wanted:
        print("Deal pipelines in this portal (pass one with --pipeline):\n")
        for p in pipelines:
            total = hs.call("POST", "/crm/v3/objects/deals/search", {
                "filterGroups": [{"filters": [{"propertyName": "pipeline", "operator": "EQ", "value": p["id"]}]}],
                "limit": 1})["total"]
            print(f"  {p['id']:<14} {total:>7} deals   {p['label']}")
        print("\nPick the one with movement between stages, not the one with the most records.")
        raise SystemExit(0)
    for p in pipelines:
        if wanted in (p["id"], p["label"]):
            return p
    raise SystemExit(f"Pipeline '{wanted}' not found. Run without --pipeline to list them.")


def search_deals(hs, pipeline_id, start, end, props):
    """All deals of a pipeline created in [start, end). Splits the window in half
    whenever it would hit the 10k search ceiling."""
    body = lambda after=None: {
        "filterGroups": [{"filters": [
            {"propertyName": "pipeline", "operator": "EQ", "value": pipeline_id},
            {"propertyName": "createdate", "operator": "GTE", "value": str(int(start.timestamp() * 1000))},
            {"propertyName": "createdate", "operator": "LT", "value": str(int(end.timestamp() * 1000))}]}],
        "properties": props, "limit": 100, **({"after": after} if after else {})}
    first = hs.call("POST", "/crm/v3/objects/deals/search", body())
    if first["total"] > SEARCH_CAP and (end - start) > dt.timedelta(days=1):
        mid = start + (end - start) / 2
        return search_deals(hs, pipeline_id, start, mid, props) + search_deals(hs, pipeline_id, mid, end, props)
    out, page = list(first["results"]), first
    while page.get("paging", {}).get("next"):
        page = hs.call("POST", "/crm/v3/objects/deals/search", body(page["paging"]["next"]["after"]))
        out += page["results"]
    if len(out) != first["total"]:
        raise SystemExit(f"Expected {first['total']} deals between {start:%Y-%m-%d} and {end:%Y-%m-%d}, got {len(out)}.")
    return out


def stage_history(hs, ids):
    """Fallback when hs_v2_date_entered_* is missing: the raw dealstage history,
    as {deal: {stage: first time it entered}}. The batch limit here is 50, not 100;
    100 returns HTTP 400."""
    seen = {}
    for i in range(0, len(ids), 50):
        res = hs.call("POST", "/crm/v3/objects/deals/batch/read", {
            "properties": ["dealstage"], "propertiesWithHistory": ["dealstage"],
            "inputs": [{"id": x} for x in ids[i:i + 50]]})
        for r in res["results"]:
            entered = {}
            for h in (r.get("propertiesWithHistory") or {}).get("dealstage", []):
                t = when(h.get("timestamp"))
                if h.get("value") and t and (h["value"] not in entered or t < entered[h["value"]]):
                    entered[h["value"]] = t
            seen[r["id"]] = entered
        print(f"  stage history {min(i + 50, len(ids))}/{len(ids)}", file=sys.stderr, end="\r")
    print(file=sys.stderr)
    return seen


def touches_of(hs, deal_ids):
    """Every engagement associated with these deals, as {deal: [(time, channel)]}."""
    links, out = {}, {d: [] for d in deal_ids}
    for kind in TOUCH_TYPES:
        for i in range(0, len(deal_ids), 100):
            res = hs.call("POST", f"/crm/v4/associations/deals/{kind}/batch/read",
                          {"inputs": [{"id": d} for d in deal_ids[i:i + 100]]})
            for r in res.get("results", []):
                for to in r.get("to", []):
                    links.setdefault((kind, str(to["toObjectId"])), set()).add(str(r["from"]["id"]))
    for kind in TOUCH_TYPES:
        ids = sorted({obj for (k, obj) in links if k == kind})
        props = ["hs_timestamp", "hs_createdate"] + (["hs_communication_channel_type"] if kind == "communications" else [])
        for i in range(0, len(ids), 100):
            res = hs.call("POST", f"/crm/v3/objects/{kind}/batch/read",
                          {"properties": props, "inputs": [{"id": x} for x in ids[i:i + 100]]})
            for r in res.get("results", []):
                p = r["properties"]
                t = when(p.get("hs_timestamp")) or when(p.get("hs_createdate"))   # hs_timestamp can be empty
                channel = (p.get("hs_communication_channel_type") or kind) if kind == "communications" else kind
                if t:
                    for d in links[(kind, r["id"])]:
                        out[d].append((t, channel))
        print(f"  {kind}: {len(ids)}", file=sys.stderr)
    return out


def build(args):
    token = os.environ.get("HUBSPOT_TOKEN")
    if args.token_file:
        token = pathlib.Path(args.token_file).expanduser().read_text().strip()
    if not token:
        raise SystemExit("Set HUBSPOT_TOKEN (a private app token) or pass --token-file.")
    T = TEXT[args.lang]
    hs = HubSpot(token)
    portal = hs.call("GET", "/account-info/v3/details").get("portalId", "?")
    pipe = pick_pipeline(hs, args.pipeline)

    stages = sorted(pipe["stages"], key=lambda s: s["displayOrder"])
    closed = lambda s: str(s.get("metadata", {}).get("isClosed", "false")).lower() == "true"
    prob = lambda s: float(s.get("metadata", {}).get("probability") or 0)
    # stages the portal left open but that mean "lost" (e.g. "No interest"): --lost
    extra_lost = {x.strip().lower() for x in (args.lost or "").split(",") if x.strip()}
    is_lost = lambda s: (closed(s) and prob(s) < 1) or s["id"].lower() in extra_lost or s["label"].lower() in extra_lost
    open_st = [s for s in stages if not closed(s) and not is_lost(s)]
    won_ids = {s["id"] for s in stages if closed(s) and prob(s) >= 1}
    lost_ids = {s["id"] for s in stages if is_lost(s)}
    if not open_st or not won_ids:
        raise SystemExit("This pipeline needs at least one open stage and one closed-won stage.")
    k = len(open_st)
    idx = {s["id"]: i for i, s in enumerate(open_st)}

    # which move forward gets the touch layer: into stage t, from stage t-1
    t_at = None
    if not args.no_touches and k > 1:
        t_at = 1
        if args.touch_at:
            match = [i for i, s in enumerate(open_st) if args.touch_at in (s["id"], s["label"])]
            if not match or match[0] == 0:
                raise SystemExit(f"--touch-at must name an open stage after the first one. Open stages: "
                                 + ", ".join(s["label"] for s in open_st))
            t_at = match[0]

    existing = {p["name"] for p in hs.call("GET", "/crm/v3/properties/deals")["results"]}
    entered_prop = {s["id"]: f"hs_v2_date_entered_{s['id']}" for s in stages}
    have_all = all(entered_prop[s["id"]] in existing for s in open_st) and not args.history
    props = ["dealstage", "createdate", "amount", "hs_analytics_source"] + \
            [p for p in entered_prop.values() if p in existing]

    now = dt.datetime.now(dt.timezone.utc)
    years = list(range(args.since, now.year + 1))
    start = dt.datetime(args.since, 1, 1, tzinfo=dt.timezone.utc)
    print(f"Reading deals of '{pipe['label']}' created since {args.since}...", file=sys.stderr)
    deals = [d for d in search_deals(hs, pipe["id"], start, now + dt.timedelta(days=1), props)
             if int(d["properties"]["createdate"][:4]) in years]
    print(f"  {len(deals)} deals", file=sys.stderr)
    history = None if have_all else stage_history(hs, [d["id"] for d in deals])

    zero = lambda: [0] * len(years)
    reach = [zero() for _ in range(k)]
    lost_from = [zero() for _ in range(k)]
    won, won_amt = zero(), zero()
    by_source, moved = {}, []                 # moved: deals that made the touch move

    for d in deals:
        p = d["properties"]
        yi = years.index(int(p["createdate"][:4]))
        cur = p.get("dealstage")
        if history is not None:
            dates = dict(history.get(d["id"], {}))
        else:
            dates = {sid: when(p.get(prop)) for sid, prop in entered_prop.items() if p.get(prop)}
        visited = set(dates) | {cur}
        furthest = max([idx[s] for s in visited if s in idx], default=0)
        if cur in won_ids:
            furthest = k - 1                      # won = passed every open stage
            won[yi] += 1
            won_amt[yi] += float(p.get("amount") or 0)
        for i in range(furthest + 1):
            reach[i][yi] += 1
        if cur in lost_ids:
            lost_from[furthest][yi] += 1
        by_source.setdefault(p.get("hs_analytics_source") or "", zero())[yi] += 1
        if t_at is not None and furthest >= t_at:
            # interval (entered t-1, entered t]. A deal that skipped t enters it at its next stage.
            a = dates.get(open_st[t_at - 1]["id"]) or when(p["createdate"])
            later = [dates[s["id"]] for s in open_st[t_at:] if dates.get(s["id"])] + \
                    [dates[s] for s in won_ids if dates.get(s)]
            b = dates.get(open_st[t_at]["id"]) or (min(later) if later else None)
            moved.append((d["id"], yi, a, b))

    series = {f"r{i}": reach[i] for i in range(k)}
    series.update({f"l{i}": lost_from[i] for i in range(k)})
    series["won"] = won

    # ---- sources: the largest ones, the rest grouped ----
    src_keys = []
    if not args.no_sources:
        ranked = sorted(by_source, key=lambda s: -sum(by_source[s]))
        keep, rest = ranked[:args.max_sources], ranked[args.max_sources:]
        if rest:
            by_source["_other"] = [sum(by_source[s][i] for s in rest) for i in range(len(years))]
            keep.append("_other")
        for s in keep:
            series[f"src_{s or 'unknown'}"] = by_source[s]
        src_keys = keep
        assert sum(sum(by_source[s]) for s in keep) == sum(reach[0]), "sources do not add up to the first stage"

    # ---- touches: last touch in the interval ----
    touch_keys, coverage = [], None
    if t_at is not None and moved:
        print(f"Reading touches for {len(moved)} moves into '{open_st[t_at]['label']}'...", file=sys.stderr)
        tl = touches_of(hs, [m[0] for m in moved])
        by_touch = {}
        for deal_id, yi, a, b in moved:
            if b is None:
                key = "_nodate"
            else:
                inside = [(t, c) for t, c in tl.get(deal_id, []) if (a is None or t > a) and t <= b]
                key = max(inside)[1] if inside else "_none"
            by_touch.setdefault(key, zero())[yi] += 1
        touch_keys = sorted(by_touch, key=lambda c: (c.startswith("_"), -sum(by_touch[c])))
        for c in touch_keys:
            series[f"t_{c}"] = by_touch[c]
        assert sum(sum(v) for v in by_touch.values()) == sum(reach[t_at]), "touches do not add up to the stage"
        total = sum(reach[t_at])
        none = sum(by_touch.get("_none", [0]))
        coverage = T["coverage"].format(pct=round(100 * (total - none) / total) if total else 0,
                                        stage=open_st[t_at]["label"], none=none, total=total)

    # ---- layout: columns, wrapped every --per-row columns ----
    cols = []                                   # each column: list of node dicts
    if src_keys:
        cols.append([{"id": f"src_{s or 'unknown'}", "name": T["src"].get(s, s.replace("_", " ").title()),
                      "kind": T["kind_src"], "icon": ICON.get(s, "globe"), "s": f"src_{s or 'unknown'}"} for s in src_keys])
    for i, s in enumerate(open_st):
        if i == t_at and touch_keys:
            cols.append([{"id": f"t_{c}", "name": T["touch"].get(c, c.replace("_", " ").title()),
                          "kind": T["kind_touch"], "icon": ICON.get(c, "chat"), "type": "touch"} for c in touch_keys])
        n = {"id": f"s{i}", "name": s["label"], "kind": T["stage"], "icon": "deal" if i else "user"}
        if i == 0:
            n["type"] = "hub"
            if not src_keys:
                n["s"] = "r0"
        cols.append([n])
    cols.append([{"id": "won", "name": T["won"], "kind": T["kind_won"], "icon": "money", "type": "won", "valueSeries": "won"}])

    per = max(2, args.per_row)
    tallest = max(len(c) for c in cols)
    row_h = max(300, tallest * 110 + 150)
    col_of = {}
    for c, col in enumerate(cols):
        x, y0 = (c % per) * 300, (c // per) * row_h
        for j, n in enumerate(col):
            n["x"], n["y"] = x, round(y0 + (j - (len(col) - 1) / 2) * 110)
            col_of[n["id"]] = c
    nodes = [n for col in cols for n in col]

    edges = []
    def link(a, b, **extra):
        wrap = col_of[a] // per != col_of[b] // per
        edges.append({"from": a, "to": b, **({"sideOut": "b", "sideIn": "t"} if wrap else {}), **extra})
    for s in src_keys:
        link(f"src_{s or 'unknown'}", "s0", s=f"src_{s or 'unknown'}")
    for i in range(1, k):
        if i == t_at and touch_keys:
            for c in touch_keys:
                link(f"s{i - 1}", f"t_{c}", s=f"t_{c}")
                link(f"t_{c}", f"s{i}", s=f"t_{c}")
        else:
            link(f"s{i - 1}", f"s{i}", s=f"r{i}")
    link(f"s{k - 1}", "won", s="won", won=True)
    if lost_ids and any(sum(v) for v in lost_from):
        right = max(n["x"] for n in nodes)
        nodes.append({"id": "lost", "name": T["lost"], "kind": T["stage"], "icon": "x",
                      "x": right, "y": max(n["y"] for n in nodes) + 190, "type": "lost"})
        for i in range(k):
            if sum(lost_from[i]):
                edges.append({"from": f"s{i}", "to": "lost", "s": f"l{i}", "lost": True, "sideOut": "b", "sideIn": "t"})

    # a dashed band around the source column and the touch column
    bands = []
    stacks = []
    if src_keys:
        stacks.append((f"src_{src_keys[0] or 'unknown'}", T["band_src"]))
    if touch_keys:
        stacks.append((f"t_{touch_keys[0]}", T["band_touch"].format(stage=open_st[t_at]["label"])))
    for first_id, label in stacks:
        col = cols[col_of[first_id]]
        y0, y1 = min(n["y"] for n in col), max(n["y"] for n in col)
        bands.append({"x": col[0]["x"] - 26, "y": y0 - 46, "w": 226, "h": y1 - y0 + 152, "t": label})

    how = ("the hs_v2_date_entered_* properties" if history is None else "the dealstage property history")
    if args.lang == "pt":
        how = "propriedades hs_v2_date_entered_*" if history is None else "histórico da propriedade dealstage"
    source = T["source"].format(portal=portal, pipeline=pipe["label"], date=now.strftime("%Y-%m-%d"),
                                n=len(deals), since=args.since, how=how)
    if touch_keys:
        source += T["touch_rule"].format(stage=open_st[t_at]["label"], prev=open_st[t_at - 1]["label"])
    kpis = [{"label": T["deals"], "value": "in:s0"},
            {"label": T["won"], "value": "in:won", "tone": "pos"},
            {"label": T["win"], "value": "rate:won/s0", "tone": "accent"},
            {"label": T["revenue"], "value": "money:won", "tone": "pos"},
            {"label": T["loop"], "value": "live", "tone": "pos"}]
    return {
        "lang": args.lang,
        "currency": args.currency,
        "title": pipe["label"],
        "subtitle": f"hubspot {portal}",
        "source": source,
        "notice": coverage or "",
        "periods": years,
        "periodLabel": T["created"],
        "series": series,
        "values": {"won": [round(v) for v in won_amt]},
        "nodes": nodes,
        "edges": edges,
        "leakWhy": {f"s{i}": T["open"] for i in range(k)},
        "bands": bands,
        "legend": [["#FC019B", T["flow"]], ["#AFAFAF", T["leak"]], ["#10B981", T["lg_won"]], ["#EF4444", T["lg_lost"]]],
        "kpis": kpis,
        "tuning": {"lineScale": 19 if len(deals) > 2000 else 6, "flowGain": 0.05 if len(deals) > 500 else 0.09},
    }


def main():
    ap = argparse.ArgumentParser(description="HubSpot deal pipeline -> Journey Map JSON (sources, stages, touches)")
    ap.add_argument("--pipeline", help="pipeline id or label (omit to list them)")
    ap.add_argument("--since", type=int, default=dt.date.today().year - 2, help="first creation year (default: two years ago)")
    ap.add_argument("--lang", choices=["en", "pt"], default="en")
    ap.add_argument("--currency", default="USD", help="ISO code for amounts, e.g. USD, BRL, EUR")
    ap.add_argument("--lost", help='comma-separated stage labels or ids that mean "lost" although the portal keeps them open')
    ap.add_argument("--touch-at", help="stage (label or id) whose arrival gets the touch layer; default: the second open stage")
    ap.add_argument("--no-touches", action="store_true", help="skip the touch layer (faster, fewer scopes)")
    ap.add_argument("--no-sources", action="store_true", help="skip the source layer")
    ap.add_argument("--max-sources", type=int, default=5, help="sources shown before grouping the rest (default 5)")
    ap.add_argument("--per-row", type=int, default=7, help="columns per row before wrapping (default 7)")
    ap.add_argument("--history", action="store_true", help="always use dealstage history (slower, follows backward moves)")
    ap.add_argument("--token-file", help="read the token from a file instead of HUBSPOT_TOKEN")
    ap.add_argument("--out", help="write the journey JSON here (default: stdout)")
    ap.add_argument("--html", help="also write a standalone HTML map here")
    args = ap.parse_args()

    data = build(args)
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    elif not args.html:
        print(text)
    if args.html:
        html = ENGINE.read_text(encoding="utf-8")
        a = html.index('<script type="application/json" id="journey-data">') + len('<script type="application/json" id="journey-data">')
        b = html.index("</script>", a)
        html = html[:a] + "\n" + text.replace("</", "<\\/") + "\n" + html[b:]
        pathlib.Path(args.html).write_text(html, encoding="utf-8")
        print(f"wrote {args.html}", file=sys.stderr)


if __name__ == "__main__":
    main()
