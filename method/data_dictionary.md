# Data dictionary

Promise Ledger is a set of four tables. Each is a CSV file in UTF-8, one row per item, and opens in Excel, Google Sheets or R. The files are made by `scripts/build_site.py` from the saved data.

**No person has measured how accurate this dataset is.** An AI model read the reports and a second AI pass coded every statement again. Where the two disagreed on something that matters, the statement was left out. Two passes can still make the same mistake. Check the linked page before you rely on a row.

## How the tables connect

`promise_id` is the key. One promise has one or more statements, and may have changes. `company_events.csv` connects by company name.

| File | One row is | Rows link to |
|---|---|---|
| `promises.csv` | One promise by one company, followed across reports | |
| `statements.csv` | One place in a report where the promise is stated | `promises.csv` by `promise_id` |
| `changes.csv` | One change between two statements | `promises.csv` by `promise_id` |
| `company_events.csv` | One merger, purchase, sale or spin-off | `promises.csv` by `company` |

## Values that mean something is missing

| Value | Meaning |
|---|---|
| `not found` | We looked in the document and it was not there. |
| `unclear` | The document has something, but it does not settle the question. |
| `waiting for review` | The two readings disagree or the evidence is thin, so there is no label yet. |
| `not checked` | We did not look. |
| `none stated` | The statement gives no final result. |
| empty | The column does not apply to this row. |

A blank or a `not found` is never a zero.

## promises.csv

| Column | Meaning |
|---|---|
| `promise_id` | A fixed name for the promise, such as `amazon-g1`. An `a` in place of the `g` marks a promise added later. |
| `company` | The company as named in our list of 100. |
| `sector` | `food`, `household`, `retail`, `clothing` or `packaging`. |
| `promise` | A short name written by us. It is not a quote. |
| `topics` | `plastic`, `packaging`, `waste`, `water` or `nature`. Two topics appear when the two readings chose different ones. The first is used in counts. |
| `label` | What happened to the promise. See the list below. |
| `label_year` | The deadline that a "missed" or "partly met" label is about, if the promise was later given a newer date. Otherwise "same". |
| `deadline_year` | The latest year in the newest dated statement. Fiscal years are given by the year they end in. |
| `first_seen_in`, `last_seen_in` | The first and last reporting years in which we found it. The promise may be older than the first. |
| `statements_not_shown` | How many statements of this promise are held back because the two readings disagreed or a page was unclear. |
| `tracing_goal` | `yes` if the promise is only about knowing where something comes from. |
| `whose_standard` | For broad "responsibly sourced" goals: who defines the standard. `company`, `outside`, `both` or `not found`. |
| `whose_standard_quote`, `whose_standard_link` | The words and page behind `whose_standard`. |

### Labels

| Label | Meaning |
|---|---|
| `met` | The company says it met the promise, or its own figure reaches the goal. |
| `partly met` | The company says it met part of it, or only some of its parts were met. |
| `missed` | The company says it fell short, or its own figure for the deadline does. |
| `in progress` | The deadline is still ahead, or the last report describes progress. |
| `deadline moved` | A later report gives a different deadline for the same promise. |
| `revised` | The number, starting year, scope or definition changed. |
| `replaced` | The company retired it, or a new promise took its place. |
| `no longer mentioned` | It stopped appearing, and we found no later mention in the reports we have or on the company's goals page. |
| `unclear` | The deadline passed with no clear result, or there is no deadline. |
| `waiting for review` | The two readings disagree or the evidence is thin, so it has no settled label. |

Each promise gets one label. A final result comes first, then `replaced`, then `deadline moved`, then `revised`. To count every change, use `changes.csv`.

AI models chose the labels from the companies' own reports. Daniel Kim approved `missed`, `no longer mentioned` and the results worked out from figures as a group on December 27, 2026. **No person checked them one by one, so open the cited page before you rely on one.**

## statements.csv

| Column | Meaning |
|---|---|
| `statement_id` | A fixed name for the statement. The same words on several pages share one id and get a row for each page. |
| `promise_id`, `company` | As above. |
| `year_covered` | The year the report is about, not the year it came out. |
| `quote` | The company's words, under 25 words. |
| `target` | What was promised, close to the company's wording. |
| `deadline` | The date as written. |
| `baseline` | The starting year or amount the promise is measured from. |
| `scope` | What the promise covers: products, places or business units. |
| `measure` | `total amount`, `amount per unit`, `share`, `count`, `end point` or `unclear`. |
| `result` | `met`, `partly met`, `missed` or `none stated`. |
| `result_basis` | How we know the result. `company stated it`: in its own words. `compared its figures`: the company gave a figure and we compared it with the goal. |
| `result_quote`, `result_page` | The words and page behind the result. |
| `document`, `page`, `link` | The report, its PDF page (which can differ from the printed page number) and a link that opens there. |

## changes.csv

| Column | Meaning |
|---|---|
| `promise_id`, `company` | As above. |
| `labels` | `revised`, `deadline moved`, `replaced` or `followed by`. Two can apply. |
| `direction` | Which way it moved: `deadline later`, `deadline earlier`, `number lower`, `number higher`, `scope narrower` or `scope wider`. Empty if the two can't be compared. A lower number is not always an easier goal: a lower water target can be harder. |
| `before`, `before_link` | The older statement and its page. |
| `after`, `after_link` | The newer statement and its page. |
| `company_says` | What we found in the reports about the change. `reason`: the company says why, even in general words. `announced`: it says openly that the goal changed, without a why. `silent`: we found neither. `not checked`: the row is only a `followed by`. |
| `explanation`, `explanation_link` | The company's words and page behind `company_says`. |

`followed by` means a new promise came after an old one, for example next year's yearly target. It does not mean that the company changed a promise, and we leave these rows out when we count changes.

## company_events.csv

| Column | Meaning |
|---|---|
| `company` | The company in our list. |
| `year` | The year as given in the report, `planned` or `not found`. |
| `kind` | `merger`, `purchase`, `sale` or `spin-off`. |
| `event` | What happened, in our words. |
| `quote`, `link` | The company's words and page. |
| `effect_on_figures_or_goals` | What the company says the event did to its goals or figures. Empty if it says nothing. |
| `effect_quote`, `effect_link` | The words and page behind that. |

This table lists deals that the company's own reports mention. It is not a full list of deals.

## Reusing the data

The data is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You may share and change it if you give credit, link to the license and say if you made changes. Credit it as "Promise Ledger (2026), CC BY 4.0" and add the date you downloaded it. The license does not cover the quotes, which belong to the companies.

## What is not in the files

- Statements held back. Each promise says how many.
- Promises with no statement we can show.
- Carbon and climate goals. Harvard's Corporate Climate Targets Database covers those.
- 14 of the 100 companies. For 13 of them, the website's rules do not allow our software. For Shein, we have not chosen any reports yet.
- The reports themselves. We link to them.
