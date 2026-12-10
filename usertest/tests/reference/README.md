# Reference set: user tests 1 and 2 as run

User tests 1 and 2 are finished and must not change. Git tag `usertest-v1-v2-final` marks their last state (`main` at 2a6d219, before the usertest3 version library).

| Path | What |
|---|---|
| `usertest1/data/`, `usertest2/data/` | Copies of the tests' data files (`frames.js`, `test2.js`, `inventory.js`) at the tag |
| `usertest1_sample.csv`, `usertest2_sample.csv` | Each test's CSV export for the fixed sample answers in `sample_exports.cjs`, produced by the tagged code |

`usertest/tests/test_reference.cjs` fails if, on the current checkout, any data file or either export differs from these files byte for byte. It also checks that the data copies equal the tagged files; that check is skipped when the tag is missing (`git fetch --tags`).

```
node --test usertest/tests/test_reference.cjs
```

These files are frozen. Do not regenerate them to make the test pass: a difference means user test 1 or 2 changed. If a change is intended, make it a new test instead (usertest3 versions). They were made with:

```
git archive usertest-v1-v2-final usertest | tar -x -C <temp>
node usertest/tests/reference/sample_exports.cjs <temp>/usertest usertest/tests/reference
```

`.gitattributes` keeps the CSV files byte for byte (CRLF line endings and the UTF-8 BOM, as the pages write them). The data copies are stored like the originals, so both get the same line endings in a checkout.
