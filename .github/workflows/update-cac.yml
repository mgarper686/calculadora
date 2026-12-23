name: Guardar CAC 40 (velas de 1 hora y 15 minutos)
on:
  schedule:
    - cron: "5,20,35,50 6-16 * * 1-5"
    - cron: "9,39 17 * * 1-5"
  workflow_dispatch: {}
permissions:
  contents: write
concurrency:
  group: cac
  cancel-in-progress: false
jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python scripts/update_cac.py
      - name: Guardar cambios
        run: |
          git config user.name "precios-bot"
          git config user.email "precios-bot@users.noreply.github.com"
          git add historial-cac.json
          if ! git diff --cached --quiet; then
            git commit -m "Actualizar CAC"
            for i in 1 2 3; do
              git pull --rebase origin main && git push && break
              sleep 5
            done
          fi
