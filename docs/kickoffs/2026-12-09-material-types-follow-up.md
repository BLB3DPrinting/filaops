# Kickoff: Material Types editor follow-up

Date: 2026-12-09. Owner request (project chat, after trying the editor from
#1116 on a local Docker copy at main 84773eb7), passed on by the coordinator.

## Scope

1. Field labels in the add/edit dialog are unreadable: fix.
2. Help text for confusing fields (price multiplier, strength 1 to 10, and
   others that need it).
3. Process list: offer processes already in the data. A real process
   catalog shared with work centers and printers is out of scope; it belongs
   with the vinyl work on the unit rebuild front.
4. Standard type codes: upper case, spaces and hyphens to underscores, in the
   editor, its API and the materials CSV import. Existing codes not renamed,
   duplicates not merged; list likely duplicates read only.
5. SKU format for new material items: `MAT-{process}-{type}-{color}`
   (owner chose this on the decision card, 2026-12-09 15:36Z). Existing SKUs
   not renamed and still found.

## Out of scope

Vinyl sheets and any non-filament material (unit rebuild front). Merging
existing duplicate types (owner decision, touches items and inventory).
No migrations (uom-rebuild owns 107 and 108).
