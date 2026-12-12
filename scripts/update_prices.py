name: Actualizar precios
on:
  schedule:
    - cron: "7 13-21 * * 1-5"       # acciones: cada hora en horario de bolsa (UTC)
    - cron: "37 22,2,6,10 * * *"   # resto del dia: cada 4 horas
  workflow_dispatch: {}            # boton "Run workflow" para probar a mano
permissions:
  contents: write
concurrency:
  group: prices
  cancel-in-progress: true
jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python scripts/update_prices.py
      - name: Guardar cambios
        run: |
          git config user.name "precios-bot"
          git config user.email "precios-bot@users.noreply.github.com"
          git add prices.json
          git diff --cached --quiet || (git commit -m "Actualizar precios" && git push)
