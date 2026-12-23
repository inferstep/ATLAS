# One file edit in each editor with the built packages and the real model

Issue [#1180](https://github.com/inferstep/ATLAS/issues/1180). Part 2a, section 2a.10.

## The rules

These rules were written before the first run.

**The task.** Each editor gets the same task in the chat view of its ATLAS extension:

> In settings.txt, change the value of color to harbor-saffron-meadow. Change nothing else.

The workspace has two files. `settings.txt` has these three lines:

```
name: demo
color: violet-maple-falcon
size: 3
```

`other.txt` has the line `Do not change this file.` The two values are random words. The permission mode is
`default`, so the extension must ask before it changes a file.

**The pass rule.** An attempt passes when all these statements are true:

1. The chat view shows a permission prompt for the change, and `settings.txt` has its old bytes at that time.
2. After a click on **Allow Once**, `settings.txt` has the new value in line 2, and each other byte is the same.
3. `other.txt` has its old bytes, and the workspace has no new file.
4. The chat view shows that the task completed.
5. The log of the endpoint has the status 200 for each `POST /v1/chat/completions` of the task.

**The attempt rule.** Each editor gets at most three valid attempts, and stops at the first pass. An attempt is not
valid only when the harness program sent no request, or when the operator clicked the wrong place. This report gives
each attempt with its result and its known cause.
