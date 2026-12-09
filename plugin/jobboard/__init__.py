"""Job Board: one page for the batch jobs, fits, tests and open decisions of a research project.

Reads only: the scheduler's job list, the fit folders you name in jobboard.toml, and the registry of tests and
discussions (one small JSON file per item). Writes a snapshot (out/snapshot.json) and the page that draws it.
"""
__version__ = '0.1.0'
