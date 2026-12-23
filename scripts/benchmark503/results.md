# Review loop benchmark, 23 December 2026

The [runner](README.md) compared baseline `067bf707` with `1c397e8e` on [one group](https://github.com/cipherstash/skills/pull/515) and [three groups](https://github.com/cipherstash/skills/pull/516). Codex ran three pairs per fixture, starting with the candidate in pair two. Each trial restored the seed and reopened its findings. Agent budgets were three and four respectively. Wall time spans CLI startup through exit. Subtract the union of recorded passive CI waits to get the seconds below. Compare medians within each row.

| Fixture and run | Baseline seconds | Candidate seconds | Ratio of medians |
| --- | --- | --- | --- |
| One group | 364.0, 491.5, 401.2 | 365.5, 316.5, 280.3 | 0.789 |
| Three groups | 394.0, 397.9, 310.9 | 382.2, 354.1, 685.0 | 0.970 |
| Three groups after timing changes | 434.8, 369.3, 408.0 | 370.7, 344.5, 337.7 | 0.844 |

Neither fixture reached 0.5. The first one-group baseline attempt in pair three left a thread open because CI missed the test. We excluded that incomplete attempt (476.4 seconds) and reran it. We retained the 685-second run, including an unexplained 246 seconds between CI returning and the next tool call. Median publication fell from 50.8 to 9.5 seconds in the first twelve completed trials.

The repeat separated polling sleeps from verification and measured the handoff after CI. The median time from observing CI completion to dispatching resolution fell from 91.6 to 14.9 seconds. Two baseline runs started their closing audit after CI. All three candidate runs overlapped it with CI. Some report markers captured only file writing.

## Polling experiment

Six more trials used `1c397e8e` on both sides. Changing the interval from 10 to 20 seconds reduced median GitHub CLI reads from 57 to 33. Estimated median detection delay rose from 7.6 to 14.1 seconds. We compared GitHub check completion timestamps with the local observation time, so clock skew and API visibility affect the estimates. Median wall time was 552.2 versus 554.3 seconds. We kept the 10-second default.

All 24 included runs passed the four required checks, resolved the seeded findings and updated one marked summary per fixture. The samples are small. CI duration, worker availability and caching varied. The results describe these runs only.
