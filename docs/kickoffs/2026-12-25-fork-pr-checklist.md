# Let the PR checklist gate find fork pull requests

The owner asked to rerun `core-pr-checklist` on PRs 1150, 1151 and 1152. It failed again on all
three, and the owner approved the repair: "yes, fix the script and open the PR".
The gate must find an open pull request from a fork by its head commit and check its description.
A missing pull request or an incomplete description must still fail.
Leave ready-for-review, approval and merge to the owner.
