'''Allow ``python -m sods``.'''

from __future__ import annotations

from sods.cli.main import main

raise SystemExit(main())
