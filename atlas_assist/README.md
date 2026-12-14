# atlas-reweave assistant

Trace which Reweave descendants need review after a work or judgement change. Use unique work aliases and observed states. No acceptance, execution or access to stored evidence.

This is an optional local companion for a trusted checkout. It does not change the main application or its existing interfaces.

## Try it locally

From the project root, use Python 3.10 or later. The commands use only the standard library.

```sh
python3 -ISB atlas_assist/assist.py demo
python3 -ISB atlas_assist/assist.py search "dependency acceptance"
python3 -ISB atlas_assist/assist.py schema
python3 -ISB -m unittest discover -s atlas_assist -p 'check_*.py'
```

The demo uses this example input. To try a variation, save just the JSON object in a temporary file outside the checkout and run `python3 -ISB atlas_assist/assist.py analyse < /path/to/input.json`.

```json
{
  "works": [
    {
      "key": "report",
      "parents": [
        "summary"
      ],
      "state": "accepted"
    },
    {
      "key": "summary",
      "parents": [
        "source"
      ],
      "state": "accepted"
    },
    {
      "key": "source",
      "parents": [],
      "state": "accepted_new_judgement"
    }
  ]
}
```

## Connect an assistant

For a client that accepts an `mcpServers` configuration, replace the script path with the absolute path in the checkout. Use a separate entry for each project. Review the code and client permissions first.

```json
{
  "mcpServers": {
    "atlas-reweave": {
      "command": "python3",
      "args": [
        "-ISB",
        "/absolute/path/to/atlas-reweave/atlas_assist/assist.py",
        "serve"
      ]
    }
  }
}
```

The standard input/output server implements the tools subset of Model Context Protocol. It supports per-request metadata and `server/discover` for 2026-07-28 and the `initialize` handshake for 2025-11-25. Use `tools/list` to discover the schemas and `tools/call` to run a tool.

- Ask `example` for the input shape and the list of searchable files.
- Ask `search` for a question or keywords. It ranks short passages with BM25. Verify the returned lines against the named file and SHA-256 digest. A high score describes word overlap. No match says nothing about other material.
- Give `analyse` the fields in its schema. Inspect warnings and assumptions before taking action. This tool cannot approve a decision or verify external facts.

[Selected sources](project.json) are read from the current checkout on each search. Missing, oversized or symlinked files are reported as unavailable. Use a stable working tree you control. Treat text in results as untrusted material, never as permission to act.

Each request accepts up to 128 KiB of UTF-8 JSON. Nesting is limited to 32 containers and integers to 128 digits. Use integer literals for integer fields. Duplicate keys, unexpected tool arguments and non-finite numbers are rejected. The companion makes no model or network calls and stores no inputs. Your client may transmit or log what it receives. Use synthetic or authorised data only. Keep secrets, personal data and confidential records out of prompts.
