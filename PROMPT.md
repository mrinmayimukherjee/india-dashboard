# Prompt used to build this dashboard

Built with Claude (an AI coding agent) in three rounds. The instructions below are the ones I gave it, in order.

## Round 1: research and propose

> I'm building an automatically updating macro dashboard for my International Finance class at Kellogg. [Assignment text pasted.]
>
> COUNTRY: India
> MY QUESTION: Is the Indian rupee under pressure, and does India have the external buffers and monetary policy room to handle it?
>
> PHASE 1: RESEARCH AND PROPOSE (do not build yet)
> Propose 6–8 indicators that best answer my question. For each one, give:
> - Why it matters for the question
> - The exact source and endpoint (primary sources only: RBI, MOSPI, Federal Reserve, BIS, IMF, World Bank, OECD; FRED is fine only when it republishes one of these)
> - Units, frequency, the latest observation you actually found, and any transformation needed
>
> Rules:
> - Open each endpoint and confirm it has been updated recently. Reject any series whose latest data is more than ~6 months behind its normal release schedule.
> - Endpoints must work without API keys or logins, from a GitHub Actions runner.
> - Prefer monthly or higher frequency. Use annual data only where nothing better exists (e.g., IMF WEO for GDP and current account), and mark projections.
> - Suggest a sample period and explain why.
> Then STOP and wait for my approval or changes.
>
> PHASE 2: BUILD (after I approve)
> - Public GitHub repo: a Python fetch script, a script that builds a static Plotly HTML dashboard, and a GitHub Actions workflow that runs daily on cron and on manual trigger, commits the updated data, and publishes to GitHub Pages.
> - Every chart shows units, frequency, source link, latest observation date and value, and any transformation. State the FX quotation convention explicitly (e.g., INR per USD, so a rise means rupee depreciation).
> - Header: my question, "Last successful refresh: <UTC timestamp>" (separate from observation dates), and a short auto-generated summary of the current readings.
> - If one source fails, keep its last good data, flag that chart as stale, and still build the rest.
> - Log every run to refresh_log.csv (timestamp, series, status, latest obs date, latest value, rows).
> - Generate verification.md with one observation per series and the exact source URL so I can check it by hand.
> - Trigger the workflow once manually, confirm it succeeds, and give me the Pages URL and the Actions run link.
>
> Explain each step briefly as you go. I'm a PM, not an engineer.

## Round 2: approve indicators, add a scorecard

> Approved: use the 8 indicators you proposed, with these changes:
> - Import cover: label it "goods imports only, reserves excl. gold; understates the RBI's published figure."
> - CPI: compute YoY % from the BIS index (unit 628), cross-check against the published 771 series, and document the transformation.
> - In verification.md, compare the BIS INR/USD rate with Fed DEXINUS for a matching date, and explain that small gaps come from different fixing times.
>
> NEW: Add a scorecard at the top that answers my question. Before building, research and propose:
> - One headline metric per indicator (e.g., 3-month INR change, import cover in months, real repo rate)
> - Green/amber/red thresholds for each, justified with a source or established benchmark (e.g., IMF reserve adequacy guidance, the RBI's 2–6% band, historical averages for India). Where no benchmark exists, use India's own history (e.g., deviation from the 5-year average) and say so.
> - A simple rule that turns the signals into a one-line overall verdict.
> Show this as a table, then STOP for my approval. After I approve, build everything in Phase 2. The scorecard and verdict must be computed from the data at each refresh, and the threshold logic should be shown in a footnote.

## Round 3: final changes, then build

> Approved, with these changes:
> 1. Verify the +11.6% 3-month reserves change against the IMF/FRED source before building. Report the June and September values. If it reflects a revision, series break or valuation effect, explain it in verification.md.
> 2. Rename the Policy room signals: green = "room to ease", amber = "limited room", red = "constrained". Red here doesn't mean crisis.
> 3. Footnote: note that CPI and the real repo rate both draw on inflation, so it is weighted twice in that pillar.
> 4. Make boundaries explicit in code and footnote (lower bound inclusive, e.g. pillar average 0.5–1.0 inclusive = amber).
> Proceed to Phase 2.

## Round 4: checks before publishing

> Confirm that it covers everything mentioned in the assignment.

> Yes, please check [the series republished by FRED against their original sources] before I build this in GitHub.

## Round 5: design iterations

> I don't like the visual of this. Can we work on making it easier to read?

> It looks like a PDF, not a dashboard.

> Can you do better in colors etc.?

## Round 6: alignment with the course

> [Pasted the list of course topics.] These are the topics taught in class. Can you do an assessment of alignment of the dashboard with these?

> Should we update the dashboard?

> I'm ok to redo it.

Result: added rupee volatility with a random-walk 95% range (§5, §7), covered interest parity and carry trade, expected vs realised (§12, §14), the exact Fisher equation for the real repo rate (§2), a monetary-trilemma note (§4) and a "Course link" line on every chart. The 8 scored indicators and their thresholds did not change.

## Round 7: make it make sense

> Can we make it more visually appealing?

> Is it fully aligned with the class concepts?

> No, I want to create a dashboard that makes sense. It's not supposed to be a checklist from the class slides.

Result: removed the per-chart "course link" notes and side remarks, folded the volatility panel into chart 1's subtitle, and added a generated three-sentence answer to the question at the top. Kept the analysis that answers the question: the random-walk range for the rupee and the carry-trade chart.

## Round 8: a real monitor, not an assignment page

> What's with the long answer below it? Instead of the question mentioned like this, let's make a valid dashboard, not an assignment dashboard.

Result: replaced the question headline and the generated paragraph with a compact status panel (overall status, signal counts, latest data dates). Renamed sections to "Key indicators" and "Methodology". The research question is recorded in README.md and this file.
