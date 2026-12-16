# ion-repo#T-448 · A CI verdict belongs to the content, not the commit
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: todo
- **Opened**: 2026-11-09
- **Effort**: M · **Owner**: — · **Due**: —
- **Release**: v0.5.8
- **Origin**: `/learn:distill` of the sessions of 2026-11-03 to 2026-11-09, `57c3cbef` 15:14-16:12, `76f22c77` 13:21: full runs of 20 to 50 minutes restarted for a note or a changelog line

- [ ] Key each job's verdict on the hash of the files it reads; a job whose files did not change keeps its verdict.
- [ ] The deployment guard accepts a green verdict for the same tree.
