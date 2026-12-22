# Error Catalog — emllm/dun

Consumer error catalog required by the `wellmanifest/logs` standard for `emllm/dun`.

## Emitted Error Codes

No custom uppercase error codes are currently emitted directly by `src/dun/`. Operational failures currently surface through standard Python exceptions across CLI, LLM analysis, processing, routing, and task validation modules (`src/dun/cli.py`, `src/dun/llm_analyzer.py`, `src/dun/processor_engine.py`, `src/dun/routing.py`, and `src/dun/task_validator.py`).

| Code | Runbook | Summary |
| --- | --- | --- |

## Runbook Registration Rule

Per `wellmanifest/logs`, whenever `src/dun/` introduces a custom structured error code `{CODE}`, it must be registered in the table above with a corresponding `errors/{CODE}.md` runbook.
