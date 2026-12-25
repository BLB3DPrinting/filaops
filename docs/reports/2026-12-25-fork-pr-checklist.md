AUTO MODE

# PR checklist gate on fork pull requests

`core-pr-checklist` failed on PRs 1150, 1151 and 1152 with "No matching open PR. Rerun for the
current head." The script looked the pull request up with GitHub's commit-to-PR endpoint, which
returned an empty list for these fork commits and for fork PR 1009. It returned same-repository
PR 1149 normally.

The script now lists the open pull requests, page by page, and matches the head commit. It still
uses no token. The description rules are unchanged.

## After merge

CircleCI runs the script from the pull request's own branch. PRs 1150, 1151, 1152 and 1009 need an
update from `main` before their check can pass. A rerun alone is not enough.

## Pending for the board

The board address was not available to this session.

1. CI and releases row: the checklist gate now finds fork pull requests. Next step: owner review and
   merge, then update PRs 1150, 1151, 1152 and 1009 from `main`. State: waiting-owner.

## Checks before submission

- scripts.ci.test_pr_checklist passed 10 tests. The new fork test fails against the old script.
- The script passed against the live PRs 1150, 1151 and 1152.
- git diff --check passed.

## Status checks

Not run yet when this report was committed.
