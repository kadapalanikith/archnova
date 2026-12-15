"""Layout generation (Phase 5 M3, ADR-030): programme + site → candidate designs.

``engine.generate_layouts`` makes single-floor designs on rectangular buildable
areas. In order: ``envelope`` (where rooms may go), ``search`` with ``slicing``
(who is next to whom, and how big), ``sizing`` (which sizes give way), ``fittings``
(doors and windows), ``realise`` (the design document), Phase 4 and M2, ``gate``
(good enough to offer?) and ``diversity`` (different enough to offer together?).
"""
