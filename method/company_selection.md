# How companies are chosen, version 1.1

These rules were written on 23 December 2026, before looking at how any company performed on its promises. No company is added or dropped because of what its promises show.

## The list

The dataset covers 100 companies: the 20 largest by revenue in each of five sectors.

**Why 20 per sector?** The brief says the 100 largest across the five sectors. Taken as one ranking, big retailers and food companies would fill most of the list and few packaging companies would make it. That would leave too little data to compare sectors in Phase 7. This is a change to the brief. The project lead approved it on 23 December 2026.

| Sector | Includes | Leaves out |
|---|---|---|
| Food and drink | Makers and processors of food and drinks | Restaurants, tobacco, farm supplies |
| Household goods | Makers of cleaning, personal care, beauty and paper products for the home | Appliances, furniture, electronics |
| Retail | Supermarkets, general stores, home improvement, pharmacies and online shops | Car dealers, fuel stations, restaurants |
| Clothing | Makers and brands of clothes, shoes and luxury fashion, and shops that sell mostly their own clothing brands | Shops that mainly sell other companies' clothing brands (these count as retail) |
| Packaging | Makers of plastic, paper, metal and glass packaging | Companies that mainly make packaging machines |

## Rules

1. **Sector.** A company belongs to the sector where its largest business segment sits, by revenue. If that segment is outside the five sectors, the company is left out.
2. **Revenue.** Total group revenue for the last fiscal year that ended on or before 30 June 2026, from the company's own annual report. Other currencies are converted to US dollars at the average rate for that fiscal year.
3. **Starting list.** We combine published rankings (Fortune Global 500, Forbes Global 2000, Deloitte's retail and luxury rankings, and trade rankings for food and packaging). Then we confirm each revenue figure in the company's own report. Private companies count if they publish revenue.
4. **Parent companies only.** A subsidiary counts under its parent, even if it publishes its own report.
5. **Five years of reports.** The company must have public reports in English covering at least five different years between 2015 and 2025. A report counts if it has a sustainability, environment or responsibility section.
6. **Going down the list.** If a company fails rule 5, the next largest takes its place. The skipped company and the reason are published.
7. **Mergers.** A merged company counts once, under its present name. Reports from the earlier companies count toward the five years and are followed as separate lines up to the merger.
8. **Freeze.** The final list is saved with a date before any promises are extracted. Later changes are made only to fix errors, and each is logged.

## How close calls were settled

Added on 23 December 2026, before the list was frozen and before any promises were read. The eight rules above did not change. Each company affected is listed with its reason in `data/list_rulings.csv`, under the codes below.

- **C1. No sales by business.** Some companies report sales only by region. For those, we add up their product lines by sector and use the largest total. If a company publishes neither, and more than one sector is possible, it is left out. Cargill, Louis Dreyfus, COFCO and Decathlon are left out for this reason.
- **C2. Crop trading.** Buying, storing and selling crops is not making food. When one segment mixes trading and processing, its larger published part decides. ADM is out and Bunge is in.
- **C3. Not in a sector.** Raising animals is not food making. Jewelry, watches and eyewear are not clothing. Richemont is out.
- **C4. No revenue figure.** A company that publishes no revenue for a finished fiscal year can't be ranked. Sales of a whole network of independent shops don't count as company revenue. Mars, Aldi, Leclerc, Walgreens, H-E-B and Edeka are out.
- **C5. The single largest segment decides.** We don't add segments together when a company reports by business. Associated British Foods is in clothing because Primark (9,489 million pounds) is its largest segment, even though its four food segments together are slightly larger (9,836). Fuel counts as fuel stations, so Couche-Tard and Seven & i are out. Shops selling mostly their own brands rank with the makers.
- **C6. Blocked figures.** Five companies' own pages refused our software: Nestlé, Grupo Bimbo, LG H&H, X5 and Chanel. Their revenue comes from press reports of company results, is marked provisional, and is used only for ranking.
- **C7. Labels, board and wraps.** Labels and packaging board count as packaging. Foil, bags and wraps sold to households under a company's own brands count as household goods.
- **C8. Sales tax.** Revenue leaves out sales tax. This moved Mercadona from rank 20 to below the cutoff.
- **C9. Subsidiary reports.** A subsidiary's reports count toward its parent's five years.

Many revenue figures come from companies' annual results releases, because the annual report was not always open to our software. Report years were found through company pages and web searches, and most files were not opened at this stage. If a company turns out to have fewer than five usable years, that is an error under rule 8 and will be corrected and logged.

We may have missed private companies that publish little. SC Johnson, Visy, Novolex and Grupo Boticário are the likeliest gaps, since we found no revenue published by the companies themselves.

## The 10 pilot companies

Two from each sector:

- the largest company in the sector
- one drawn at random from ranks 2 to 20, using the fixed random seed `20261223`, so anyone can repeat the draw

If either one has fewer than five years of reports that we are allowed to download, we take the next in rank and log it.

## Reports we can't download automatically

We follow each site's robots rules, which tell software what it may fetch. In a test of 62 websites of large companies in these sectors, 57 allowed our script to download PDFs. Two blocked PDFs in their robots rules, two refused scripts, and one did not answer.

A block does not remove a company, because that would skew the sample. We try these in order:

1. Another official copy, such as a stock exchange or regulator filing.
2. The project lead downloads the report by hand in a normal browser, if the site's terms allow it.
3. We log the gap and show it on the company page.

We do not use web archives to get around a block.

## Known effects of these rules

- Companies that report only in other languages are missing. This mostly affects firms in China, Japan and Latin America.
- Large companies report more than small ones, so results do not describe companies in general.
- Requiring five years of reports leaves out newer companies and those that rarely report.
- The smallest packaging company on the list will be much smaller than the smallest retailer.
