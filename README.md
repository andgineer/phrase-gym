# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/andgineer/phrase-gym/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                |    Stmts |     Miss |   Cover |   Missing |
|---------------------------------------------------- | -------: | -------: | ------: | --------: |
| src/phrase\_gym/\_\_about\_\_.py                    |        1 |        0 |    100% |           |
| src/phrase\_gym/coach/access.py                     |      121 |        4 |     97% |57-58, 68, 141 |
| src/phrase\_gym/coach/agents/ai\_agent.py           |      132 |        8 |     94% |22-23, 59, 135-136, 145, 245-246 |
| src/phrase\_gym/coach/agents/antigravity.py         |       91 |        8 |     91% |38, 89, 119-120, 144-147 |
| src/phrase\_gym/coach/agents/antigravity\_errors.py |       68 |       10 |     85% |14-15, 39, 56, 128-129, 132-134, 139 |
| src/phrase\_gym/coach/agents/command\_template.py   |       72 |       14 |     81% |18, 29, 41-42, 49, 66-67, 86, 88, 92, 95, 106-107, 109 |
| src/phrase\_gym/coach/agents/config.py              |       10 |        0 |    100% |           |
| src/phrase\_gym/coach/agents/prompt\_delivery.py    |       25 |        0 |    100% |           |
| src/phrase\_gym/coach/agents/subprocess.py          |       94 |       22 |     77% |119-134, 137-146, 149-151, 157-158, 174, 179-180, 194-195, 198-203 |
| src/phrase\_gym/coach/basic\_card.py                |       71 |        1 |     99% |       118 |
| src/phrase\_gym/coach/bounded\_process.py           |       46 |        3 |     93% | 28, 79-80 |
| src/phrase\_gym/coach/card\_checks.py               |       85 |        1 |     99% |       132 |
| src/phrase\_gym/coach/check\_words.py               |        4 |        0 |    100% |           |
| src/phrase\_gym/coach/claude\_cli.py                |       44 |        2 |     95% |     89-90 |
| src/phrase\_gym/coach/cli\_steps.py                 |       61 |        5 |     92% |84, 93-94, 100, 106 |
| src/phrase\_gym/coach/codex\_cli.py                 |       28 |        1 |     96% |        66 |
| src/phrase\_gym/coach/companion\_checks.py          |       53 |        0 |    100% |           |
| src/phrase\_gym/coach/gemini\_cli.py                |       52 |        0 |    100% |           |
| src/phrase\_gym/coach/hint\_checks.py               |      108 |        1 |     99% |        36 |
| src/phrase\_gym/coach/main.py                       |       17 |        1 |     94% |        26 |
| src/phrase\_gym/coach/messages.py                   |        5 |        0 |    100% |           |
| src/phrase\_gym/coach/misspelling.py                |       20 |        0 |    100% |           |
| src/phrase\_gym/coach/paths.py                      |        7 |        0 |    100% |           |
| src/phrase\_gym/coach/piper\_runtime.py             |       60 |        2 |     97% |    33, 40 |
| src/phrase\_gym/coach/piper\_wheels.py              |        1 |        0 |    100% |           |
| src/phrase\_gym/coach/preparation.py                |       69 |        2 |     97% |    44, 51 |
| src/phrase\_gym/coach/prompt\_text.py               |       29 |        0 |    100% |           |
| src/phrase\_gym/coach/recognition.py                |       45 |        0 |    100% |           |
| src/phrase\_gym/coach/routing.py                    |      107 |        1 |     99% |        47 |
| src/phrase\_gym/coach/speech.py                     |      105 |        5 |     95% |142, 150, 159, 182-183 |
| src/phrase\_gym/coach/voice\_download.py            |       54 |        1 |     98% |        52 |
| src/phrase\_gym/coach/voice\_file.py                |       42 |        3 |     93% |     57-59 |
| src/phrase\_gym/coach/voice\_provisioning.py        |       75 |        2 |     97% |   97, 112 |
| src/phrase\_gym/coach/worker.py                     |      101 |       25 |     75% |47-55, 113-123, 140, 152-164 |
| src/phrase\_gym/contracts/coach\_contracts.py       |       56 |        1 |     98% |        53 |
| src/phrase\_gym/contracts/import\_contracts.py      |       81 |        3 |     96% |30, 57, 64 |
| src/phrase\_gym/contracts/languages.py              |        5 |        0 |    100% |           |
| src/phrase\_gym/contracts/search\_terms.py          |       10 |        0 |    100% |           |
| src/phrase\_gym/contracts/sentence\_gaps.py         |       29 |        2 |     93% |     38-39 |
| src/phrase\_gym/server/allowance.py                 |       27 |        0 |    100% |           |
| src/phrase\_gym/server/api/coach.py                 |       56 |        3 |     95% |     48-50 |
| src/phrase\_gym/server/api/deletion.py              |       18 |        0 |    100% |           |
| src/phrase\_gym/server/api/facts.py                 |       16 |        0 |    100% |           |
| src/phrase\_gym/server/api/imports.py               |       25 |        0 |    100% |           |
| src/phrase\_gym/server/api/library.py               |       36 |        1 |     97% |        61 |
| src/phrase\_gym/server/api/paging.py                |        5 |        0 |    100% |           |
| src/phrase\_gym/server/api/practice.py              |       68 |        0 |    100% |           |
| src/phrase\_gym/server/api/recordings.py            |       33 |        5 |     85% |24-25, 27, 29, 41 |
| src/phrase\_gym/server/api/settings.py              |       18 |        2 |     89% |     22-23 |
| src/phrase\_gym/server/app.py                       |       78 |        0 |    100% |           |
| src/phrase\_gym/server/boundary.py                  |       61 |        6 |     90% |72-73, 78, 81-82, 92 |
| src/phrase\_gym/server/coach\_api\_contracts.py     |       14 |        0 |    100% |           |
| src/phrase\_gym/server/coach\_cards.py              |       24 |        1 |     96% |        64 |
| src/phrase\_gym/server/coach\_inbox.py              |       30 |        0 |    100% |           |
| src/phrase\_gym/server/coach\_requests.py           |      105 |        3 |     97% |97, 102, 177 |
| src/phrase\_gym/server/completion.py                |       90 |        1 |     99% |       118 |
| src/phrase\_gym/server/contracts.py                 |       61 |        0 |    100% |           |
| src/phrase\_gym/server/current\_practice.py         |       25 |        0 |    100% |           |
| src/phrase\_gym/server/daily.py                     |       30 |        0 |    100% |           |
| src/phrase\_gym/server/deletion.py                  |       32 |        0 |    100% |           |
| src/phrase\_gym/server/extra.py                     |       34 |        0 |    100% |           |
| src/phrase\_gym/server/facts\_contracts.py          |       14 |        0 |    100% |           |
| src/phrase\_gym/server/file\_cleanup.py             |       44 |        0 |    100% |           |
| src/phrase\_gym/server/import\_notices.py           |       16 |        0 |    100% |           |
| src/phrase\_gym/server/importer.py                  |       54 |        1 |     98% |        79 |
| src/phrase\_gym/server/lesson\_choices.py           |       26 |        0 |    100% |           |
| src/phrase\_gym/server/library.py                   |       42 |        0 |    100% |           |
| src/phrase\_gym/server/main.py                      |       39 |        7 |     82% |16-20, 24, 49 |
| src/phrase\_gym/server/phrase\_counts.py            |       12 |        0 |    100% |           |
| src/phrase\_gym/server/phrase\_practice.py          |       30 |        0 |    100% |           |
| src/phrase\_gym/server/practice\_contracts.py       |       30 |        0 |    100% |           |
| src/phrase\_gym/server/practice\_facts.py           |       50 |        0 |    100% |           |
| src/phrase\_gym/server/practice\_selection.py       |       46 |        1 |     98% |        81 |
| src/phrase\_gym/server/practice\_state.py           |       32 |        1 |     97% |        57 |
| src/phrase\_gym/server/practice\_today.py           |       44 |        1 |     98% |        71 |
| src/phrase\_gym/server/practice\_views.py           |       59 |        1 |     98% |       149 |
| src/phrase\_gym/server/publication.py               |       64 |        0 |    100% |           |
| src/phrase\_gym/server/recording\_store.py          |       50 |        2 |     96% |    42, 71 |
| src/phrase\_gym/server/recording\_views.py          |       12 |        0 |    100% |           |
| src/phrase\_gym/server/records.py                   |       29 |        0 |    100% |           |
| src/phrase\_gym/server/reference\_audio.py          |       42 |        6 |     86% |23-25, 52, 54, 56 |
| src/phrase\_gym/server/scheduling.py                |       59 |        1 |     98% |        48 |
| src/phrase\_gym/server/schema\_upgrade.py           |       38 |        0 |    100% |           |
| src/phrase\_gym/server/settings.py                  |       27 |        2 |     93% |     23-24 |
| src/phrase\_gym/server/settings\_store.py           |       18 |        0 |    100% |           |
| src/phrase\_gym/server/storage.py                   |      102 |        2 |     98% |   74, 145 |
| src/phrase\_gym/server/streak.py                    |       23 |        0 |    100% |           |
| src/phrase\_gym/server/view\_actions.py             |       53 |        0 |    100% |           |
| **TOTAL**                                           | **4025** |  **175** | **96%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/andgineer/phrase-gym/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/andgineer/phrase-gym/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/andgineer/phrase-gym/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/andgineer/phrase-gym/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Fandgineer%2Fphrase-gym%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/andgineer/phrase-gym/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.