# Zero-value journal entries

The owner asked: "we really need to get these things ironed out and dont stop until they are fixed."

A stock change worth less than a cent makes a journal line that is zero on both sides. Migration 044's check refuses it, and everything in the
same transaction is undone. The test suite can't see it, because its tables come from the models and the check is only in the migration.

Done means:

- The stock movement is recorded and no journal entry is made, for every caller, fixed in one place.
- An entry that has value is posted as before. An entry that doesn't balance is still refused.
- The models carry the checks the migrations make, and a test fails if one is missing again.
- One pull request. No migration, no change for rows already posted.
