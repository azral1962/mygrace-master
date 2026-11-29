# Local Git and optional private GitHub repository

Local Git is initialized on `main`. The first commit preserves the original
v0.7.0 import; a subsequent commit and local v0.7.1 tag record Phase 1.
The integrated local-model workflow is recorded by local tag v0.8.0.
No remote is configured or pushed. Inspect with `git status --short`,
`git log --oneline`, and `git show v0.8.0 --stat`.

Proposed remote: `https://github.com/azral1962/mygrace` (not verified or created).
For a separately authorized future upload, create an empty **private** repo
without initial README/license. After reviewing files, rights and destination:

```sh
git remote add origin https://github.com/azral1962/mygrace.git
git push -u origin main
git push origin v0.8.0
```

If GitHub CLI is installed, `gh auth login` and `gh repo create azral1962/mygrace --private` can replace manual repository creation. Never paste a token into chat or commit it. If the repository already exists, clone and reconcile rather than force push. Check repository visibility and Actions permissions. Historical tags are not manufactured: imported snapshots are not original Git commits. Review all archive contents and copyright before push; no license granted here.

On this managed machine the sandbox account differs from the workspace owner.
Baseline commands used a path-specific `safe.directory` override; no global
ownership exception was installed. A normal owner session should not need it.
