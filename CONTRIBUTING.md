# Contributing

Thanks for helping! Issues and pull requests are welcome in English or Spanish.

## Setup

```bash
git clone https://github.com/Pdrojp/longcut.git
cd longcut
pip install -e ".[dev]"
pytest
ruff check .
```

The render tests need ffmpeg on your PATH; they are skipped otherwise.

## Guidelines

- Keep the CLI scriptable: plain files in, plain files out, clear error messages.
- Every second of output must come from the source video. No features that generate or
  alter what a speaker said.
- **Never commit real footage, transcripts or client material**, not even in tests. Use the
  synthetic fixtures in `tests/`.
- Add a test for each bug fix or new option.
