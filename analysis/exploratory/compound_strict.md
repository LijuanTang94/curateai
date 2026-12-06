# Lenient vs strict compound match (exploratory)

Primary agreement on the 150 test entries; avg and max use the primary pick, the others the frozen rule.

| condition | rule | compound | species | avg | max |
|---|---|---|---|---|---|
| FT0 | frozen | 93.3% (n=150) | 76.0% (n=150) | 57.7% (n=149) | 64.6% (n=65) |
| FT0 | strict | 93.3% (n=150) | 75.3% (n=150) | 59.7% (n=149) | 64.6% (n=65) |
| FT | frozen | 80.0% (n=150) | 62.0% (n=150) | 46.3% (n=149) | 55.4% (n=65) |
| FT | strict | 80.0% (n=150) | 61.3% (n=150) | 48.3% (n=149) | 55.4% (n=65) |
| NAV | frozen | 76.7% (n=150) | 58.7% (n=150) | 45.0% (n=149) | 47.7% (n=65) |
| NAV | strict | 76.0% (n=150) | 57.3% (n=150) | 46.3% (n=149) | 46.2% (n=65) |

Cells whose primary result changes:

| condition | field | compound | frozen | strict |
|---|---|---|---|---|
| FT0 | avg | 6,7-Dihydroxyflavone | ambiguous | correct |
| FT0 | avg | 3-methylxanthine | ambiguous | correct |
| FT0 | avg | 6-Hydroxyflavone | ambiguous | correct |
| FT0 | compound | Pomegrenate juice | correct | not_found |
| FT0 | species | Pomegrenate juice | correct | not_found |
| FT0 | compound | L2-Cmu (IGF-1R antagonist) | not_found | correct |
| FT | avg | 6,7-Dihydroxyflavone | ambiguous | correct |
| FT | avg | 3-methylxanthine | ambiguous | correct |
| FT | avg | 6-Hydroxyflavone | ambiguous | correct |
| FT | compound | Pomegrenate juice | correct | not_found |
| FT | species | Pomegrenate juice | correct | not_found |
| FT | compound | L2-Cmu (IGF-1R antagonist) | not_found | correct |
| NAV | avg | 6,7-Dihydroxyflavone | ambiguous | correct |
| NAV | avg | 3-methylxanthine | ambiguous | correct |
| NAV | avg | 6-Hydroxyflavone | ambiguous | correct |
| NAV | compound | Pomegrenate juice | correct | not_found |
| NAV | species | Pomegrenate juice | correct | not_found |
| NAV | compound | Epigallocatechin-3-gallate | correct | not_found |
| NAV | species | Epigallocatechin-3-gallate | correct | not_found |
| NAV | avg | Epigallocatechin-3-gallate | ambiguous | not_found |
| NAV | max | Epigallocatechin-3-gallate | ambiguous | not_found |
| NAV | compound | L2-Cmu (IGF-1R antagonist) | not_found | correct |
