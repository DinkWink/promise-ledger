# Promise Ledger

What happened to large companies' promises on plastic, packaging, waste, water and nature.

For each promise, Promise Ledger shows when it was made, how its wording, number or deadline changed, and what the company later reported. Every entry has a short quote and a link to the company report, with the page number.

**Status:** first version, open for corrections. No outside expert has reviewed it.

## Read this first

**No person has measured how accurate this dataset is.** AI models read the reports. A second AI pass coded every statement again, and a script checked that every quote is on the page it cites. Where the two passes disagreed on something important, the statement was held back. Two passes can still make the same mistake, so open the linked page before you rely on an entry.

- "Met" and "missed" rest on the company's own words, or on its own figure compared with the goal. Nobody here tested whether those figures are true.
- AI models chose the labels. Daniel Kim approved the "missed" and "no longer mentioned" labels, and the results worked out from figures, as a group on December 27, 2026. No person checked them one by one. New AI readers judged every "missed", "met" and "partly met" label again without seeing ours. We took back 12 "missed", 36 "met" and 1 "partly met".
- The dataset covers 85 companies, not all large companies. Some sites do not allow software to open their reports.

**[Open the website](https://dinkwink.github.io/promise-ledger/)**

## What is in it

| | |
|---|---|
| Promises shown | 2,955 |
| Companies with promises shown | 85 of the 100 on the list |
| Company reports read | 562 |
| Report years | mostly 2015 to 2025 |

The 100 companies are the 20 largest by revenue in each of five sectors: food and drink, household and beauty, retail, clothing, and packaging makers. The list was fixed by a written rule before any promises were read.

Climate and energy goals are left out because other projects cover them, such as Harvard's Corporate Climate Targets Database.

## Find your way around

| Place | What it holds |
|---|---|
| [Website](https://dinkwink.github.io/promise-ledger/) | Every promise that can be shown, with search and downloads |
| `docs/data/` | The four data tables and the data dictionary |
| `method/codebook.md` | The rules for what counts as a promise and how it is labeled |
| `method/company_selection.md` | How the companies were picked |
| `method/findings_plan.md` | The five research questions, written before the analysis |
| `paper/promise_ledger_draft.pdf` | The paper draft, with findings and limits |
| `data/` | The numbers behind the paper, and the company lists |
| `scripts/` | The code |
| `docs/` | The files that make up the website |

The company reports are not here. They belong to the companies, so the data links to them.

## What is left out

- **Statements that are held back.** There are 2,869, mostly because the two AI readings disagreed. The website gives the count, but not the statements.
- **The working files.** They hold those statements, so they stay private. Without them, the code shows how the data was made but can't rebuild it.

## How AI was used

Anthropic's Claude models read the reports, coded the statements, wrote the software and drafted the text. Daniel Kim set the rules, chose what counts, approved the research questions and approved the results as a group.

## Ties to companies

Daniel Kim has not applied to or worked for any company in the dataset. No company paid for this project or reviewed it.

## Corrections

If an entry is wrong, fill in the [correction form on GitHub](https://github.com/dinkwink/promise-ledger/issues/new?template=correction.yml). It asks for the company, the promise and the report page. Reports are public.

## License

- **Data, documentation, paper and website text:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Anyone may reuse them with credit. `LICENSE-DATA.md` shows how to give it.
- **Code:** the MIT License, in `LICENSE`.

These licenses do not cover the company quotes, names and logos, which belong to the companies. The font, Public Sans, has its own license in `docs/fonts/`.
