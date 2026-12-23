# Two more checks for the tenant restore lab

This supplemental build is based on the [public code](https://github.com/byteguts/tenant-restore-lab/tree/1fcc7364c684e35fe511ba5f40e041e6bd3c51cb). It adds this page and observe_restore.py. The main README explains Docker and PostgreSQL requirements. Use a disposable local environment and fictional data. Run from this folder with Python 3.11+ and Docker Desktop in Linux container mode. Load the postgres:16-alpine image first.

## Can I refresh before the fourth insert?

Run `python observe_restore.py --pause`. Visit the loopback address in the terminal. Select Live, Forma and Refresh, then return to the terminal and press Enter. Do not select Restore Forma during this test. To run both checks without manual steps, omit the flag.

The writer sees three projects inside the transaction. An independent reader sees zero. The web server's /state request completes while the writer still sees three. Only then does the fourth insert fail. After rollback, the writer sees zero too. The default demo814.py runs its checks under a web lock, so a browser refresh can wait until the entire experiment has finished. The recording uses a separate database session. This script recreates that order.

## Can two different mistakes produce the same comments?

The next check first runs the original import. It then swaps only the titles of tasks 101 and 102 while keeping the keys and comments unchanged. Look for zero differing comment rows and four differing task rows, two missing and two unexpected. The sign-off appears under the wrong feature. Both probes roll back. A final clean import checks the original state of Forma and the later state of Nord.

## Where did reference_notes go?

In the film the inspection query runs within the session that created the temporary table. A new psql connection after trial3.py finishes cannot access it. The on-screen filter id=2 identifies a single comment in the teaching fixture. The full comment key is (firm, project, task, id). For arbitrary data, compare whole rows in both directions. The script's formatted summary is derived from trial3.json. Do not treat this example as a recovery tool for production.
