"""Shared build code for the user tests' version library (usertest3 and later).

    library.py     where versions live, reading, writing (never overwriting), the browser index
    schema.py      version.json fields, kinds and statuses, and their checks
    snapshot.py    git: full hashes, branch checks, a commit's engine/ and game/ in a temporary folder
    runner.py      runs inside such a snapshot with that commit's engine: page captures and icon sets
    transforms.py  pin transforms of a captured version (menu_top, outline_furniture)

Nothing here imports the game at module level: captures always run in a separate process on the
commit they name, so a version's pins come from that commit's own engine.
"""
