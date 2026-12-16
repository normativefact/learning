# Provisional plan — meta-ethics goal

Status: provisional
Created: 2026-12-15
Goal: `study/goal.md`
Overview: `study/overview.md`
Map: `study/map.yaml`

**Current slice:** Stage 4 — T4 arguments and evidence (T3 check passed 0.95 on
2026-12-16; promote queued T4 orientation + check together).

### Stage 0 · Orientation (gate; no graded item)

- **Do:** Learner reads the one-page overview and replies confirm / correct /
  mark familiar. If they want a gap area (e.g., relativism) treated more
  deeply, record that and revise the plan before Stage 1.
- **Outcome:** The four territories and the capstone ladder are confirmed or
  corrected; familiarity marks and desired depth for gap areas are recorded.
- **Do not:** Ask a diagnostic, graded check, worked calculation, or fine
  "which position is this?" question before the learner confirms the picture or
  explicitly asks to skip orientation.
- **Exit:** Confirm/correct reply received (or explicit "skip orientation"
  recorded).

### Stage 1 · T1 — field frame

- **Zoom:** Open T1 with a short orientation note: the four-question grid, meta
  vs normative vs applied, and one concrete example of a moral claim viewed
  through the grid. Sources: `sep-metaethics.md` §1 L9–19, §5–6 L79–121.
- **Outcome (observable):** Learner can label three short examples as
  meta-ethics / normative ethics / applied ethics and can list the four
  question types for one moral claim. This is the first check, and it should
  stay at territory level.
- **Serves:** done-when 1; sets up done-when 4.

### Stage 2 · T2 — realism axis

- **Zoom:** Local mini-map of the axis: realism, naturalism, non-naturalism,
  error theory, relativism; stress that these are answers about
  stance-independent facts and their grounds, not a single ladder. Sources:
  `sep-metaethics.md` §3 L33–45; `sep-moral-realism.md` §3 L53–87, §6
  L129–153; `sep-naturalism-moral.md` §1 L9–57; `sep-moral-non-naturalism.md`
  §1–3 L9–47; `sep-skepticism-moral.md` §1 L9–93.
- **Outcome:** Learner places the main positions on the axis, distinguishes
  naturalism from non-naturalism, and explains why error theory is a special
  case. Relativism is placed at map level only unless the learner asks for more
  (sources thin; see below).
- **Serves:** done-when 2.

### Stage 3 · T3 — cognitivism axis

- **Zoom:** Semantic vs psychological non-cognitivism; emotivism,
  prescriptivism, expressivism/quasi-realism; internalism; the crosscut with
  error theory. Sources: `sep-metaethics.md` §4 L47–77;
  `sep-moral-cognitivism.md` §1 L9–27, §2 L29–95, §3 L97–163;
  `sep-moral-realism.md` §4 L89–105, §6 L129–149.
- **Outcome:** Learner classifies a small set of claims/positions as
  cognitivist or non-cognitivist, explains what each non-cognitivist strategy
  denies, and states why cognitivism does not entail realism.
- **Serves:** done-when 2.

### Stage 4 · T4 — arguments and evidence

- **Zoom:** One argument at a time, with its target and a standard reply:
  is/ought gap, naturalistic fallacy, open question argument, disagreement,
  debunking, motivational internalism, skeptical regress. Treat skepticism as a
  pressure test distinguishing truth-aptness, truth-value, error theory,
  knowledge, justification, and practical skepticism. Sources:
  `sep-metaethics.md` §4 L47–77, §5 L79–103;
  `sep-moral-non-naturalism.md` §1–2 L9–33; `sep-naturalism-moral.md` §4.1
  L169–183; `sep-moral-realism.md` §1 L9–33, §2 L35–51, §5 L107–127;
  `sep-skepticism-moral.md` §3 L107–251; `sep-moral-epistemology.md` §1–4
  L9–155.
- **Outcome:** Learner reconstructs at least three arguments in their own
  words and says for each what it targets, what it would establish, and what
  it does not establish. The skeptical-regress item may be done last as a
  capstone-adjacent check.
- **Serves:** done-when 3.

### Stage 5 · Capstone and cutoff

- **Capstone 1:** Analyze one short moral claim across the four question types
  (semantic, metaphysical, epistemological, psychological), noting at least two
  positions' answers and one crosscut (e.g., error theory). This is a written
  analysis item; outcome is the done-when 4 checklist.
- **Capstone 2:** Short whiteboard explanation of the landscape and central
  arguments without reopening the sources. Ask the learner to produce it from
  memory; grade against done-when 2, 3, and 5, not against reading coverage.
- **Cutoff:** Once all five done-when items are true, say so and stop assigning
  meta-ethics reading. Do not require cover-to-cover SEP entry reading.

### Sections explicitly skipped

- `sep-metaethics.md` §7 (freedom/responsibility) and §8 (principles and
  particular judgments): not needed for the done-when items.
