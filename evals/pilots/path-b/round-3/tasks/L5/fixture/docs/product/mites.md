# Mites

## Two ways to count

**The board.** A white board lies under the hive for some days. The mites that fall on it are counted. The number that matters is mites per day:

> mites, divided by the days from putting the board in to taking it out

Example: in on 3 August, out on 10 August. That is 7 days. 84 mites are 12.0 a day.

**The wash.** At least 100 bees are washed, the mites are counted. The number that matters is mites per hundred bees. Example: 9 mites on 300 bees are 3.0 per cent.

Both are rounded to one decimal, and the rounded number is compared with the limit. What people see and what the program decides must fit together.

## The limits

In `config/limits.json`, from decision 0014.

| Season | Board: treat from |
|---|---|
| March to May | 5 a day |
| June to August | 10 a day |
| September and October | 5 a day |
| November to February | 1 a day |

With washed bees: 3 per cent, in the whole year.

The season is the one of the day on which the board comes out.

## The advice

| Advice | When |
|---|---|
| `treat` | the limit is reached |
| `watch` | half of the limit is reached; the program reminds after a week |
| `none` | less |

The program says "treat" and not how. That is for the keeper, the season and the leaflet.
