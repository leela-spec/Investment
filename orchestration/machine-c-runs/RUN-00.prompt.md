RUN-00: smoke test for the Goose route in the Machine C run folder. Change no file except the report below.

1. Write /mnt/c/GitDev/Investment/orchestration/machine-c-runs/runs-out/RUN-00.md with exactly these lines:
   - `agents_md_loaded:` yes if your context contains the phrase "No Automated Trading", else no.
   - `global_rules_loaded:` yes if your context contains the phrase "apex_contract", else no.
   - `windows_python:` the first line of `/mnt/c/GitDev/Investment/.venv/Scripts/python.exe -I -c "import sys; print(sys.version)"`.
   - `register_items:` the output of `/mnt/c/GitDev/Investment/.venv/Scripts/python.exe -I -c "import json; print(len(json.load(open(r'C:\GitDev\Investment\data\action_watch_register.json', encoding='utf-8'))['items']))"`.
   - `qmd_windows:` the first line of `cmd.exe /c "qmd search transcript -c investment -n 1"` (if the collection name is wrong, write the first line of `cmd.exe /c "qmd collection list"` instead).
2. Reply with one line: RUN-00 OK.
