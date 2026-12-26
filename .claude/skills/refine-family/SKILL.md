---
name: refine-family
description: Run a refinement pass over one or more aircraft families' parametric card art in the ADS-B Card Collector, family by family, with before/after sheets for approval. Use for "refine the 737 family", "do the next family", "refine the E175 and A220", or "which families still need work?".
argument-hint: family names or ICAO codes (e.g. "737", "E175 A220"), "next [N]", or "status"
---

# Refine family

Runs the user-approved refinement method over whole families. For each type, the drawing
work itself follows the **generate-three-view-vector-image** skill. Read its `SKILL.md`
(`.claude/skills/generate-three-view-vector-image/SKILL.md`) before starting, and use its
scripts (`.claude/skills/generate-three-view-vector-image/scripts/`). This skill adds:
- choosing families;
- running several in one pass;
- keeping their changes separate;
- one review round for the user.

## 1. Pick the families

```
python3 .claude/skills/refine-family/scripts/families.py            # unrefined families, most cards first
python3 .claude/skills/refine-family/scripts/families.py --family 737
python3 .claude/skills/refine-family/scripts/families.py --all      # include finished families
```

Each family shows its codes, how many cards the user has of each, whether the type is
refined (recorded in `models.MEASURED`), and which outline is traced. `(other)` groups are types grouped by manufacturer.

| argument | what to do |
|---|---|
| `status` | show the list, summarise it, and stop |
| `next [N]` | take the top N unrefined families, 1 by default; ordered by cards the user owns |
| names or codes | match them against the list and resolve each to its family's codes |

Decide the members per family:
- Refine variants that share a wing and tail together.
- A sibling with its own wing (E170/E175 versus E190/E195), or a separate generation
  (737 Classic versus NG versus MAX), is its own family. Do it in the same pass only if the
  user asked for it; otherwise keep it on its old spec.

Before measuring, tell the user in one or two lines what you'll cover and anything that
limits the result:
- **Traced types** keep drawing their traced outline in the default art style, so the
  refinement shows only in the "parametric" style. Ask whether to drop the trace once the
  parametric drawing is better.
- **Missing official data** for a variant.

Only ask when the choice really changes the work; otherwise state your default and go.

## 2. One branch for the pass

- Create the branch from an up-to-date `main`: `git checkout -b refine-<short names>`.
- Keep a single base worktree for the whole pass:
  `regress.py --keep <scratch>/base --expect ...` creates it on the first run and reuses it
  afterwards.

## 3. Per family, in turn

Follow generate-three-view-vector-image steps 1–5 for the family:
1. references, official planning manual first;
2. measure;
3. spec in metres with a source comment, and each measured code added to `MEASURED` in
   `models.py` (that record, not the spec's fields, is what `families.py` calls refined);
4. overlays for side, plan and head-on;
5. regression check.

While doing so:
- Run `regress.py --expect` with **all families done so far in this pass**, so a later
  family can't move an earlier one unnoticed.
- Note per family:
  - what was wrong, with numbers;
  - sources and caveats;
  - which siblings stayed on the old spec;
  - any new `draw.py` field. A field that helps every type gets a class default (see
    generate-three-view-vector-image step 3). It goes in as its own commit before the
    family, with before/after sheets across classes. The family's regression check then
    runs against that commit, so it shows only the families of this pass.
- Keep the user posted with a short line when a family is measured and when it fits.
- Don't commit between families. If a family runs into trouble, stop that family, report
  what's missing, and carry on with the others. Examples of trouble: no usable references,
  or a shape the Spec can't express that needs a decision.

## 4. Review round

After the last family:
1. Run the tests: `python3 -m unittest discover -s tests -t .`.
2. Restart the web service: `sudo -n /usr/bin/systemctl restart adsflightlog-web`.
3. Make sheets per family:
   `sheet.py CODES --out <scratch>/<family> --old <scratch>/base`.
4. Send each family's side sheet, one overlay and the plan/head-on sheet with SendUserFile.
5. Give a short summary per family:
   - what changed, with numbers;
   - sources;
   - caveats;
   - the traced-style note if it applies.

Then ask which families to commit.

## 5. On approval

- **Commit per approved family**, one commit each, with a message that names the sources.
  Families the user wants changed stay uncommitted on the branch until they're right.
- Before every commit, scan the staged diff for personal values: location, zones, Drive
  IDs, credentials.
- Merge only when the user says so:
  1. `git checkout main && git merge --ff-only <branch> && git push`;
  2. delete the branch;
  3. `git worktree remove --force <scratch>/base`.
- If some families are still open, leave the branch for them and say so.
- Update the memory note on the parametric refinement: families done, sources, gotchas,
  and what's next by cards.
