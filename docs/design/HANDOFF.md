# Donor Compass call list: design handoff

## Goal

Redesign the call-list widget so the food bank's CEO and development staff can see, in under a minute, who to contact this week, why, and who owns each call. The widget appears inside a Claude Desktop chat when someone asks "show me the call list".

The current widget works end to end. This brief is about how it looks and reads, not about the data behind it.

## Files in this folder

| File | What it is |
|---|---|
| `current-call-list.html` | The page we ship today, exactly as the server serves it, minus the 540 KB runtime it inlines at `/*__EXT_APPS_BUNDLE__*/` |
| `preview.html` | The same page with sample data built in. Open it in any browser. Add `?theme=dark` for dark mode. Clicking a donor opens the detail panel, which always shows C106401's history as a stand-in |
| `current-list.jpg`, `current-detail.jpg` | Screenshots of the list and of an opened donor |
| `sample-call-list.json` | The full payload the list receives: 25 donors from the sample data |
| `sample-donor.json` | The payload one donor's detail receives |

All data here is invented sample data from the hackathon repo.

## Who uses it, and for what

- **CEO.** Already calls major donors personally. Wants the short list of people worth a call this week and one line on why. Doesn't want to read tables.
- **Development Director and Donor Relations.** Split the calls between them. Need to see what's theirs and what nobody owns yet.
- **The moment.** It's mid-December, about three weeks before year end. Promises to "give at year end" are the most urgent calls.

Every decision stays with a person. The widget suggests and never acts. Nothing is written back to Raiser's Edge.

## Where it renders, and the hard limits

The widget is an MCP App: one HTML page that Claude Desktop shows in a sandboxed iframe in the chat, under Claude's text reply.

- **One self-contained HTML file.** The sandbox blocks all network access, so there's no CDN, no web fonts, no remote images and no fetch. Use system fonts, or inline fonts and images as data URLs.
- **Plain HTML, CSS and JavaScript.** No build step. Keep the `/*__EXT_APPS_BUNDLE__*/` line in the first `<script type="module">`. The server swaps the official runtime in there.
- **Width is the chat column, about 650 to 760 px.** It must also hold up at about 380 px on mobile. Claude can open it fullscreen if we ask, but the inline card is the main view.
- **Height grows with content.** The runtime reports the page height to Claude. Don't use `100vh` or fixed-height scroll boxes for the main list.
- **Light and dark.** Follow Claude's theme. The current page toggles a `dark` class on `<html>` and keeps every color in CSS custom properties.
- **IDs only, never names.** Donors appear as Raiser's Edge IDs like `C106401`. Staff look up the name and phone number in Raiser's Edge. Don't design slots for names, photos, emails or phone numbers.
- **The `parse()` function in the current page must stay.** Tool results arrive with the JSON as a string inside `structuredContent.result`, and `parse()` unwraps it.

## What the widget can do

| Capability | How | Used today |
|---|---|---|
| Receive the call list | `app.ontoolresult`, once when it opens | Yes |
| Load one donor's history | `app.callServerTool({name: "get_donor", arguments: {constituent_id}})` | Yes, when a row is clicked |
| Follow light or dark | `app.getHostContext().theme`, `app.onhostcontextchanged` | Yes |
| Ask to go fullscreen | `app.requestDisplayMode({mode: "fullscreen"})` | No |
| Put a prompt in the chat box | `app.sendMessage(...)`, for example "Draft a thank-you note for C106401" | No |

## The data

### Call list (`sample-call-list.json`)

- `status.donors`: donors in the database (906). `status.data_as_of`: date of the newest gift in the export (2026-12-08).
- `report`: name of the CSV copy saved for staff. It probably doesn't belong on screen.
- `by_action`: count per suggested action, e.g. `[{label: "call", count: 25}]`.
- `by_reason`: count per reason, e.g. `[{label: "lapsed_holiday_giver", count: 20}, ...]`.
- `donors[]`, already sorted, up to the requested limit (25 by default):
  - `rank`, `constituent_id`, `score` (25 to 125, higher means more reasons fired)
  - `action`: `call`, `visit`, `card` or `email`
  - `reasons`: plain sentences, most important first
  - `reason_ids`: the matching rule IDs, used for filtering
  - `facts`: `constituent_type` (Individual, Household, Business, Foundation), `zip`, `assigned_to` (Donor Relations, Development Director or `unassigned`), `last_gift_date`, `last_gift_amount`, `lifetime_giving` (since 2024 only), `gift_count`, `monthly_status`, `days_since_contact`

