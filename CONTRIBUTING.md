# Contributing to NexGoAI

## Branch model

`main` is the only long-lived branch and the GitHub default branch. Keep it
deployable and do not push directly to it.

Create a short-lived branch from the latest `origin/main` for each task:

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/short-description
```

Use `fix/short-description` for bug fixes and `docs/short-description` for
documentation-only changes.

## Development checks

Run the relevant checks before committing.

Backend:

```bash
python -m compileall -q backend
python -m unittest discover -s backend/tests -v
```

Frontend:

```bash
cd frontend
npm ci
npm run lint
npm run build
```

## Commit and pull request

Commit focused changes with a descriptive prefix, for example:

- `feat: add document upload progress`
- `fix: handle empty retrieval results`
- `test: cover agent plan validation`
- `docs: describe local PostgreSQL setup`

Push the feature branch and open a pull request with:

- Base branch: `main`
- Compare branch: your feature branch
- A summary of behavior changes
- Tests executed and their results
- Any migration, configuration, security, or deployment considerations

Merge only after required checks pass and the changes have been reviewed. Delete
the feature branch after the pull request is merged.

## Repository hygiene

- Never commit `.env`, API keys, database passwords, or other secrets.
- Do not commit virtual environments, `node_modules`, or generated build output.
- Avoid mixing unrelated features in one pull request.
- Do not rewrite or force-push shared branch history.
- Keep experimental or unfinished features behind explicit boundaries and document
  their limitations.
