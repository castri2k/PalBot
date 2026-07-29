# PalBot

A Discord bot for Palworld players: interactive breeding lookups and per-pal
info cards. Data reflects the **Palworld 1.0** release (July 10, 2026).

## Commands

- **`/breed [target] [parent_a] [parent_b]`** — every argument
  autocompletes, and every argument is optional:
  - **`target:`** — see every parent pair that produces that pal.
  - **`parent_a:` + `parent_b:`** — see what those two produce.
  - **one parent only** — the bot asks for the other one.
  - **no arguments** — falls back to the original click-through flow
    ("I have a pal in mind" / "Show me what two pals give me").
- **`/pal <name>`** — autocompletes as you type and shows a full overview:
  types, rarity, base stats, work suitability, partner skill, active skill
  list (power/cooldown/level learned), drops, ranch produce, egg type,
  habitat regions, alpha/boss spawns, where-to-obtain hints, and breeding
  (combi) rank. Includes a "Show breeding combos" button that reuses the
  `/breed` results view.
- **`/path <target> [owned]`** — a multi-step breeding route from the pals
  you already have to one you want: *breed A + B → C, then C + D → target*.
  `owned` is a comma-separated list that autocompletes entry by entry
  (type `Lamball, cat` and it offers `Lamball, Cattiva`). Leave it blank
  and the bot assumes you can catch anything with a wild spawn. Tells you
  when a pal simply can't be bred for — 25 species only ever breed true.
- **`/work <suitability> [min_level]`** — the best pals for a job
  (Mining, Kindling, Handiwork…), highest level first, optionally filtered
  to a minimum level.
- **`/egg <egg_type>`** — which pals can hatch from an egg type, rarest
  first.
- **`/drops <item>`** — which pals drop an item, commonest (easiest to
  farm) first. Pals that also produce the item at a Ranch are marked 🧺.
- **`/compare <pal_a> <pal_b>`** — two pals side by side: stats and work
  suitability with the winner marked, plus what they produce if you breed
  them.

All responses are ephemeral (only visible to the person who ran the
command). Every result embed has a **📤 Share to channel** button that
reposts it publicly — for paginated lists it shares whichever page is on
screen. The shared copy is a plain embed with no buttons.

Interactive views (pagination, filters, search) time out after a few
minutes; a timed-out view greys out its own buttons instead of leaving
live-looking controls that fail with Discord's generic "This interaction
failed." An unexpected error while handling a command or button also gets
a plain-language reply rather than a silent timeout.

### Reading a breeding-pair list

Some pals have a *lot* of valid parent pairs — Felbat has 1172. Two things
keep that usable:

- **Pairs are ranked easiest-first.** The ordering scores each parent by
  rarity, penalises parents that can't be caught in the wild at all (they'd
  need their own breeding step first), and favours "two of the same
  species" pairs since that's only one pal to track down. Page 1 is the
  page you actually want.
- **"Filter by parent"** narrows the list to combos involving a pal you
  already own, and First/Last buttons make the tail reachable.

### How `/path` searches

A breeding step needs *both* parents, so this isn't an ordinary shortest
path — it's a hypergraph, and an edge only becomes usable once both of its
parents are known-reachable. `/path` uses Knuth's generalisation of
Dijkstra to that case: pop the cheapest pal, and relax only those pairings
whose other parent is already settled. Around 42k pairings, a few
milliseconds per query.

The route it returns is short but **not guaranteed shortest**. The search
minimises an *unfolded* recipe tree, which counts a pal used in two places
twice, while the answer you see collapses those duplicates — you keep the
pal, you don't breed it again. Minimising the collapsed step count for
real is NP-hard. Two visible consequences:

