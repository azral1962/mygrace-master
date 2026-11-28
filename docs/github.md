# Private GitHub repository

Proposed remote: `https://github.com/azral1962/mygrace` (not verified or created). Create an empty **private** repo first, without initial README/license. After reviewing all files and rights, run from this directory:

```sh
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Consolidate MyGRACE research snapshots v0.7.0"
git remote add origin https://github.com/azral1962/mygrace.git
git push -u origin main
git tag v0.7.0
git push origin v0.7.0
```

If GitHub CLI is installed, `gh auth login` and `gh repo create azral1962/mygrace --private` can replace manual repository creation. Never paste a token into chat or commit it. If the repository already exists, clone and reconcile rather than force push. Check repository visibility and Actions permissions. Historical tags are not manufactured: imported snapshots are not original Git commits. Review all archive contents and copyright before push; no license granted here.
