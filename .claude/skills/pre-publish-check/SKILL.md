---
name: pre-publish-check
description: Check the repo is safe to make public or push. Use before every push, release or post.
---

Use the `publish-reviewer` subagent with the diff or the files to check, then report its findings.
Block the push if it finds secrets, real personal data, or anything that is not synthetic.
