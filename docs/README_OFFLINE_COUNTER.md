# Test the offline daily counter

Run these commands from the Rad-Data checkout on the development workstation with Python 3.13. This demo uses a saved synthetic report and local SQLite files. Once the dependencies are installed, the replay and app work offline.

## 1. Prepare the environment

On macOS or Linux:

    python3.13 -m venv .venv
    source .venv/bin/activate

On Windows PowerShell:

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1

If the checkout already has a working virtual environment, activate it and continue.

    python -m pip install -r requirements.txt -r edge/requirements.txt

For a disconnected workstation, install from a wheel directory prepared for the same OS and Python version:

    python -m pip install --no-index --find-links /path/to/wheels -r requirements.txt -r edge/requirements.txt

## 2. Configure the demo

The following creates a local config next to rad_data.json. If rad_data.local.json already exists, add daily_counter to that file manually and preserve its existing settings.

    python -c "import json,pathlib; p=pathlib.Path('rad_data.json'); cfg=json.loads(p.read_text()); cfg['daily_counter']='demo/generated/counter.sqlite'; open('rad_data.local.json','x').write(json.dumps(cfg,indent=2))"

Keep the same test key for all replays in this session. On macOS or Linux:

    export RAD_DATA_CONFIG=rad_data.local.json
    export RAD_EDGE_KEY_HEX=$(python -c "import secrets; print(secrets.token_hex(32))")

On PowerShell:

    $env:RAD_DATA_CONFIG = "rad_data.local.json"
    $env:RAD_EDGE_KEY_HEX = python -c "import secrets; print(secrets.token_hex(32))"

## 3. Replay the saved report

    python -m edge --db demo/generated/edge.sqlite radfetch edge/fixtures/daily_counter.html --issuer demo --sender station --report-date 2026-12-03 --observed-at 2026-12-03T10:00:00-08:00 --counter-db demo/generated/counter.sqlite

The output should report six raw rows, one identical duplicate, one withheld accession and one eligible accession for demo_rad01. Repeating the command gives the same count. Use a separate counter file per sender and issuer. Supply the time the source snapshot was captured, including its offset.

## 4. Open My Data

    python -m streamlit run app.py --server.address localhost

Choose **My data**, select the demo_rad01 member account and set **Pacific report date** to **December 3, 2026**. Expect **1** provisional completed accession. Switch to demo_rad03 to see **0**. Select an unimported date to see a waiting message. The historical fixture displays a freshness notice. The default freshness threshold is 60 minutes; set counter_stale_minutes in your local config to change it.

The counter reads its own SQLite database with a reader-scoped query. No running collector, XML feed, remote receiver or transport worker is required. Close Streamlit with Ctrl+C.

## 5. Exercise rejection, recovery and zero results

    python -m unittest -v edge.test_counter
    python -m unittest discover -s edge -t .

The focused test uses a temporary database. It replays a duplicate, switches reader scope, rejects a partial refresh, displays the last valid count and warning, then accepts a later zero-result POST. A late replay of the old snapshot preserves the newer zero. See [the edge runbook](EDGE.md) for the zero-result sidecar format. The personal counter reports provisional PHP accessions. Clinical first-final verification still requires independent Fluency reconciliation.
