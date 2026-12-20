# Party admission estimates

The activity budget applies across the whole trip. All prices are party estimates
in local currency, CAD for Vancouver or USD for Miami. The calculator rejects
currency mismatches. No exchange rate is used. Review [activities.csv](../data/processed/activities.csv)
for the exact rate wording and official sources. Each arithmetic rule in
[src/budget.py](../src/budget.py) checks both admission strings against the reviewed
snapshot. Changes require re-review. Discovery of new rates is never automatic.

|Venue|Base-rate assumption|
|---|---|
|Museum of Vancouver|CAD 24 per adult. Up to six accompanied children through 12 per adult free for eligible private parties. Additional children and teens CAD 19. Excludes online fee.|
|Vancouver Art Gallery|CAD 35 general non-resident adult admission. Children free.|
|Museum of Anthropology at UBC|Assume adults are in the posted 19–64 band. CAD 26 adult, CAD 13 ages 6–17, younger free.|
|Miami Children's Museum|USD 26 general admission per visitor aged one or older. Infants younger than one free. Adult-only parties need review.|
|Pérez Art Museum Miami|USD 18 adult, USD 14 ages 7–17, younger free.|
|Zoo Miami|USD 30 ages 13 and over, USD 26 ages 3–12, younger free.|
|Museum of Miami|USD 15 adult and USD 8 ages 6–12, younger free. Ages 13–17 and parties over nine require confirmation.|
|Miami Beach Botanical Garden|Free general admission.|

Other venues, variable prices and starting prices have unknown party totals.
No promotional dates, resident discounts, transport, food, parking or refund
adjustments are applied. These are regular admissions, not checkout quotes.

Each plan reports the sum of known party admissions and the number of unpriced
stops. A subtotal of zero with no complete prices does not mean free. The full
total and remaining budget are unknown if any price is missing. The change
is revised minus original only when both are complete. The same rule applies
to each activity. A negative value is an estimated reduction. A cheaper request
with an unknown original cost cannot establish savings. If known admissions
already exceed the budget, the report flags that even with missing prices.
