
name: Translate News Headlines

on:
  workflow_dispatch:
  workflow_run:
    workflows:
      - Fetch Art and Architecture News
    types:
      - completed

permissions:
  contents: write

concurrency:
  group: translate-news
  cancel-in-progress: false

jobs:
  translate:
    if: >
      github.event_name == 'workflow_dispatch' ||
      github.event.workflow_run.conclusion == 'success'

    runs-on: ubuntu-latest
    timeout-minutes: 45

    steps:
      - uses: actions/checkout@v4
        with:
          ref: main

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Cache translation models
        uses: actions/cache@v4
        with:
          path: |
            ~/.local/share/argos-translate
            ~/.cache/argos-translate
          key: argos-models-v1-${{ github.run_id }}
          restore-keys: |
            argos-models-v1-

      - name: Install dependencies
        run: |
          pip install argostranslate langdetect

      - name: Translate headlines
        run: python translate_news.py

      - name: Save translations
        run: |
          git config user.name "Translation Bot"
          git config user.email "translation-bot@users.noreply.github.com"
          git add translations.json
          if ! git diff --cached --quiet; then
            git commit -m "Update Japanese headlines"
            git pull --rebase origin main
            git push origin main
          fi