- Normative and applied ethics beyond brief examples; history of ethics;
  religious moral theology.
- Detailed contemporary debates unless a specific one is needed to place a
  position or explain an argument.
- Bibliography sections (omitted from local copies anyway).
- Deep historical or technical treatment of relativism, constructivism, hybrid
  theories, and detailed linguistics-style expressivism: map-level mention only
  unless the learner asks; relativism local coverage is thin
  (`sep-moral-epistemology.md` §1 L21–25).

### Where the map is `model_only`

- All zoom-2 nodes are unopened placeholders and are `model_only` by design
  until the learner enters that territory. Their labels come from the scout
  grouping, not from a local passage the planner verified.
- The zoom-2 `relativism` node is `disputed` (thin local coverage), and
  `gap-contested-boundary-terms` flags that "realism," "non-cognitivism," and
  "naturalism" are contested/stipulative.
- Edge `z2-internalism-externalism → t4-arguments-evidence` is `model_only`;
  the crosscut relation between T2 and T3 is `source_grounded` only at the
  level of the error-theory case, not as a full map of all positions.
- No node is `validated` yet; nothing becomes `validated` until the learner
  demonstrates it or a check confirms it.

### What would change this plan

- **"No clue" / "I don't know" at any check:** switch immediately to an
  orientation or worked-example note at the same or coarser level (e.g.,
  re-explain the T2 axis with one concrete case) and stop. Do **not** follow a
  cold-start blank with another fine question or a multi-part task.
- **Learner marks a territory familiar in Stage 0:** skip that territory's
  orientation and use one territory-level check to confirm placement; record
  the familiarity in the map and plan.
- **Learner asks for relativism or constructivism depth:** treat as a source
  gap; mark the node `disputed`/`model_only` and scout the thin local coverage
  before promising a unit, rather than improvising from background knowledge.
- **Learner wants the capstone earlier:** pull T4 arguments forward and
  interleave them with T2/T3, keeping one territory's mini-map before any fine
  item.
- **An argument is confused with a position or axes are conflated (especially
  cognitivism = realism):** add a short worked comparison note at T2/T3 level
  before asking another check.
- **A cited source section does not support the claimed summary on reading:**
  downgrade the node/edge to `model_only` or `disputed` and revise the plan/map
  with a revision note.
- **Goal, cutoff, or done-when changes:** re-run scouting/planning and
  regenerate the overview before any further checks.
- **Orientation skipped explicitly:** record it, proceed to Stage 1, but still
  give a one- or two-line local mini-map before the first check.

## Revision log

- 2026-12-15: Goal changed from ML systems (archived at
  `study/archive/2026-12-15-ml-systems/`) to meta-ethics. Initial provisional
  overview, map, and plan from `study-scout` and `study-planner`.
- 2026-12-15: Learner confirmed the overview and gave familiarity marks:
  briefly familiar with cognitivism/non-cognitivism and some realism/anti-realism;
  familiar with naturalistic fallacy and is/ought gap (own formulation);
  vague on open question argument and disagreement; T1 field frame not marked
  familiar. Proceed to T1 orientation first; for T2/T3, use a short
  territory-level check rather than full re-orientation; T4 still needs
  orientation/worked examples. Relativism depth not requested; keep map-level.
- 2026-12-15: `check-t1-001` scored 1.00 (all meta/normative/applied labels and
  four-question mappings correct). T1 `field-frame` status -> validated. Move
  to T2 realism-axis mini-map/orientation (concise, given partial familiarity),
  then a short territory-level check.
- 2026-12-16: `q-6b2e9f41` scored 1.00 (6/6: realism/naturalism/non-naturalism/
  error theory/relativism and error-theory crosscut all correct, with a sound
  justification). T2 `realism-axis` status -> validated. Move to T3
  cognitivism axis using queued orientation+check; prefetch T4 next.
  Note: learner sees T3 orientation + check together per updated workflow;
  check item must carry prefilled answer slots per AGENTS.md.
- 2026-12-16: `q-8f3d2a7c` scored 🟢 0.95 (T3 matches and crosscut correct;
  refinement: realism requires stance-independent truths, not just some true
  claims). T3 `cognitivism-axis` status -> validated. Move to T4 arguments and
  evidence via promoted orientation + first check.
- 2026-12-16: `q-4e8b2a6f` scored 🟠 0.80 (is/ought gap, open question
  argument, and all five skepticism labels correct; disagreement limit
  reversed, debunking target/limit wrong, skeptical regress blank with "no
  idea"). T4 stays `source_grounded`; added learner evidence. Because 3c was a
  blank/no-clue, presented worked-example `we-t4-001` on disagreement limit,
  debunking, and skeptical regress in chat instead of another fine check.
  Re-check only after learner works through it; capstone item `q-7c51d9e2`
  remains queued for later.
