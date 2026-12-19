# IBGE's series, as served

This branch holds the case study's two input series exactly as IBGE's API served them, and nothing else.
The Capture workflow writes it (`.github/workflows/capture.yml` on `main`, #225), never a person, and it
shares no history with `main`.

**Its history is the record.** IBGE revises both series after publishing them and overwrites the earlier
values. Each commit here is a day on which IBGE served different bytes for one of them. A file is never
changed or removed, and nothing is committed on a day when nothing changed. The log is therefore the list
of revisions observed, each dated by the run that saw it.

| Directory | Series | Request |
|---|---|---|
| `ibge/8888/` | PIM-PF, physical production, general industry, 2022 = 100, São Paulo | table 8888, variable 12606, category 129314 |
| `ibge/5906/` | PMS, nominal revenue and volume of services, 2022 = 100, São Paulo | table 5906, variable 7167, categories 56725 and 56726 |

- A file's name is the UTC time of its capture, `YYYY-MM-DDTHHMMSSZ.json`, and its content is the raw
  response, unparsed.
- A new file is not always a revised value. A newly published month also changes the bytes. The diff
  against the previous file says which.
- The source, the exact requests and the terms relied on are in `docs/evaluation/README.md` on `main`,
  "The case study's real data".

Never rebase, squash or force-push this branch, and never overwrite a file in place. Any of these would
destroy the record, and it cannot be rebuilt: the values it replaced are no longer published.
