"""Start `python -m triage` from a copy of this script: first argument is the repository root."""
import sys

sys.path.insert(0, sys.argv[1])
del sys.argv[1]
from triage.cli import main  # noqa: E402

raise SystemExit(main())