### One donor (`sample-donor.json`)

- `facts`: the list facts plus `has_email`, `has_phone`, `first_gift_date`, `largest_gift`, `gave_fy25` / `gave_fy26` / `gave_fy27`, `monthly_amount`, `giving_society`, `volunteer_hours`, `events_count`, `promise_open`, `tour_requested_unmet`, and the ZIP context fields `zip_median_income`, `zip_pct_bachelors`, `zip_median_home_value`.
- The ZIP fields are area-level Census data for the donor's ZIP code, never about the person. They're `null` today, because Jorge's ZIP data isn't loaded yet. Design for both states.
- `recent_gifts[]`: `gift_date`, `amount`, `appeal`, `fund`, `payment_method`, newest first, up to 10.
- `recent_contacts[]`: `date`, `staff_role`, `contact_type`, `outcome`, newest first, up to 10.
- An unknown ID returns `{error: "no donor with ID X"}`.

### Reasons and actions

Sarai owns these rules in `config/ranking.toml` and will keep changing them, so the design must handle any reason ID and any of the four actions.

| Reason ID | Label shown today | Points | Action |
|---|---|---|---|
| `open_promise` | Promised, no gift yet | 50 | call |
| `card_failed` | Monthly card failed | 40 | call |
| `tour_not_given` | Asked for a tour | 30 | call |
| `lapsed_holiday_giver` | Lapsed holiday giver | 25 | call |
| `major_lapsed` | Major donor, lapsed | 20 | visit |
| `new_this_season` | New this season | 15 | card |
| `volunteer_who_gives` | Volunteer who gives | 10 | card |

### States to design

- The normal list, 25 rows.
- A filter that leaves no rows.
- No data loaded yet: `{error: "No donor data is loaded yet. ..."}`.
- Broken ranking rules: `{error: "ranking rules have problems", problems: ["r.when[1]: unknown column ...", ...]}`. Sarai is the one who sees this.
- A donor's detail while loading, loaded, and failed.
- A donor with no gifts or no contacts logged.

## What's weak in the current design

- **The action chip says "call" on all 25 rows.** It carries no information with today's rules.
- **The score means nothing to staff.** "Score 125" plus a grey bar is internal ranking detail.
- **Only the first reason is shown.** The rest hide behind "+3 more reasons".
- **Ownership is buried.** `assigned_to` only appears in the detail panel. Seven of the 25 donors are unassigned, and that's the CEO's first question.
- **No sense of urgency.** Nothing points out the year-end promises or that about three weeks are left.
- **Rows look alike.** With IDs instead of names, every row needs something else to make it recognizable: type, amount, last contact.
- **The header line is dense.** "Saved to Reports/call-list-2026-12-08.csv" is noise for this audience.
- **The detail panel is a wall of facts.** The gift chart is small, and the eight fact tiles all carry the same weight.
- **Dark mode hasn't been reviewed inside Claude.** It has only been checked in a browser.

## Open questions for the design

1. Should the main grouping be by reason (urgent promises first), by owner (whose calls), or a flat ranked list with strong signals?
2. Should the score be dropped completely in favor of reasons and urgency?
3. Should there be an "Ask Claude" button per donor, for things like drafting a call script or a thank-you note, using `sendMessage`?
4. Should the inline card show only the top 5 to 10, with a fullscreen button for the rest?
5. Where should the ZIP context go, and how should it read so nobody takes it as a fact about the person?

## What to hand back

A replacement for `src/donor_compass/ui/call_list.html` that:
- follows the limits above,
- keeps the `/*__EXT_APPS_BUNDLE__*/` placeholder and the `parse()` function,
- renders `sample-call-list.json` and `sample-donor.json` in both themes.

Check it by opening it the way `preview.html` is built: swap the placeholder for the stand-in host script found in `preview.html`. When the new HTML is in the repo, the server serves it under a new address automatically, and Claude Desktop shows it after a full quit and reopen.
