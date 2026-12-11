This app visualizes the runs in the sibling `../output` directory. Run it from
this directory so the output path resolves correctly:

```bash
pnpm install
pnpm dev
```

Open [http://localhost:3000](http://localhost:3000) to browse runs, their
analysis, and the two criteria sets for each adjective. Output files are read
on each request, so new runs appear without rebuilding. Older runs without a
run-level analysis still show their individual adjective analyses.
An optional `description.txt` in a run directory appears alongside that run
on the homepage.
The homepage chart plots pooled run-level mean absolute difference and the
averages of the two criteria sets' population standard deviations and total
variations from uniform. Runs missing any of these statistics are excluded
from the chart. The same values appear in the run list when available.
Select an adjective on a run page to view its analysis and criteria there.

For a production server, run `pnpm build` followed by `pnpm start`. The server
needs access to the sibling output directory at runtime.
