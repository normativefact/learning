"""Everything that touches disk. Imports model/ only.

- config.py    the vault's learn.toml -> Config
- paths.py     where state lives (outside the vault, so answer keys stay hidden)
- jsonio.py    atomic JSON and JSONL helpers
- courses.py   course YAML -> model.topics.Course (vault courses/ first, then packaged)
- repo.py      StateRepo: learner model, session state, items, answer keys, attempts, disputes
- notes_io.py  read and write session notes inside the vault
"""
