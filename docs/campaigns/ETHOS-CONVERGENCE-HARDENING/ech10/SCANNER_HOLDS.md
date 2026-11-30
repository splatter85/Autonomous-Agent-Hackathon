# ECH-10 scanner holds: dispositions

Source: ech10/fixture-bytes. Four files were held for a private-path indicator. Each file was read in full around every
path-like string. No sensitive value is quoted here; hits are described.

Result: all four are kind (a), false positives. No file was changed, so behaviour is unchanged by construction.

| File | Indicator | Kind | Lines | Why it is portable |
| --- | --- | --- | --- | --- |
| runtime/ethos/README.md | private-artifact-path | (a) | 105 | Documents the key location as the `%USERPROFILE%` variable plus the folder `.ethos-owner/<desk-name>.key`. The user part is an environment variable and the file name is a placeholder. The same sentence says the tool refuses to place the key in the desk, a role cwd, the Hermes home, OneDrive or a Git work tree. |
| runtime/ethos/install.json | private-artifact-path | (a) | 56 | The `owner_ledger_dir` description says the default is `%USERPROFILE%/.ethos-owner/<desk-name>`. Variable and placeholder only. Every other path in the file is an angle-bracket placeholder (`<desk root>`, `<checkout>`). |
| runtime/ethos/owner_controls.py | private-artifact-path | (a) | 8, 61, 74, 104-112, 638 | Code that computes the location at run time from `ETHOS_OWNER_HOME` or `Path.home()`, from `HERMES_HOME`, and from the `OneDrive*` environment variables. `refuse_shared_location` is a guard that rejects keys and ledgers placed in a shared or synced location, so it detects private paths and does not embed one. Line 638 is help text using `%USERPROFILE%` and `DESK` placeholders. No literal user name or drive path occurs anywhere in the file. |
| runtime/ethos/plugins/ethos-role-scope/__init__.py | private-home-path | (a) | 467 | A comment whose example is a Windows path under a `Users` folder with the one-letter placeholder user `x` and a generic folder name. It is an illustration of a root containing a space, not a real home. The plugin code itself takes the desk root from settings. |

Checks run: a search of the four files for the owner's account name and for the project's folder names found nothing; a
search for drive-letter, `Users`, `home`, `AppData` and `OneDrive` strings found only the items above.

Recommendation to the scanner owner: allow-list the guard (`refuse_shared_location`), the `%USERPROFILE%` and `.ethos-owner`
documentation strings, and the `C:/Users/x/` example, or match on real user names rather than on the path shapes.
