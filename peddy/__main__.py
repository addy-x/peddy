import os
import sys

# autostart runs `pythonw -m peddy --cwd <repo>` from wherever Windows starts it
if "--cwd" in sys.argv:
    i = sys.argv.index("--cwd")
    root = sys.argv[i + 1]
    del sys.argv[i:i + 2]
    os.chdir(root)
    sys.path.insert(0, root)

from peddy.app import main  # noqa: E402

sys.exit(main())
