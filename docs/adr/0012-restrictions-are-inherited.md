# ADR 0012: A derived product is at least as restricted as its inputs, and any weakening is recorded

- Date: 2026-12-16
- Status: proposed. Decision 1 is the maintainer's, of 2026-12-16. The conditions under which it can
  apply (decisions 2 and 5) are the agent's.
- Generalizes [ADR 0011](0011-laws-propagate-with-recorded-breaks.md), which stays in force as the
  rule's first application.
- Implementation: #211 for the rule and its check. #203 applies it to `sensitivity_level`.

## Context and problem statement

ADR 0011 closed a gap for laws: a product could drop a law that one of its inputs carried, and nothing
recorded why. `sensitivity_level` has the same gap (#203). GDP is `INTERNAL` over a `RESTRICTED` input,
and no version says that the level was lowered, or for what reason.

Access control and retention would be the third and the fourth. Deciding each one when it is found
gives four rules that differ for no reason, and leaves the fifth member to be found by accident.

The question is which single rule covers them, and what a member needs before the rule applies to it.

## Decision drivers

- **The safe case is the default**, as in ADR 0011. Forgetting must not weaken a restriction.
- **One rule, stated once.** A new member says whether the rule applies to it, and a check notices when
  it does not say.
- **Claim only what is ours.** The idea is old, and the dissertation must say so.

## Prior art

The rule is *declassification*, from information-flow security.

| Source | What it already has |
|---|---|
| Denning (1976) | A value computed from several sources takes the least upper bound of their classes |
| US classified documents ([32 CFR 2001.22 and 2001.25](https://www.law.cornell.edu/cfr/text/32/2001.25)) | A derived document carries its sources' markings. A declassified one is marked with who declassified it, and when |
| Myers and Liskov (1997) | Labels are lowered only by an explicit act, controlled by their owners |
| [Sabelfeld and Sands (2009)](https://www.cse.chalmers.se/~andrei/sabelfeld-sands-jcs07.pdf) | A survey of declassification along four dimensions: what is released, who releases it, where and when |
| Daga et al. (2015), [Propagation of Policies in Rich Data Flows](https://doi.org/10.1145/2815833.2815839) | ODRL policies propagated from inputs to outputs along a data flow, by rules |
| Zhao et al. (2021), [Dr.Aid](https://arxiv.org/abs/2110.01056) | Data-use rules derived for each output from its provenance. A process can declare that it edits or deletes a rule for one output |
| Wider et al. (2023), p. 6 | The same for data products: sensitivity carried over transitively by default, with a local override that central governance approves |
| [Microsoft Purview](https://learn.microsoft.com/en-us/purview/sensitivity-labels) | Lowering a document's label asks for a justification, kept in an activity log. The option "doesn't apply to data assets" |

**What is left to claim is narrow.** Inheritance, the explicit act, the override in a data mesh and the
written justification are all established, the last two in a paper the qualification cites and in a
commercial product. The search of 2026-12-16 found no work in which both of these hold:

- the weakening and its reason are part of the derived data's own immutable version, not a setting or
  a log beside it;
- the published contract rejects a version that hides one, so any reader can check it from that one
  document.

This is an absence in one search, not a proof. Daga et al. was read in its abstract only. Zhao et al. was
searched in full, and it records no reason when a process deletes a rule. ADR 0011 stated a similar remainder without knowing
either of them, so the claim is registered as one that a later reading can refute (#212).

## Considered options

1. **One rule for every restriction that has an order** (chosen).
2. **A rule per member**, as ADR 0011 and #203 began. Rejected: each one would choose its own default and
   its own record, and a member added later would have none.
3. **One rule for every governance member, with no condition.** Rejected. "At least as restricted" has no
   meaning for a member whose values cannot be compared, and `access_control` is free text today.
   Claiming the rule for it would be a governance claim that nothing enforces (F-003).

## Decision

1. **A derived product is at least as restricted as its inputs imply. Any weakening is a recorded act
   with its reason, inside the version.**
2. **The rule applies to a member when its values have a defined order with a least upper bound**: for
   any two values, there is one smallest value at least as restrictive as both. The inherited value is
   that bound over every input.
3. **It acts as ADR 0011 decided for laws:**
   - the control plane derives the value, and never refuses a recalculation for it;
   - the definition may strengthen it without a reason;
   - each `composition_lineage` entry carries its input's value, so one document shows what was
     weakened, and from which input;
   - the version records only a weakening that took effect;
   - the model checks the rule on every write and read, and the published schema states it.
4. **Each member of `GovernanceMetadata` declares where it stands**, and a test fails when one does not.
5. **Where each restriction stands today:**

| Restriction | Order | Least upper bound | State |
|---|---|---|---|
| `applicable_laws` | One set of laws contains another | The union | Applied (ADR 0011) |
| `sensitivity_level` | `public`, `internal`, `restricted` | The most restrictive | #203 applies it |
| `access_control` | None: the value is free text | None | The rule cannot apply. If #47 makes the value the set of groups that may read, a smaller set is more restrictive, and the bound is the intersection |
| Retention | Two, in opposite directions | See below | Not in the model, and no issue plans it |

**Retention is not one restriction.** "Delete within two years" and "keep for at least five" are both
restrictions. The first composes by the shortest period and the second by the longest. Each obeys the
rule alone, but together they can leave no period that satisfies both. A platform that took retention as
the fourth member of one list would have to pick a winner silently. If it is ever added, it is two
members, and an empty interval is reported as a conflict.

## Consequences

- **Good.** #203 is an application: it fills in a default and a reason, and decides nothing else.
- **Good.** A new governance member cannot be added without answering whether it restricts.
- **Bad.** A recorded reason can be false, and here is a case where the obvious one would be. The natural
  reason for lowering GDP from `RESTRICTED` is that it is a consolidated figure. But the rule is
  published and industrial production is `public`, so anyone can compute the restricted input:
  S = (GDP − 0.4·I) / 0.6 (#47). In the terms of Sabelfeld and Sands, the record says *who* released and
  *when*, with a reason. It does not establish *what* was released. #203 must not accept that reason for
  GDP without facing this.
- **Bad.** The rule covers members of the metadata. It says nothing about a restriction that no member
  expresses.
- **Neutral.** Who approves a weakening stays as ADR 0011 left it, with #47.

### How far this generalizes

- **Checked against the open backlog** (2026-12-16). #47 decides what `access_control` means and can
  change its row. #38 is where composition over several levels is tested: a least upper bound is
  associative, so it should hold at any depth. #214 changes where the set of laws comes from, not how
  laws compose.
- **In the contract only for small closed sets.** F-003 applies: the published schema can state the rule
  when the values can be enumerated. Three levels can. A set of access groups that each deployment
  defines cannot, and its rule would hold in the model alone.

## Confirmation

- **Every governance member is classified**: `tests/unit/test_restrictions.py` fails when
  `GovernanceMetadata` gains or loses a member that this ADR's table, as the test holds it, does not
  account for.
- **Laws**: the confirmation of ADR 0011.
- **Sensitivity**: the tests of #203, which move that member from "pending" to "applied".
