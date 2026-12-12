# Donor Compass call list: design handoff

## Goal

Redesign the call-list widget so the food bank's CEO can see, in under a minute, which major donors to ask, which to thank, how (call, note or email), and who does each one. The widget appears inside a Claude Desktop chat when someone asks "show me the call list".

The current widget works end to end. This brief is about how it looks and reads, not about the data behind it.

## Files in this folder

| File | What it is |
|---|---|
| `current-call-list.html` | The page we ship today, exactly as the server serves it, minus the 540 KB runtime it inlines at `/*__EXT_APPS_BUNDLE__*/` |
| `preview.html` | The same page with sample data built in. Open it in any browser. Add `?theme=dark` for dark mode. Clicking a donor opens the detail panel, which always shows C106492's history as a stand-in |
| `current-list.jpg`, `current-detail.jpg` | Screenshots of the **previous** version (reasons and scores). Open `preview.html` for the current one |
| `sample-call-list.json` | The payload the list receives: the top 25 of each list from the sample data |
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

The ranking is Sarai's model, with every number in `config/model_config.json`:

1. **Pool:** major donors only, meaning $2,500+ given since 2024 or a single gift of $1,000+. That's 100 of 906 sample donors.
2. **Lists:** donors who already gave this fiscal year go on the **thank-you list** (47). Everyone else goes on the **ask list** (53). Do-not-solicit donors are never asked.
3. **Ask order:** chance of giving again × giving since 2024. The chance comes from the giving pattern: "Loyal, missing this year" 0.69, "Gave last year only" 0.35, "Lapsed a year" 0.15 (a win-back message).
4. **Channel:**
   - Ask list: ranks 1–10 get a CALL from the CEO, ranks 11–25 a NOTE signed by the CEO, the rest an EMAIL from staff in the CEO's name.
   - Thank-you list: by gift size. $5,000+ this year or $10,000+ lifetime gets a CALL, $1,000+ a NOTE, the rest an EMAIL.
   - No phone or no email on file means a NOTE instead.

On the sample data: ask list 7 calls, 27 notes, 19 emails. Thank-you list 4 calls, 16 notes, 27 emails.

### Call list (`sample-call-list.json`)

- `status.donors` (906) and `status.data_as_of` (2026-12-08).
- `report`: name of the CSV copy saved for staff. It probably doesn't belong on screen.
- `summary.ask` and `summary.thank`: `{total, CALL, NOTE, EMAIL}` counts over the whole list.
- `ask[]` and `thank[]`: ranked entries, up to the requested limit (25 per list by default):
  - `rank`, `constituent_id`
  - `channel`: CALL, NOTE or EMAIL
  - `who`: "CEO", "CEO (signed)" or "Development staff (sent in CEO's name)"
  - `message_type`: ASK, WIN_BACK or THANK_YOU
  - `group`: a plain label, e.g. "Loyal, missing this year" or "Already gave this year"
  - `reason`: one sentence, e.g. "Loyal, missing this year; $27,610 since 2024; largest gift $16,770; last gave $16,770 on 2026-06-23"
  - `channel_note`: why this channel, e.g. "rank 1 (top 10); no phone on file, so a note instead of a call"
  - `chance`, `priority`, `calculation`: the ask list's score, e.g. "0.69 x $27,610 = $19,051". These are `null` on the thank-you list.
  - `facts`: `constituent_type`, `owner` (Donor Relations, Development Director or `unassigned`), `zip`, `zip_town`, `lifetime_giving_since_2024`, `largest_gift`, `last_gift_date`, `last_gift_amount`, `gift_count`, `days_since_contact`, `has_phone`, `has_email`, `local_need_line`

### One donor (`sample-donor.json`)

- `facts`: giving history (FY25/26/27 flags, monthly status, events, volunteer hours), plus ZIP context from Jorge: `zip_town`, `zip_in_service_area`, `zip_food_insecurity_pct`, `zip_capacity_index`, `zip_need_index`, `local_need_line`.
- `local_need_line` is a ready-made talking point, e.g. "About 29% of adults in Conroe (77301) report food insecurity." It describes the ZIP code, never the donor, and the design must make that clear.
- `recent_gifts[]` (`gift_date`, `amount`, `appeal`, `fund`, `payment_method`) and `recent_contacts[]` (`date`, `staff_role`, `contact_type`, `outcome`), newest first, up to 10 each.
- An unknown ID returns `{error: "no donor with ID X"}`.

### States to design

- Both lists full. The inline view shows the top 25 of 53 and of 47.
- A channel filter that leaves no rows.
- No data loaded yet: `{error: "No donor data is loaded yet. ..."}`.
- Broken settings: `{error: "ranking settings have problems", problems: ["patterns.yes,yes.chance: must be between 0 and 1", ...]}`. Sarai is the one who sees this.
- A donor's detail while loading, loaded, and failed.
- A donor with no ZIP context, no gifts or no contacts.

## What the current version does, and where it's weak

`preview.html` shows it:
- **Two boxes** act as tabs, Ask and Thank you, each with its CALL / NOTE / EMAIL counts as filter chips.
- **Rows** show rank, ID, a channel chip, the group, giving since 2024, the last gift, the owner, and who does it.
- **A clicked row** shows why, how, the priority sum, the ZIP talking point, a few facts, the gift chart and the contact log.

Where it's weak:
- **The CEO's own work isn't pulled out.** Calls and signed notes are the CEO's job, and emails go to staff. Nothing says "your 11 calls this week".
- **Missing phone numbers look like a channel choice.** The top 3 asks are notes only because no phone is on file. They should read as "find the number first".
- **Ask and thank are equal tabs.** They're different jobs with different tones.
- **The priority sum reads like jargon.** "0.69 x $27,610 = $19,051" needs plain words, or should be hidden.
- **The talking point is buried** in the detail, though it's the most human line we have.
- **Dark mode and mobile width** haven't been reviewed inside Claude.

## Open questions for the design

1. Should the first screen be "the CEO's calls and notes this week" across both lists, with staff emails tucked away?
2. How should a CALL that fell back to a NOTE because no phone is on file be shown?
3. Should there be an "Ask Claude" button per donor, for a call script, a note draft or a thank-you email, using `sendMessage` and the reason plus the talking point?
4. Should the priority sum be shown at all, and in what words?
5. Inline top 10 with fullscreen for the rest, or the full 25?

## What to hand back

A replacement for `src/donor_compass/ui/call_list.html` that:
- follows the limits above,
- keeps the `/*__EXT_APPS_BUNDLE__*/` placeholder and the `parse()` function,
- renders `sample-call-list.json` and `sample-donor.json` in both themes.

Check it by opening it the way `preview.html` is built: swap the placeholder for the stand-in host script found in `preview.html`. When the new HTML is in the repo, the server serves it under a new address automatically, and Claude Desktop shows it after a full quit and reopen.
