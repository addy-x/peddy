import os
import sys

# autostart runs `pythonw -m peddy --cwd <repo>` from wherever Windows starts it
if "--cwd" in sys.argv:
    i = sys.argv.index("--cwd")
    root = sys.argv[i + 1]
    del sys.argv[i:i + 2]
    os.chdir(root)
    sys.path.insert(0, root)

if "--teams" in sys.argv:       # the button in Teams runs apart from the pet, see peddy/teams
    from peddy.teams.button import main  # noqa: E402
else:
    from peddy.app import main  # noqa: E402

sys.exit(main())