- Route length isn't monotone in `owned`: a bigger collection can
  occasionally produce a *longer* route (`tests/test_path.py` pins this
  down deliberately so it isn't mistaken for a regression). Reachability
  is monotone — more pals never makes a target unreachable.
- Very small starting sets give very long routes. Two common pals reach
  Anubis in 51 steps, which is real but not advice anyone wants; the embed
  says so and suggests adding more pals. With a realistic 10–30 pal
  collection the median answer is one to two steps.

## How breeding is calculated (1.0 mechanics)

Two of the same species always breed true — a pair of Incineram Noct
produces Incineram Noct, full stop. That rule sits above everything below.

Every pal has a hidden **Combi Rank**. Given two parents, the target rank
is `floor((rankA + rankB + 1) / 2)`, and the resulting pal is whichever pal
has the closest Combi Rank to that target. Exact ties are broken toward the
**higher** Combi Rank — this matches a specific verified in-game example
(Turtacle 2410 + Aegidron 30 → target 1220, tied between Quivern 1210 and
Nitemary 1230, real result Nitemary) and is what `tests/test_breeding.py`
pins down as a regression check. Some pre-1.0 guides claim ties instead go
to the lower Paldeck index — the data source flags that as unconfirmed for
1.0, so treat exact ties as the least certain part of this engine.

A fixed set of "special breeding combinations" (e.g. Relaxaurus + Sparkit →
Relaxaurus Lux, or species only obtainable by pairing two of themselves)
override the formula and always take priority. See `palbot/breeding.py`.

## Data source

`data/pals.json` and `data/breeding_overrides.json` are generated by
`scripts/build_data.py` from
[beliarance/palworld-kb](https://github.com/beliarance/palworld-kb), a
community knowledge base scraped from paldb.cc and palworld.wiki.gg and
actively maintained for the 1.0 release. No LICENSE file is published for
that repo; this project only vendors the underlying game facts (stats,
ranks, drop/skill tables) for a non-commercial fan tool, the same norm most
Palworld companion apps and wikis operate under. The bot reads only the
local JSON files at runtime — no external service calls.

To refresh the data (e.g. after a future game update):

```bash
python scripts/build_data.py
```

Limited-time crossover event pals (no real Paldeck number, e.g. the
Terraria collab pals) are skipped automatically.

### Why the data source changed

PalBot originally shipped on a pre-1.0 dataset (`blaynem/paldex`, last
updated Jan 2024) that was also missing skills/drops entirely. Both gaps
are now fixed: the current source is post-1.0 and includes full skill and
drop data. This was a substantial jump, not just new pals — 1.0 rebalanced
existing pals too (e.g. Lamball's Combi Rank moved from 1470 to 3050,
Anubis's Mining suitability went from Lv3 to Lv6), so both the roster
**and** the numbers on returning pals changed.

| | Pre-1.0 data (previous) | 1.0 data (current) |
|---|---|---|
| Total pals | 137 | 288 (204 base + 84 variants) |
| Special breeding combos | 61 | 107 |
| Breeding formula | `round((rankA + rankB) / 2)`, ties → lowest index | `floor((rankA + rankB + 1) / 2)`, ties → highest rank |

## Setup

1. Create a Discord application and bot at the
   [Discord Developer Portal](https://discord.com/developers/applications),
   then copy its token.
2. Under **OAuth2 → URL Generator**, select the `bot` and
   `applications.commands` scopes (bot permissions: at least
   "Send Messages" and "Use Slash Commands"), and use the generated URL to
   invite it to your server.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and fill in `DISCORD_TOKEN`. Optionally
   set `GUILD_ID` to your test server's numeric ID for near-instant command
   sync during development (global sync can take up to an hour to
   propagate); leave it blank to sync globally.
5. Run the bot:

   ```bash
   python bot.py
   ```

## Tests

```bash
pip install pytest
pytest
```

## Known limitations

- No hosting/deployment setup yet — this covers running the bot locally.
- No flavor-text descriptions, item drop rates/quantities, or price — the
  current data source doesn't track these (the previous source had some
  of them, but for pre-1.0 content only). `/pal` simply omits the
  description when there isn't one rather than printing a placeholder.
- Pal thumbnails are hotlinked from palworld.wiki.gg (one of the
  dataset's own sources) by its `Special:FilePath/<Name>_icon.png`
  naming convention, since the dataset carries no image data. If a name
  ever stops matching the wiki's file name, that embed just renders
  without a thumbnail.
- The easiest-first pair ranking is a heuristic built from rarity and
  catchability, not an in-game difficulty stat — it's meant to float
  reachable combos to the top, not to be exact.
- `/path` returns a short route, not a provably shortest one — see above.
- `/path`'s `owned` list stops offering autocomplete suggestions past
  ~100 characters (roughly ten pals), which is Discord's cap on the value
  of a single suggestion. Longer lists still work if you type or paste
  them.
- No "signature" passive skills or numeric Support stat — 1.0's data
  doesn't expose per-species fixed passives the way the old source did; a
  small number of pals (24/288) have a special "base support" ability
  instead, which isn't currently surfaced in `/pal`.
- The tie-break direction on exact Combi Rank ties is the least certain
  part of the breeding engine — see above.
