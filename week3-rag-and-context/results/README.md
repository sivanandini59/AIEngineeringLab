# results/

Your team's runs are saved here, and you commit them: they're part of your Week 3 checkpoint.

| File | Written by | What it is |
|---|---|---|
| `lab1_v1_whole-folder_….json`, `lab1_v2_…` | `uv run lab1_whole_folder.py` | Lab 1's score cards: the whole folder in every prompt |
| `lab2_v2_keyword-top5_….json`, `lab2_v2_meaning-top5_…` | `uv run lab2_search.py` | Lab 2's score cards: 5 pages found by search |
| `lab3_…_meaning-top3-paragraph-rerank_….json` and the like | `uv run lab3_beat_your_number.py` | Lab 3's runs; the name says the prompt version and the settings |

Each file keeps the prompt's version **and its words**, the settings, the score (the middle of the runs, with every run's score), the cost, and every answer with the pages it was given. A new run with the same prompt version, settings and model replaces the old file.

If you change the prompt's words but forget its version line, the next run stops before it spends anything and asks for a new version, so two different prompts are never saved under one name.

Nothing secret ever goes in this folder: your keys stay in `.env`, which git ignores. The search database lives in `chroma/`, which git also ignores; delete it any time and it rebuilds itself.
