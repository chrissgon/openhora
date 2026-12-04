The walking club wants to mark how hard each hike is. Please add a difficulty to hikes:

- A hike's difficulty is `easy`, `moderate` or `hard`. `Hike` gets it as a new last field, `difficulty`.
- The hikes file gets a fifth column, `difficulty`. A hikes file without that column is still read, and its hikes are `moderate`.
- `trailhead list` shows the difficulty after the distance, for example `2026-06-03  Ridge Loop  12.5 km  hard  (Mara Vell)`, and takes a new option, `--difficulty <easy|moderate|hard>`, that lists only the hikes of that difficulty. Any other value is refused.
- The rows exported for the newsletter tool get `difficulty` as their last column.
