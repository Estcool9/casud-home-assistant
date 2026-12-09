# Contributing

Run `python -m pip install -r requirements.txt` and `python -m unittest discover -s tests -v`. Include synthetic regression tests for ambiguous streets, changed PDFs, year rollover, outages, cache preservation, completion and ICS UIDs. Keep household data out of issues and commits. An extraction regression should identify only the public sector/year/PDF. CI also runs Hassfest and the HACS validator when the repository is public.

