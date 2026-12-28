# Verify missing dependency ratings

The owner asked whether CircleCI can "just reference GH data" and approved implementation.
CircleCI must verify unrated Python findings against public GitHub advisories without credentials.
Block high, critical, conflicting or unverified results. Log verified lower ratings.
Test the Pillow finding and failure paths. Leave approval and merge to the owner.
