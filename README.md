# TMC-BCData

Hourly auto-syncing Battle Cats game-data mirror for TMC BCSFE-Python.

## Setup
1. Create a public GitHub repo named `TMC-BCData`.
2. Push these files to `main`.
3. Open **Actions -> Sync TMC-BCData -> Run workflow** once.
4. Set `GAME_DATA_REPO` in TMC `config.yaml` to:
   `https://raw.githubusercontent.com/ciggerates9-blip/TMC-BCData/main/metadata.json`
