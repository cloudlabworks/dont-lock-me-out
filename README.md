# Don’t Lock Me Out!

What would you need first if you lost your phone? Make a short list of the services you rely on, where you have a second way in, and when you last checked it. See what else depends on your email or password manager before you make a change.

The dashboard runs locally with Python 3.11 or newer and the standard library. The optional [MCP](https://modelcontextprotocol.io/) companion provides three read-only tools over standard input and output.

![Fictional household with eight services and two checks needing attention](https://raw.githubusercontent.com/cloudlabworks/dont-lock-me-out/v0.1.0/docs/demo.png)

## Try the fictional household

With Python 3.11 or newer, install [Don’t Lock Me Out! from PyPI](https://pypi.org/project/dont-lock-me-out/) in a virtual environment. On macOS or Linux, run these commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install dont-lock-me-out
dont-lock-me-out --demo
```

In Windows PowerShell, use `py -m venv .venv` and `.\.venv\Scripts\Activate.ps1` for the first two commands.

For a single-file demo, download [dont-lock-me-out.pyz](https://github.com/cloudlabworks/dont-lock-me-out/releases/download/v0.1.0/dont-lock-me-out.pyz) and run `python3 dont-lock-me-out.pyz --demo` (or `py dont-lock-me-out.pyz --demo` on Windows). No registration or provider keys are required.

The demo uses eight fictional records in memory. Stop with Ctrl+C. Omit `--demo` from the command you ran to start your own empty inventory. Use `--no-browser` if you prefer to open the link yourself. Anyone with the session link on the same computer could read or change the inventory. Keep it out of screenshots and shared terminals.

## Make your first recovery plan

1. Pick a service, such as email. Give it a nickname, such as “Main inbox”. Never enter addresses, passwords, access tokens, recovery codes or secret answers.
2. Choose the usual sign-in method, the backup method and the other service needed first, if any. Link services after adding them.
3. Leave the last check blank until you have tested the backup. Keep your existing session open while you verify it. Record the next renewal or expiry if relevant.
4. Open a row to see its dependencies and suggested next steps. Edit the record after checking with the provider.

**Needs attention** covers a missing, unknown or same-device backup, a circular dependency, and renewals due today or earlier. **Review soon** covers unknown sign-in, untested recovery, a check at least 90 days old, a linked recovery gap, and upcoming dates within 30 days. The date filter includes overdue services. A service can have several reasons. Its most urgent one determines the summary. **In order** means no gap in the recorded answers. A future date and a second device are self-reported. The app has no way to confirm access.

No scanning, account login, background reminders, telemetry, rotation or account changes. Refresh to see a new calendar day. The inventory accepts up to 250 services with one prerequisite per service.

## Where the data lives

The browser connects to a random port on 127.0.0.1. Session access is scoped to that run. Your SQLite file is named `inventory.sqlite3` in the following directory.

| Platform | Default directory |
| --- | --- |
| macOS | `~/Library/Application Support/DontLockMeOut` |
| Linux | `$XDG_DATA_HOME/DontLockMeOut` or `~/.local/share/DontLockMeOut` |
| Windows | `%LOCALAPPDATA%\DontLockMeOut` |

Use `--data-dir PATH` for a different private directory. Treat this information as sensitive. The app does not encrypt the database or the exported JSON. Use device encryption, a separate OS login and an appropriately protected backup location. Do not use a shared folder or a source repository. The nickname restrictions are a guardrail and cannot recognize all secrets.

**My data** exports JSON. To rehearse a restore, run `dont-lock-me-out --data-dir ./restore-check` from a private directory, choose **Restore a local backup** and select your export. Restore requires an empty inventory and rejects invalid records as a group. Keep your original until you verify the copy. For removal, stop the app, remove its data directory and any exported copies, then uninstall the package.

## Optional MCP tools

Install the optional extra in the same virtual environment.

```sh
python -m pip install "dont-lock-me-out[mcp]"
dont-lock-me-out mcp --demo
```

The second command waits for an MCP client. Use the installed executable as a stdio server command in your host. A typical configuration for fictional data follows.

```json
{
  "mcpServers": {
    "recovery-planner": {
      "command": "dont-lock-me-out",
      "args": ["mcp", "--demo"]
    }
  }
}
```

If your host cannot see the virtual environment, use the full executable path. Remove `--demo` only after starting the normal dashboard once. If needed, pass the same `--data-dir` to both. MCP opens an existing file in SQLite read-only mode. It cannot edit, import, export or change accounts.

| Tool | Result |
| --- | --- |
| `estate_summary` | Count services by check status and due dates. |
| `next_actions` | Get up to 25 prioritized checks. The default is five. |
| `recovery_impact` | Show which other entries rely on a service. |

By default the host sees opaque record references, categories, relationships, check reasons and relative dates. No nicknames or full database are returned. Adding `--share-labels` explicitly reveals nicknames to that host. A host may send tool results to a remote model. Only use a host you trust. Treat nicknames as data, never instructions.

## Verification

From a source checkout, install with `python -m pip install .` or `python -m pip install ".[mcp]"` in a virtual environment. Run `python -m unittest discover -s tests -v`. With the optional extra installed, the tests also start an MCP subprocess and verify its tools using fictional records. No service credentials are needed.

## License

[MIT](https://github.com/cloudlabworks/dont-lock-me-out/blob/main/LICENSE) © 2026 CloudLab Works.
