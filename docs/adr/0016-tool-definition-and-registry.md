# 16. `ToolDefinition`: declared risk metadata and a `ToolRegistry` to reason over

- Status: Accepted, partially superseded by ADR-0018 and ADR-0254 (two scopes, both in §1. **Its `ToolDefinition` model declaration, in the field list**: the model gains `system_supplied`, a possibly-empty, duplicate-free `tuple[EncodableText, ...]` defaulting to the empty tuple, naming the keys of `parameters` the **system** fills — an idempotency key, a client reference, a locale — so that a goal-scoped authorization record needs coverage for the **user-facing** arguments alone and an implementation choice never becomes a question put to the user. A reader holding only §1 authors a definition that never carries one and does not conform. And **its required-field clause, in the application to that one field alone**: *"Every field that a permission decision depends on is required"* is unconditional, and a permission decision does depend on this one, since it moves the coverage comparison and the argument-authority bar — so the empty-tuple default is an exception to that clause and is recorded as one rather than argued away. **The grounds are the clause's own reason, which does not reach this default**: it forbids a default because *"A default is a claim"* and the empty tuple for `reads`/`writes` is *"exactly the false statement a forgetful integration author would ship"*, whereas here the empty tuple makes the **opposite** claim — every argument is user-facing and every argument needs coverage — so a declaration that says nothing asks more often rather than less, and a value the model chose is refused rather than confirmed. Making the field required was the alternative and is declined, because it would oblige every declaration and every fixture to write an empty tuple for a fact empty on almost all of them with no return in the direction the clause protects. **The exception is this one field on this argument and no lane reads it as licence to default a second safety field.** Every other clause of §1 binds entire: every other field a permission decision depends on stays required, `frozen=True` and its audit-record argument stand, `description`'s non-blank refusal stands, and no lane reads this as licence to default a safety field. §§2-7 are untouched, and §4's `parameters_schema` declaration is relied on rather than moved — the classification is a field **beside** the schema and never a keyword inside it, because a dialect that ignores keywords it does not know would drop one silently) and ADR-0266 (one scope, in §1, and it is the scope already recorded here reaching one further field. **The `ToolDefinition` model declaration, and the required-field clause in the application to `bounded_arguments` alone.** The model gains `bounded_arguments`, a possibly-empty, duplicate-free tuple defaulting to the empty tuple, each member naming one key of `parameters` at depth one, the kind of value that key takes — an amount, a period or a named term — and, on an amount alone, the key carrying its currency. A goal-scoped authorization's coverage members now record **what the user stated** and carry no argument key at all, so what a member is proved against is decided at the **comparison**. The primary route is the **quote** the investigation recorded for the goal's intended action, which needs no declaration at all — a booking tool takes a site, dates and a party size, and the price is a consequence of those rather than an argument. This declaration carries the **second** route: where it declares an argument at a kind, that argument is compared against the member of that kind as well, which is how a `max_price` filter or a transfer amount is held to the user's bound. Without the field that route does not exist for any declaration, and a reader holding only §1 authors a definition no member can ever be held against. **And the required-field clause takes a second recorded exception**: *"Every field that a permission decision depends on is required"* is unconditional, and a permission decision does depend on this one, since it is the whole of the argument route's association between a recorded act and a call's arguments. **The grounds are stated exactly, because the obvious one is false.** The empty tuple does **not** make the opposite claim in every direction: the declared-argument comparison is an **additional** safeguard over a bound the quote already proves, so a declaration that declares nothing still has its user's ceiling proved — against the quote for the intended action — and only forgoes the second check. What it costs is real and is recorded rather than argued away: an amount-bearing argument nobody declared is compared against no member, so a quote that measures a component rather than the whole charge is caught by nothing. That is an integration-declaration defect of the class a wrong `risk_level` already is, and declaring the argument is the safeguard against it. **The exception is this one further field on this one argument**, and no lane reads the two records together as licence to default a third safety field. **Where a quote is carried and what records one is decided nowhere in that ADR** — it states the four facts its comparison reads and books the carrier — so no field of this declaration is owed for it here. Every other clause of §1 binds entire: every other field a permission decision depends on stays required with no default, `frozen=True` and its audit-record argument stand, and `description`'s non-blank refusal stands. §§2-7 are untouched, and §4's `parameters_schema` declaration is relied on rather than moved — the new declaration is a field **beside** that schema and never a keyword inside it, for the hazard already recorded here) and ADR-0267 (one scope, in §1, and it is the scope twice recorded above reaching one further field: the `ToolDefinition` model declaration and the required-field clause applied to `quoted_output`, a `QuotedOutput | None` defaulting to `None` and naming, at depth one, the output keys a price and its currency are read at. A reader holding only §1 authors a definition that names no such output, so no act under it is ever quoted and every `MONEY` ceiling that would authorise one asks. **The exception is taken on §1's own test applied afresh** and not on the two records beside it: absent makes the **opposite** claim to the one §1 refuses, a declaration naming no quoted output producing no quote at all, so the default costs a question and can never authorise a call — the one direction §1 exists to protect. Requiring the field would oblige every declaration and fixture in the tree to write `None` for a fact absent on almost all of them and would refuse every definition written before it. The exception is this one further field, and every other clause of §1 binds entire) and ADR-0262 (one scope, in §1, and it is the scope three records already take here reaching one further field. **The `ToolDefinition` model declaration, and the required-field clause in the application to `postconditions` alone.** The model gains `postconditions`, a possibly-empty `tuple[StepVerification, ...]` defaulting to the empty tuple, declared by whoever registers the tool and stating what a **successful** invocation establishes about its own output — a reservation id is present, a `status` equals `confirmed`. That decision's verification against a goal's criteria holds an act's stored output against the **whole** tuple the pinned definition carries — every member must hold, none is selected and none is excused — and authors no predicate of its own, so a reader holding only §1 authors a definition against which nothing can be held and every criterion resting on that tool is unestablished for want of an operand. **And the required-field clause takes a fourth recorded exception, on its own fail-closed ground and not on any recorded here already**: *"Every field that a permission decision depends on is required"* is unconditional, and this field **is** one such — a goal-scoped authorization compares the request's declaration with the row's **by value**, so a `postconditions` edit moves a coverage answer exactly as a severity or schema edit does, and a call built under the edited declaration asks. What makes the empty tuple an exception is that it can only **refuse** to establish: a declaration that declares nothing verifies nothing, no criterion resting on that tool is ever met, and such a goal never reaches `GoalStatus.ACHIEVED` at that decision's rung 2. **The exception is this one further field on this one argument**, and no lane reads the four records together as licence to default a safety field. Every other clause of §1 binds entire: every other field a permission decision depends on stays required with no default, `frozen=True` and its audit-record argument stand, and `description`'s non-blank refusal stands. §2's ordering of the declarations is read by that decision's strength ladder and moved by nothing, and §§3-7 are untouched — §4's `parameters_schema` declaration included, the new declaration being a field **beside** that schema and never a keyword inside it, for the hazard already recorded here) and ADR-0271 (one scope, in §1, and it is the scope four records already take there reaching one further field: the `ToolDefinition` model declaration and the required-field clause, in the application to `charged_output` alone — a `ChargedOutput | None` defaulting to `None`, naming at depth one the key of an invocation's output carrying the whole amount it charged and the key carrying that amount's ISO-4217 code, which is the operand that decision's post-hoc comparison of a charge against the quote its dispatch was proved against reads; a reader holding only §1 authors a definition whose acts report no charge, so no call under such a declaration is ever satisfying, no `MONEY` criterion every call of which runs under one is ever met, and no goal resting on such a criterion reaches ACHIEVED. The default is a fifth recorded exception to the required-field clause, taken because absent makes the opposite claim to the one §1 refuses. The last dated note below states it in full) and ADR-0306 (§1's `ToolDefinition` field list, in the addition alone: five required properties, with no default) and ADR-0380 (§1's `ToolDefinition` field list, in the addition of the default grant alone, and the required-field clause in the application to that one field alone: optional, absent meaning the declaration has none, a sixth recorded exception taken because absence fails closed) and ADR-0418 (§1's `ToolDefinition` field list, in the addition of a declaration's kinds alone, and the required-field clause in the application to that one field alone: optional, absent meaning the declaration names no kind, a seventh recorded exception taken because absence fails closed)
- Date: 2026-07-19
- Amends: ADR-0014 §4 (the "`core/types.py` is data-only" convention; §2 below)
- Partially superseded: 2026-07-19 by ADR-0018 — five clauses, found by the first
  implementation of this contract. **§1**: `id` and `capability` become
  `VisibleIdentifier`, and `description` must contain a character that *renders*
  rather than merely surviving `strip()`. **§5**: every query returns a detached
  snapshot; what a registry stores must be valid and detached; and the spent-id
  rule is corrected — registering an identical definition under a *deregistered*
  id is **refused**, reversing the rule stated below, with the ledger scoped to
  the registry rather than the process. Everything else here stands.
- Note (2026-07-21): §7's **invocation** deferral is discharged by ADR-0029,
  which honours the three constraints §7 sets on it — one registry (ADR-0029
  §1), the approval pinned to the definition it ruled on (ADR-0029 §2, building
  on ADR-0021 §1's resolution of #54), and ADR-0004 §2's amendment, which
  ADR-0017 discharged ahead of it. §7's **exactly-once** debt is discharged with
  it (ADR-0029 §5). §7's remaining deferrals — per-call data reach (#57),
  parameter-schema validation, ranking and selection, persistence, enablement,
  namespacing, transacted cost — are unaffected and remain deferred. ADR-0016's
  decision text is unchanged: the registry stays query-only, ids stay spent on
  first use, `latency` stays advisory and `ToolDefinition` gains no timeout
  field (ADR-0029 §4).
- Note (2026-08-13): §7's **ranking and selection** deferral — which the
  2026-07-21 note above still lists as remaining, correctly as at its own date —
  is discharged by ADR-0144. It fixes the ordering the selection stage applies
  over the inputs this ADR supplies: `risk_level`, `reversibility`, `discloses`,
  `cost.basis` and `latency`, in that order, with a composition-root preference
  sequence breaking what remains and a genuine tie left unselected. §5 is
  untouched and is what the discharge respects — the registry still does not
  choose, `find` still returns every candidate ordered by `id`, and ADR-0144 §1
  does not read that order. ADR-0016's decision text is unchanged. §7's other
  remaining deferrals — per-call data reach (#57), parameter-schema validation,
  persistence, enablement, namespacing, transacted cost — are unaffected and
  remain deferred, though ADR-0144 §7 records that **namespacing** becomes more
  pressing under a rule that resolves a colliding capability name silently
  instead of stalling on it.
- Note (2026-08-13): §7's **parameter-schema validation** deferral is discharged by
  ADR-0145, which settles the runtime dependency §7 names as the blocker
  (`jsonschema`, confined to `core`) and places the check at `ActionRequest`
  construction — §7 said "at selection time", and the request is what selection
  produces, since a `PlanStep` names a capability and no schema applies until a
  tool is bound. §4's `parameters_schema` is unchanged in what it carries and
  gains constraints on what it may hold: draft 2020-12 only, no reference
  requiring retrieval, no reference cycle, and a bounded nesting depth — all
  refused at `ToolDefinition` construction (ADR-0145 §5, §6). §1's no-defaults
  rule is untouched: the schema keeps its default, and an empty schema declares
  no constraint (ADR-0145 §9). §7's still-remaining deferrals — per-call data
  reach (#57), persistence, enablement, namespacing, transacted cost — are
  unaffected and remain deferred; ranking and selection is not among them, having
  been discharged by ADR-0144 in the note directly above.

- **Partially superseded: 2026-09-12 by ADR-0254 — §1's `ToolDefinition` model
  declaration, in the field list alone. Nothing else in this ADR.** ADR-0254 §3 gives a
  goal-scoped authorization record coverage members over a call's arguments, and its §6
  refuses every standing route where a live record names an argument the request carries.
  Without a way to tell an argument the **user** chooses from one the **caller** supplies,
  a declaration carrying an idempotency key, a client reference or a locale would be one
  whose calls always ask — or, worse, one whose user is asked to approve an idempotency
  key. So `ToolDefinition` gains **`system_supplied: tuple[EncodableText, ...]`**,
  possibly empty, duplicate-free, defaulting to the empty tuple, naming the keys of
  `parameters` the system fills. Every key it does not name is user-facing.

  **The second scope: the required-field clause, for this one field, recorded as an
  exception rather than argued away.** §1 reads *"Every field that a permission decision
  depends on is required"*, unconditionally, and a permission decision **does** depend on
  this one — it moves ADR-0254 §3's condition 6 and §6's argument-authority bar. So the
  empty-tuple default is an exception to that clause, and this record is what makes it one.

  **The grounds are the clause's own reason, which does not reach this default.** §1
  forbids a default because *"A default is a claim"* — the empty tuple for
  `reads`/`writes` is the claim *"this tool touches no data"*, which is *"exactly the
  false statement a forgetful integration author would ship"*. This default makes the
  **opposite** claim: an unclassified argument is user-facing, so a declaration that says
  nothing needs coverage for every argument and asks where it has none. It costs a
  question and can never authorise a call, which is the direction §1 exists to protect.
  **Making the field required was the alternative**, and ADR-0254 §3 declines it: it
  would oblige every declaration in the tree and every fixture to write an empty tuple
  for a fact empty on almost all of them, with no return in that direction. **The
  exception is this one field, on this argument** — no lane reads this record as licence
  to default a second safety field, and the next one needs its own record.

  **And a system-supplied argument is the system's to fill.** ADR-0254 §3 rules that
  `orchestration` supplies the value for every such key and that a plan step whose own
  arguments name one is **refused before the ruling** — the step does not dispatch and no
  `CONFIRM` is put — so the field narrows what is compared without widening what a model
  may write.

  **Everything else stands entire**: every **other** field a permission decision depends
  on stays required with no default, `frozen=True` and the audit-record argument behind it stand,
  `description`'s non-blank refusal stands, and no lane reads this record as licence to
  default a safety field. §§2-7 are untouched; §4's `parameters_schema` declaration is
  relied on rather than moved, and ADR-0254 §3 states why the classification is a field
  beside that schema rather than a keyword inside it — ADR-0145 §5's own hazard, that
  draft 2020-12 *"ignores keywords it does not know"*.

- **Partially superseded: 2026-09-15 by ADR-0266 — §1's `ToolDefinition` model declaration,
  in the field list alone, and the required-field clause in the application to that one further
  field. Nothing else in this ADR.** The decision above gave a goal-scoped authorization record
  coverage members over a call's arguments; ADR-0266 decides what such a member **records** and
  what it **meets**. A member carries a **kind** and **no argument key** — it states what the
  user's own words fixed or bounded, and nothing about which slot carries it — so what it is
  proved against is decided at the **comparison**. Its **primary** route needs no declaration:
  the bound is proved against the quote the investigation recorded for the goal's intended
  action, over the very arguments the call will carry. This declaration carries the **second**
  route, which applies **as well** wherever it exists: an argument is covered where its
  declaration declares it at the member's kind, the record carries exactly one member of that
  kind, and the argument satisfies it. That is how a `max_price` filter or a transfer amount is
  held to the user's bound — a filter is not a charge, so it never stands in for the quote — and
  it is why the declaration must carry the fact: nothing else in this system says which argument
  of a tool takes an amount, which takes a period, and which key carries an amount's currency. So
  `ToolDefinition` gains **`bounded_arguments`**, a possibly-empty, duplicate-free tuple of
  `BoundedArgument` defaulting to the empty tuple, each naming a key of `parameters` at depth
  one, the `BoundKind` it takes and, on `MONEY` alone, its `currency_argument`. It names no key
  of that declaration's own `system_supplied`, refused at construction — which is what preserves
  the 2026-09-12 record's *"a user is never asked to approve an idempotency key"* now that the
  validator stating it over a member's argument key is gone.

  **This declaration is owed nothing for the primary route, and that is deliberate.** ADR-0266
  states the four facts its comparison reads off a quote — the intended action it was taken for,
  the arguments it was quoted over, an amount with its currency, and the output it was read from —
  and states **no carrier** for them: where a quote lives and what records one are booked to a
  later decision. So no field of `ToolDefinition` is owed here for the quote, and a lane reading
  this record authors exactly one new field.

  **The second scope: the required-field clause, for this one further field, recorded as an
  exception rather than argued away.** §1 reads *"Every field that a permission decision depends
  on is required"*, unconditionally, and a permission decision does depend on this one — it is
  the whole of the argument route's association between a recorded act and a call's arguments.
  **The grounds are stated exactly, because the obvious one is false.** The empty tuple does not
  make the opposite claim in every direction: the declared-argument comparison is an
  **additional** safeguard over a bound the **quote** already proves, so a declaration declaring
  nothing still has its user's ceiling proved and only forgoes the second check. **What that costs
  is recorded rather than argued away**: an amount-bearing argument nobody declared is compared
  against no member, so a quote measuring a component rather than the whole charge — a €1 fee for
  a €200 transfer — is caught by nothing. That is an integration-declaration defect of the class
  a wrong `risk_level` already is, and declaring the argument is the safeguard against it. The
  exception is taken because requiring the field would oblige every declaration in the tree and
  every fixture to write `()` for a fact empty on almost all of them, and because a
  `ToolDefinition` is stored inside a `PermissionDecision`, so a required field would refuse every
  decision written before it. **The exception is this one further field, on this argument** — no
  lane reads this record and the 2026-09-12 one together as licence to default a third safety
  field.

  **Everything else stands entire**: every other field a permission decision depends on stays
  required with no default, `frozen=True` and the audit-record argument behind it stand,
  `description`'s non-blank refusal stands, and §§2-7 are untouched. §4's `parameters_schema`
  declaration is relied on rather than moved, and the classification is a field **beside** that
  schema rather than a keyword inside it, for the hazard the 2026-09-12 record already names.
- **Partially superseded: 2026-09-15 by ADR-0267 — §1's `ToolDefinition` model declaration and
  its required-field clause, in the application to one further field. Nothing else in this ADR.**
  The model gains `quoted_output`, a `QuotedOutput | None` defaulting to `None`, naming at depth
  one the key of a step's output carrying the **whole charge** an act will make and the key
  carrying that amount's ISO-4217 code. It is the whole of what a declaration says about where a
  price may be read from, and the field lives on the declaration rather than on anything a turn
  produces precisely so that no model chooses which number a price is. The default is an exception
  to *"Every field that a permission decision depends on is required"* taken on this section's own
  test applied afresh: absent asserts the opposite of the claim §1 refuses, since a declaration
  naming no quoted output yields no quote and every act proved through one asks.
- **Partially superseded: 2026-09-15 by ADR-0262 — §1's `ToolDefinition` model declaration and its
  required-field clause, in the application to one further field. Nothing else in this ADR.** The
  model gains `postconditions`, a possibly-empty `tuple[StepVerification, ...]` defaulting to the
  empty tuple, declared by whoever registers the tool and stating what a **successful** invocation
  establishes about its own output — a reservation id is present, a `status` equals `confirmed`.
  That decision's verification against a goal's criteria holds an act's stored output against the
  **whole** tuple the pinned definition carries, every member having to hold, and authors no
  predicate of its own; so a reader holding only §1 authors a definition against which nothing can
  be held, and every criterion resting on that tool is unestablished for want of an operand. The
  default is an exception to *"Every field that a permission decision depends on is required"*
  taken on **its own fail-closed ground**, and **not** on the field being outside a permission
  decision's reach: a goal-scoped authorization compares the request's declaration with the row's
  **by value**, so this field moves a coverage answer exactly as a severity or schema edit does.
  The empty tuple is an exception because it makes the **opposite** claim to the one §1 refuses —
  which is `system_supplied`'s ground and `quoted_output`'s, while `bounded_arguments`' record
  rests on a different one it states for itself, and neither is restated here — a declaration that declares nothing verifies nothing, no criterion
  resting on that tool is ever met, and such a goal never reaches `GoalStatus.ACHIEVED` — so the
  default can only refuse to establish and never establish. **The coupling has one consequence
  worth stating**: an author adding or editing a postcondition changes the declaration's value, so
  a row established over the earlier declaration stops covering a call built under the new one and
  that call asks, which is what every declaration edit already costs. Every other clause of §1 binds entire, §2's ordering of the declarations
  is read by that decision's strength ladder and moved by nothing, and §§3-7 are untouched, §4's
  `parameters_schema` included: the new declaration is a field **beside** that schema and never a
  keyword inside it, for the hazard already recorded here.
- **Partially superseded: 2026-09-15 by ADR-0271 — §1's `ToolDefinition` model declaration and its
  required-field clause, in the application to one further field. Nothing else in this ADR.** The
  model gains `charged_output`, a `ChargedOutput | None` defaulting to `None`, naming at depth one
  the key of an invocation's output carrying **the whole amount it charged** and the key carrying
  that amount's ISO-4217 code. It is the whole of what a declaration says about where an act reports
  what it charged, and it is **a second field beside `quoted_output` rather than that field read
  again**: ADR-0267 §3 defines `quoted_output` over *"the whole charge the act **will** make"*, a
  prospective price from which that decision's mint appends a quote, so reading a charge there would
  make the acting step's own appended reading the operand of the very comparison it is supposed to
  be checked by. A reader holding only §1 therefore authors a definition whose acts report no charge,
  so **no call under such a declaration is ever satisfying, no `MONEY` criterion every call of which
  runs under one is ever `met`, and no goal resting on such a criterion reaches `ACHIEVED`**: the charge test is never taken, which leaves such a criterion `unestablished` unless
  its own postconditions independently contradict, in which case it is `unmet` on that ground alone.
  The default is an exception to *"Every field that a permission decision depends on is required"* taken
  on **its own fail-closed ground**, and **not** on the field being outside a permission decision's
  reach: ADR-0254 §3's condition 3 compares the request's declaration with the row's **by value**, so
  this field moves a route-(d) coverage answer exactly as a severity or schema edit does. Absent is
  an exception because it makes the **opposite** claim to the one §1 refuses — a declaration naming
  no charged output reports none, so the charge test is never taken, no call under it is ever
  satisfying and it establishes no such criterion — which is `quoted_output`'s ground and
  `postconditions`', and which is a **refusal to establish** rather than a claim that nothing is
  established. Every other clause of §1 binds
  entire, its `frozen=True` rule and its no-inference rule conspicuously, and §5's re-registration rule is untouched.
- Partially superseded: 2026-10-11 by ADR-0306 — one scope. §1's `ToolDefinition` field
  list, in the addition alone. A declaration also declares its effect, whether it leaves
  the hub, its result, whether its outcome can be unknown and whether it is safe to
  repeat, each required with no default, and the required-field clause binds them with no
  exception. A declaration whose `side_effecting` disagrees with its effect does not
  validate, nor does one that cannot have an unknown outcome while its effect is not the
  assistant's own records and its `interrupted_outcome` is `indeterminate`. Every other
  clause stands. This scope reaches every declaration, on both
  paths. This scoped replacement takes effect on ratification of ADR-0306. This reciprocal
  header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior
  supersessions and the ratified body below are preserved.
- Partially superseded: 2026-11-24 by ADR-0380 — one scope. §1's `ToolDefinition` field
  list, in the addition of the default grant alone (ADR-0367 §4:3), and its required-field
  clause, in the application to that one field alone. The field is optional, and its
  absence means the declaration has no default grant, read as no how and no bar. This is a
  sixth recorded exception to *"Every field that a permission decision depends on is
  required"*, taken on its own ground: a declaration with none has no default line, so a
  call through it is covered only by a grant a person made and is otherwise refused, and
  absence can cost a refusal but never authorise a call. Every tool the running hub
  declares carries one, held by a test rather than by the field. No lane reads this record,
  alone or with the five before it, as licence to default another safety field; every other
  clause stands. This scoped replacement takes effect on ratification of ADR-0380. This
  reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior
  supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-06 by ADR-0418 — one scope. §1's `ToolDefinition` field
  list, in the addition of `kinds` alone, the names of the kinds a declaration's capability's
  calls are sorted into (ADR-0415 §3:1, §3:4), and its required-field clause, in the application
  to that one field alone. The field is optional and absent by default, and a declaration with
  none names no kind, has no table and is one nobody may call through; `request_approval`'s alone
  names none, its nested call being checked as its own kind. This is a seventh recorded exception
  to *"Every field that a permission decision depends on is required"*, taken on ADR-0380's
  ground: absence can cost a refusal but never authorise a call, and it keeps every declaration a
  store holds by value readable. Every declaration the running hub makes names its kinds, held by
  a test rather than by the field. No lane reads this record, alone or with the six before it, as
  licence to default another safety field; every other clause stands. This scoped replacement
  takes effect on ratification of ADR-0418. This reciprocal header record accompanies the
  numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are
  preserved.

## Context

The request pipeline (`CLAUDE.md`) runs `intent → context assembly → memory
retrieval → planning → tool selection → permission check → execute → learn`.
The `tools` subsystem owns the registry the fifth step selects from, and it has
no contract today: neither a registry Protocol nor a `ToolDefinition` type
exists. `ToolDefinition` is the last of the seven first-vertical artifacts
(`docs/roadmap.md`) still missing.

Two consumers are blocked on it, and neither is `tools` itself:

- **`permissions`** (`ActionPolicy`, ADR-0004 §7) must gate *every*
  side-effecting tool call. Its ratified vocabulary — confirmation thresholds,
  spend limits, reversibility requirements — is meaningless unless the thing it
  rules on declares its risk, its reversibility and its cost. Today a policy
  could only be written as a hard-coded list of integration names.
- **`orchestration`** owns tool selection, which ADR-0014 §2 deliberately left
  as a real stage: an `ActionPlan` step names a **capability**, not a tool,
  precisely so that selection can weigh risk and reversibility rather than
  ratify a choice the planner already made. That weighing has nothing to weigh
  until the metadata exists.

VISION §3, "Trust Must Be Built Into the Architecture", enumerates what the
orchestration layer must state explicitly: which tools are available, what data
each can access, which actions require approval, which are reversible, spending
and communication limits, and audit history. Every one of those is a property of
a tool, and none of them is expressible today. The roadmap states the design
constraint directly: *rich metadata lets the planner and permission layer reason
about tools instead of hard-coding integrations.* This ADR is mostly about
taking that seriously.

ADR-0014 also left this lane two explicit debts to settle:

- **The capability vocabulary.** "`capability: str` is an uncontrolled
  vocabulary. Nothing yet enforces that a planner's capability names match what
  tools advertise; a shared vocabulary (or its rejection in favour of matching
  on `ToolDefinition` metadata) is Lane B's to settle."
- **Idempotency keys.** "Turning at-most-once into exactly-once requires tools
  that dedupe against a caller-supplied key; that is Lane B's contract to
  offer."

This adds new `core` types and a Protocol, so it is ADR-worthy (golden rule 5).

## Decision

We will model a tool as a **declaration** — a frozen `ToolDefinition` whose
safety-relevant properties are stated, not inferred — and a `ToolRegistry`
Protocol that stores and queries those declarations without ranking them.

### 1. Declared, not inferred, and no safety field has a default

```python
class ToolDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: Identifier
    capability: Identifier
    description: str
    risk_level: RiskLevel            # required
    reversibility: Reversibility     # required
    side_effecting: bool             # required
    reads: tuple[DataTier, ...]      # required
    writes: tuple[DataTier, ...]     # required
    discloses: tuple[DataTier, ...]  # required — what leaves the device (§3)
    cost: ToolCost                   # required
    idempotency: Idempotency         # required
    idempotency_window: timedelta | None = None   # required iff KEYED
    latency: timedelta | None = None
    parameters_schema: FrozenJsonMapping = _EMPTY_PARAMS   # a frozen mapping
```

**Every field that a permission decision depends on is required.** This is the
single most important property of the type and the reason it is worth an ADR.
A default is a claim, and for `reads`/`writes` the natural-looking default —
the empty tuple — is the claim *"this tool touches no data"*, which is exactly
the false statement a forgetful integration author would ship. `risk_level` has
no defensible default either: `LOW` under-protects and `CRITICAL` would be
routinely overridden without thought. `cost` and `idempotency` are required for
the same reason and are discussed in §4, where the shape each needs in order to
be *declarable* — rather than merely omitted — is the substance of the decision.
Making the author write them down is the whole mechanism; a tool that does not
declare its reach does not load.

The alternative — deriving risk from the integration's identity, or from
whether the tool's name starts with `send_` — is the hard-coding this ADR
exists to remove, and it fails silently for every tool nobody thought about.

`frozen=True` for the same reason `ActionPlan` is frozen (ADR-0014 §2): a
permission decision is recorded against the definition that was in force, and a
definition that can be edited after a decision was made against it makes the
audit trail a description of the present rather than a record of the past.
Changing a tool's metadata means registering a changed definition, which §5
governs.

`description` is the only free text, and it has two audiences: the model, which
is told what the tool does, and the user, who is shown what they are approving.
It must be non-blank, and rejected at construction like `Goal.statement` is
(ADR-0014 §1). A whitespace-only description passes every other check in this
type while leaving the approval prompt with nothing to say about the action —
which is the one moment the whole design exists to serve, and the moment a user
is most likely to approve out of confusion.

### 2. Risk and reversibility are ordered scales, and the ordering lives in `core`

```python
class RiskLevel(StrEnum):       # declared least severe first
    LOW; MEDIUM; HIGH; CRITICAL

class Reversibility(StrEnum):   # declared least severe first
    REVERSIBLE; RECOVERABLE; IRREVERSIBLE
```

`reversibility` describes **the effect the tool has on the system it acts
upon** — can the change it made be undone?

- `REVERSIBLE` — the tool can undo it (delete the calendar event it created).
- `RECOVERABLE` — undoable, but not by this tool (a file in the trash; a
  correction email).
- `IRREVERSIBLE` — it cannot be taken back (money moved, a message delivered to
  a third party).

**It does not describe the reversibility of *disclosure*, and the two are
genuinely independent.** Creating an event in a hosted calendar is `REVERSIBLE`
— the tool deletes it — while the fact that the provider has now seen the
event's contents is permanent. Both statements are true, and neither implies the
other.

Collapsing them was considered and is wrong. Requiring any non-empty
`discloses` to imply `IRREVERSIBLE` would make essentially every hosted
integration `IRREVERSIBLE`, since almost all of them transmit something. The
scale would then have one useful value, a policy keyed on it could not tell
booking a flight apart from adding a calendar entry, and the user would be
prompted identically for both — the "trains its user to approve everything"
failure §5 rejects for the same reason.

So disclosure is tracked by its own field, and the consequence for policy is
explicit: **`reversibility` alone is not sufficient to auto-grant.** A
`REVERSIBLE` tool with a non-empty `discloses` performed an irrevocable
disclosure while making a revocable change, and a policy that reads only the
scale would auto-grant it. Reading both fields is not an implementation detail
left to `permissions`; it is why `discloses` exists as a peer of
`reversibility` rather than a modifier of it.

**Both are comparable, and the comparison is by severity.** The canonical
policy sentence is a threshold — "confirm anything at or above `MEDIUM`",
"refuse anything less reversible than `RECOVERABLE`" — so an unordered scale
would force every consumer to carry its own rank table, and two subsystems that
disagreed about whether `HIGH` outranks `MEDIUM` would disagree about whether an
action needed approval.

This is not merely an addition. `StrEnum` members *are* strings, so they already
compare — **lexicographically**, which makes `RiskLevel.CRITICAL <
RiskLevel.LOW` evaluate to `True`. A policy written the obvious way against the
obvious type would silently invert on precisely the most dangerous value. So
severity ordering is not a convenience here; it is the removal of a live trap,
and it has to live on the type rather than in `permissions/`, because the trap
is reachable from anywhere the enum is.

The comparison operators are therefore overridden to rank by declaration order.
All four (`__lt__`, `__le__`, `__gt__`, `__ge__`) are overridden, not just
`__lt__`: `functools.total_ordering` fills in only the operators a class does
not already have, and `str` supplies all of them, so three would silently keep
the inherited lexicographic behaviour.

**Against a non-member they must raise `TypeError` directly, not return
`NotImplemented`.** Returning `NotImplemented` is the ordinary Python idiom and
it is wrong here for a specific reason: these are `str` subclasses, so when
`RiskLevel.__lt__` declines, Python falls back to the reflected operation —
`str.__gt__("medium", RiskLevel.LOW)` — which succeeds lexicographically. The
comparison would answer, wrongly, and the trap this whole subsection exists to
close would survive in the mixed-type case, which is exactly the case a policy
loading a threshold from configuration produces. An earlier draft of this ADR
claimed `NotImplemented` made `RiskLevel.LOW < "medium"` raise; it does not.

Rank is derived from declaration order rather than a parallel table, so a level
inserted in the middle cannot be given a rank that contradicts where it reads.

**This amends ADR-0014 §4's "data only" convention, narrowly and on purpose.**
That ADR says transitions live in `planning/` because "`core/types.py` is
data-only by convention", and its reasoning is about *state transitions* —
VISION §7's deterministic-code-owns-critical-state, which is a subsystem's
business. Severity ordering is not that, and the convention as literally worded
would forbid it, so the rule is restated rather than quietly bent:

> `core/types.py` holds no **subsystem logic**. It may hold semantics
> **intrinsic** to a type it defines.

A semantic is intrinsic when it is (a) computable from the type's own
declaration alone, (b) independent of policy, configuration, context or a
clock, and (c) the same answer for every consumer. `RiskLevel`'s ordering meets
all three. ADR-0014's transition graph meets none: it needs a retry ceiling, an
injected clock, and a stored snapshot, and `PlanExecution` is exactly where it
belongs. `FrozenDict` and `ExecutionState.is_active` were already on the
intrinsic side of this line; the line simply had not been drawn.

Two things make relocation the worse option rather than merely the less
convenient one:

- **No subsystem can own it.** `permissions` needs to order risk to decide, and
  `orchestration`'s selection stage needs to order it to choose between
  candidates. Golden rule 1 forbids either importing the other, so a rank table
  in one of them is a rank table duplicated in both — two copies of a
  safety-critical ordering, free to disagree, with nothing that fails when they
  do.
- **Relocation does not disarm the trap.** `RiskLevel.CRITICAL <
  RiskLevel.LOW` evaluating to `True` is a property of `StrEnum` inheritance,
  reachable from every module that can see the enum. A rank table elsewhere adds
  a correct way to compare beside the incorrect one that still works; only
  overriding the operators removes the wrong answer.

The scope of the amendment is the wording of a convention, nothing else.
ADR-0014's substantive decision — that deterministic subsystem code owns state
transitions — is untouched and remains the reason the transition graph is not
here.

### 3. Data reach reuses ADR-0004's tiers, and gating stays in `permissions`

`reads` and `writes` are tuples of `DataTier` — the existing Tier 0/1/2
classification, not a new taxonomy. This answers VISION §3's "what data each
tool can access" in the vocabulary the privacy ADR already ratified, so a policy
like *"a tool that reads Tier 0 always requires confirmation"* is expressible
without a translation layer, and a tool's declared reach is checkable against
the tiering the rest of the system is already built on.

**All three tuples state a tool's *maximum possible* reach, not the reach of any
particular call.** This is the definition, and it is deliberately the
conservative one. A `send_email` tool can disclose Tier 1 data, so it declares
`PERSONAL` — even though a given call might carry nothing but a Tier 2 status
line. The alternative reading, "what this call actually touches", is not
expressible by a definition at all: it depends on arguments the definition never
sees, and a field that silently meant the narrow thing would license exactly the
under-classification it looks like it prevents.

The accepted cost is over-conservatism: a policy keyed on these fields treats
every `send_email` call as a Tier 1 disclosure and will prompt where a
per-call analysis would not have. That is the correct direction for a bound to
err in, and it is a *ceiling* a later per-call mechanism can narrow, never a
floor it must raise. Narrowing needs a tool-agnostic way to derive actual reach
from arguments — a mapping from `parameters_schema` fields to tiers, or a
disclosure report from the invocation itself — which requires the invocation
contract this slice defers (§7) and is issue #57. Until then, "may reach Tier 1"
is what the permission layer gets, and it is enough to gate on; what it is not
yet enough for is ADR-0004 §7's *minimisation* rule, which is a per-call
judgement by nature.

They are ordered tuples, sorted and de-duplicated on validation, rather than
`frozenset`s. A `frozenset` serialises in hash order, which varies between
processes; these values are written into permission decisions and audit records,
so a stable serialisation matters more than set syntax at the call site.

"Sorted" means **`DataTier` declaration order — `SECRET`, `PERSONAL`,
`OPERATIONAL`, most sensitive first** — not alphabetical by value, which would
give `OPERATIONAL, PERSONAL, SECRET` and read as though sensitivity ran the
other way. Naming which is a one-line decision worth making explicitly: both
are defensible readings of "sorted", so leaving it open would let two
implementations serialise the same definition two ways and defeat the stability
the tuple exists for. It also matches how `RiskLevel` and `Reversibility` take
their rank from declaration order (§2), so `core` has one convention rather
than two.

`side_effecting` is declared rather than derived. Every derivation considered
was wrong for a real tool: non-empty `writes` misses a tool that sends an email
while storing nothing locally, and non-`REVERSIBLE` misses a tool that
reversibly creates a draft. Two consistency rules make the contradictory
combinations unrepresentable rather than merely discouraged:

- a tool that declares `writes` **is** side-effecting;
- a tool that declares `discloses` **is** side-effecting. Transmitting data to a
  third party is an act with consequences outside this system even when nothing
  local changes, and it is exactly the class ADR-0004 §2 governs. Without this
  rule a definition could pair `discloses=(PERSONAL,)` with
  `side_effecting=False` — an email tool declaring itself inert — and satisfy
  every other constraint while handing consumers safety metadata that
  contradicts itself. It means a web search is side-effecting, because it
  discloses the query; that reads oddly for a moment and is right, since the
  disclosure is the consequence worth gating. Note that this rule is about
  `side_effecting` only: disclosure says nothing about `reversibility`, for the
  reason §2 gives;
- a tool that is not side-effecting is `REVERSIBLE` — there is nothing to
  reverse.

Deliberately *not* a rule: risk is unconstrained by `side_effecting`. A
read-only tool that pulls an entire mailbox into a prompt is high risk, and a
type that refused to let it say so would be worse than one that stayed quiet.

**No field on this type decides whether the permission gate is consulted,
because every invocation is gated.** An earlier draft derived a
`requires_permission` predicate on `ToolDefinition` — `side_effecting` or Tier
0/1 reach, the disjunction ADR-0004 §7 actually states. That was wrong twice
over. It put a gating decision on a shared `core` type when ADR-0004 §7 assigns
gating to `permissions/`, and — worse — a predicate that can return `False` is a
documented route around the gate, so every future bug in it is an
under-protection that looks like a fast path.

The rule is therefore unconditional and needs no predicate: **every tool
invocation goes through `permissions/`, and the definition supplies facts rather
than conclusions.** This is not a new burden invented here. ADR-0014 §4 already
requires *every* transition into `RUNNING` to carry an `approval_ref`, including
the common case where the permission layer cleared the step automatically with
no prompt shown — precisely so that the silent, automatic actions are the ones
that can still be correlated with their authorisation. A tool that reads the
clock is gated too; it receives an automatic grant and a recorded decision,
which costs a dictionary lookup and buys a complete audit trail.

What `permissions/` does with `risk_level`, `reversibility`, `reads`, `writes`
and `discloses` — which combinations auto-grant, which prompt, which refuse — is
its ADR to write, not this one's to pre-empt.

**`discloses` — what leaves the device.** `reads` and `writes` describe a tool's
reach into *stored* data; neither says whether calling it sends that data off
the machine, and for a subsystem whose whole job is talking to external services
that is the question ADR-0004 cares most about. `discloses` is the tiers a call
transmits off-device, required and fail-closed like the other two, so that
"communication limits" (VISION §3) and ADR-0004 §5's minimisation rule have a
declared fact to police instead of an inference from the integration's name.

It states the *tier* that leaves, not the *destination*. Which recipient a call
reaches is parameter-level — the address is an argument, not a property of the
tool — and belongs with the approved-recipients policy §7 defers.

**This does not, by itself, authorise any egress.** ADR-0004 §2 says the
`models/` layer is the only component permitted to send user data off-device and
"every other egress is a bug", while the same ADR's §3 has `tools/` reading
credentials for external services, its §7 gates "every side-effecting tool
call", and its Consequences provision for "the designated `tools/` integration
boundary" importing network clients. §2's wording predates and contradicts the
tool layer the rest of the ADR plans for — the same kind of stale absolute its
2026-07-19 amendment already fixed once, when "the model provider" had to become
the configured *set*.

Reconciling that is **not** this ADR's to do quietly. Nothing here is callable
(§7), so nothing here transmits anything, and ratifying it changes no egress
behaviour. `discloses` exists so that when the invocation ADR arrives it has
something to write its rule against; that ADR must amend ADR-0004 §2 explicitly
before the first tool sends a byte. That obligation is recorded as issue #52
rather than assumed.

### 4. Cost, latency, and idempotency

`cost` is the price of *one invocation of the tool itself*, and it is
**required**, with "free" and "nobody knows" as distinct declarations:

```python
class CostBasis(StrEnum):
    FREE       # declared: an invocation costs nothing
    PER_CALL   # declared: `amount` of `currency` per invocation
    UNKNOWN    # declared: the author does not know — policy must fail closed

class ToolCost(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    basis: CostBasis
    amount: Decimal | None = None      # required iff PER_CALL, ge 0
    currency: str | None = None        # required iff PER_CALL, ISO-4217
```

`ToolCost` is frozen in its own right, and that is load-bearing rather than
tidy. Pydantic's `frozen=True` on `ToolDefinition` blocks reassigning the
`cost` *field*; it does nothing about `definition.cost.amount = Decimal("1000")`
on the object that field holds. A mutable nested model would mean the registry
and a recorded permission decision keep pointing at the same instance while the
number inside it changes — the substitution §5 exists to prevent, reached
through a back door instead of through an id. This is the same depth-of-freezing
problem ADR-0014 §2 hit with plan parameters and answered by deep-freezing them.

An optional `cost` defaulting to `None` was the first draft and it reproduced,
in the one field where money is at stake, precisely the failure §1 exists to
prevent: a paid integration whose author simply forgot the field would load, and
a spend policy reading `None` as "no meaningful cost" would approve it. The
distinction that matters to a policy is not present/absent but *free* versus
*unknown* — the first is a fact it can add to a running total, the second is an
absence of information it must refuse or escalate on. A two-state field cannot
carry that, so the enum is what makes the declaration possible rather than
merely mandatory.

`Decimal`, never a float, because this feeds spend limits and binary floating
point is not a thing to accumulate money in. `amount` must be non-negative
**and finite**: `Decimal` admits `Infinity` and `NaN`, both of which satisfy
`ge=0` — `NaN` by making every comparison false rather than by being large — and
neither has a JSON representation or survives arithmetic in a running total.
`core` already rejects non-finite floats in `_freeze_json` (ADR-0014 §2) for the
same reason; a currency amount deserves it more, not less.

`currency` is **exactly three uppercase ASCII letters**, matching ISO-4217's
alphabetic form, and is validated on shape only — `"usd"` is rejected rather
than upcast. Two decisions worth stating because leaving either implicit lets
two conforming registries disagree about whether the same definition loads:
normalising silently would mean a typo'd `"USDD"` and a lowercase `"usd"` are
treated differently for no reason a caller can see, and validating against the
*live* ISO-4217 register would make loading a definition depend on a data table
that changes when currencies are withdrawn — a tool that loaded last year
failing to load today, offline. Shape-checking catches the realistic error (a
malformed or empty code) without either. A policy comparing amounts across
currencies needs conversion rates and is out of scope entirely.

It deliberately does **not** model money the tool *moves*. The price of a flight
lives in the call's parameters, not in the definition of the tool that books
it; a definition-level field could only ever hold a fiction. Spend limits over
transacted amounts need parameter-level policy, which needs the schema
introspection §7 defers.

`latency` is the expected duration of a typical call, for the selection stage
and for deciding whether an action fits an interactive turn. Advisory as to its
*accuracy* — it is not a timeout and nothing enforces it — but it must be
non-negative, since a negative estimate is not a wrong guess but a nonsense one,
and it would invert any selection that sorts on it.

**`idempotency` declares a retry guarantee, not the presence of a parameter.**

```python
class Idempotency(StrEnum):
    NONE       # a repeat acts again; retrying may double the effect
    NATURAL    # the operation is idempotent by nature (a read; set-to-a-value)
    KEYED      # repeats carrying the same key are deduplicated, per below
```

`accepts_idempotency_key: bool` was the first draft, and a boolean of that name
answers the wrong question. *Accepting* a key is syntax; a tool may accept one
and ignore it, scope it per-connection, or forget it in a second — and an
executor told only that the parameter exists would conclude it "may safely
retry" on the strength of a signature. What ADR-0014 §7 actually asks for is a
*guarantee*, so the field names one, and `KEYED` carries the two properties that
make the guarantee usable:

- **Scope** is the tool, identified by `ToolDefinition.id`. Two calls to the
  same tool with the same key are the same call; nothing is promised across
  tools, and a tool whose upstream dedupes more narrowly than that (per
  connection, per session) may not declare `KEYED`.
- **Lifetime** is `idempotency_window`, required when and only when `KEYED`, and
  **strictly positive**. A repeat inside the window is deduplicated; outside it,
  the tool is free to act again. A window is mandatory because every real
  implementation has one, and an unstated one is the failure mode that looks
  safe in testing and doubles a charge under a slow retry. Zero or negative must
  be rejected rather than merely discouraged: no retry can fall inside such a
  window, so the definition would advertise a guarantee that is unsatisfiable by
  construction — worse than declaring `NONE`, which at least tells the executor
  the truth.

`NATURAL` is not a weaker `KEYED`: it is the common case of a read, or a write
that sets a value rather than appending one, which is safe to retry with no key
at all. Collapsing it into `NONE` would make the executor treat re-reading a
calendar as dangerous; collapsing it into `KEYED` would demand a window that
means nothing.

**This does not settle ADR-0014's idempotency debt, and this ADR does not claim
it does.** Nothing here requires or exercises the guarantee, because nothing
invokes tools yet (§7); a declaration no caller checks is a promise, and
exactly-once execution needs the invocation contract to pass a key, the
executor to reuse it across a retry, and a conformance test to hold a tool to
it. What lands here is the vocabulary those need, on the contract before the
executor exists, so that the guarantee does not have to be retrofitted as a
breaking change at the moment it most matters. The debt is carried forward
explicitly in §7.

`parameters_schema` is a JSON Schema object carried as a `FrozenJsonMapping`,
which is what ADR-0014 §2 promised this lane would provide ("argument *schemas*
belong to `ToolDefinition`"). JSON Schema rather than a pydantic model class
because a definition must be portable and describable by a tool the code did not
author — a remotely-described integration cannot hand over a Python class — and
because it is the shape model tool-calling already speaks. Enforcement is
deferred (§7); carrying it is what lets enforcement land without a contract
change.

Its default is the shared pre-frozen `_EMPTY_PARAMS` that `PlanStep.parameters`
already uses (ADR-0014 §2), **not** a `{}` literal. Pydantic does not validate
defaults unless asked, so a bare `{}` would leave a plain, mutable `dict` on a
frozen model — `definition.parameters_schema["type"] = "string"` would succeed
after registration and after approval. Defaults are the easiest place for an
immutability guarantee to leak, precisely because nothing about the field
declaration looks wrong.

### 5. `ToolRegistry` — it answers questions, it does not rank

```python
class ToolRegistry(Protocol):
    async def get(self, tool_id: str) -> ToolDefinition | None: ...
    async def find(self, capability: str) -> list[ToolDefinition]: ...
    async def capabilities(self) -> tuple[str, ...]: ...
    async def all_tools(self) -> list[ToolDefinition]: ...
```

**The Protocol is query-only, and population is internal to `tools/`.** An
earlier draft put `register`/`deregister` on it. Nothing outside `tools/` ever
calls them: `permissions` asks what a tool is, `orchestration` asks which tools
satisfy a capability, and neither has any business owning the registration
lifecycle. Putting mutation on a cross-subsystem contract widened the ratified
surface to cover a purely internal concern — and, because §7's invocation work
must eventually bind a *callable* at registration, it ratified a signature
already known to be temporary. A contract whose author expects it to break is
not a contract.

`context/` set the precedent (ADR-0008): `ContextProvider` crosses the boundary,
while the `ContextSource` seam that populates it stays inside the subsystem.
Registration is this subsystem's `ContextSource`. When invocation lands it will
change how `tools/` is populated, which is then a `tools/` change and not a
breaking one — the query methods return `ToolDefinition` either way.

**The registry does not choose.** `find` returns every candidate for a
capability; which one runs is the selection stage's decision, and it needs the
user's policy and the current context — neither of which the registry has. A
registry that returned "the best tool" would be a policy engine wearing a
lookup's name, and the `planning → tool selection` boundary ADR-0014 §2 worked
to preserve would collapse into it from the other side.

Results are ordered by `id`, ascending. Some total order must be specified or
implementations differ observably and the conformance suite cannot assert
anything; `id` order is the one that carries no accidental meaning. Ordering by
risk would be the beginning of ranking, and a caller would come to depend on it.

**A tool id, once registered, is bound to that definition for the life of the
process — permanently, and `deregister` does not free it.** Re-registering an
identical definition is idempotent; registering a *different* one under a used
id is refused with `ToolRegistrationError`, whether or not the id was
deregistered in between.

The obvious rule — refuse a conflicting redefinition, but let `deregister` then
`register` rebind — is not enough, and the gap is a time-of-check/time-of-use
hole with real consequences. ADR-0014 records `bound_tool: str` on a step, an
*id*, and the `approval_ref` alongside it points at a permission decision made
against whatever that id meant at the time. If the id can be rebound, then
between "the user approved `send_message`, which is `REVERSIBLE`" and "the
executor runs `send_message`" the definition can become an `IRREVERSIBLE` one,
and every record involved still reads as consistent. Deregistration is
revocation — the tool is gone and its id is spent — not a way to say the same
name differently.

This makes ids permanently unusable after removal, which is the intended
direction for a security control and cheap here: the registry is in-memory and
rebuilt from scratch each run (§6), so "for the life of the process" is the
whole of its life.

**The residual hazard crosses a restart, and is not this ADR's to close.** Plan
state is contracted as durable (ADR-0014 §5), so a step approved before a
restart could be executed after one against a definition the new process
registered differently. Closing that needs the approval record to pin the
definition it ruled on — a digest or a version carried through `permissions`
and checked at invocation — which touches two contracts that do not exist yet.
It is recorded as issue #54, a named precondition on the invocation ADR rather
than a silent gap.

`capabilities()` settles ADR-0014's open vocabulary question, and settles it
**against** a closed enum. Capability names stay an open string vocabulary of
which the registry is the authority: it reports what is actually advertised,
sorted and de-duplicated. A `Capability` enum in `core/types.py` was the
tempting alternative and
is the wrong shape — every new integration would become a `core` change and
therefore a breaking change under golden rule 5, which contradicts a subsystem
whose whole design is self-contained plugins, and forecloses a tool this
repository does not ship. A planner naming a capability nothing implements
remains a legitimate, *detectable* outcome, and ADR-0014 already reserved
`SkipReason.NO_CAPABLE_TOOL` for exactly it.

`capabilities()` is derivable from `all_tools()`, and is on the contract anyway
because it is the question the selection stage actually asks; making every
caller re-derive the vocabulary invites each to derive it slightly differently.

**Whether a *planner* is handed the vocabulary is not settled here.**
`Planner.plan()` takes a goal, context and memories (ADR-0014 §6) and no
capability list, so telling a planner what exists would need a new input and
therefore a golden-rule-5 change to a contract this lane does not own. That
change may well be worth making — a planner that knows the vocabulary proposes
fewer unsatisfiable steps — but it is a planning-contract decision with its own
trade-off (a planner constrained to what exists today cannot express a goal the
system should grow to meet), and settling it inside a tools ADR would be
reaching across the boundary this one spends §5 defending.

Nothing is blocked by leaving it open, which is why it can be left open:
ADR-0014 already treats a plan naming an unimplemented capability as a normal,
detectable outcome rather than an error, and reserved `NO_CAPABLE_TOOL` for it.
The registry is the authority on the vocabulary either way; delivery is issue
#60.

**One definition advertises one capability.** An integration that both sends and
reads email registers two definitions, because a single one would have to carry
one `risk_level` for two operations whose risk is nothing alike — and the
conservative merge (the maximum of the two) would make reading email as
gated as sending it, which is how a permission system trains its user to approve
everything.

Methods are `async` to match every other Protocol in `core`: the in-memory
registry this slice ships needs no I/O, but a registry that discovers tools from
a local daemon or a plugin manifest does, and a synchronous contract would have
to break to accommodate one.

### 6. The registry holds configuration, not personal data

Unlike `MemoryStore` (ADR-0007) and `PlanStore` (ADR-0014 §5), this contract
carries **no export/delete obligation**, and that is a deliberate judgement
rather than an omission. A `ToolDefinition` is a declaration made by code — Tier
2 operational configuration under ADR-0004 §1 — not data derived from or about
the user. The registry in this slice is not persistent at all: it is populated at
startup from whatever is registered and rebuilt each run, so there is nothing to
export and nothing that outlives a process to delete.

The Tier 0/1 data in the neighbourhood is real but is not the registry's:
credentials belong to integrations and are reached through ADR-0004 §3's
`SecretStore`, and what a tool *did* belongs to the `permissions` audit trail
(ADR-0004 §7). Should tool enablement later become per-user durable state, that
is a new decision with the data-rights obligations that follow, not a quiet
widening of this one.

`core/errors.py` gains `ToolRegistrationError(ToolError)`, under the existing
`ToolError`.

### 7. Deferred

- **Invocation.** There is no `Tool.invoke` and no result type in this slice.
  Both blocked consumers need the *metadata* and neither needs the call:
  selection ranks declarations, and a permission check rules before anything
  runs. Invocation drags in an error taxonomy, timeouts and cancellation,
  idempotency-key plumbing, and credential access through a `SecretStore` that
  is itself still uncontracted — a larger decision that deserves its own ADR
  rather than a corner of this one.

  Three constraints on that ADR are set **here**, because getting them wrong
  later is not recoverable:

  - **This registry is the only one.** A callable is bound to its definition at
    registration, inside `tools/`; invocation must not arrive as a second
    registry sitting beside this one. Two registries keyed by the same id could
    be rebound independently, and the failure that produces is the worst
    available: executing an implementation whose risk declaration is not the one
    the user approved.
  - **The approval record must pin the definition it ruled on** (§5, issue #54),
    or the same substitution is possible across a restart.
  - **ADR-0004 §2 must be amended first** (§3, issue #52).

  Because registration is internal (§5), none of this changes the `ToolRegistry`
  Protocol. Declaring a `Tool` Protocol *now*, with a lone `definition` property
  and no method, would be ratifying a seam with no implementation contact — the
  failure CONTRIBUTING explicitly warns about, and one whose shape depends
  entirely on invocation questions this slice has not answered.
- **Exactly-once execution** (ADR-0014 §7's debt, carried forward). The
  `idempotency` vocabulary lands here; requiring a key on the call, threading it
  through a retry, and holding a tool to its declared window are all invocation's
  to do, and until then the declaration is unexercised.
- **Per-call data reach, and with it ADR-0004 §7's minimisation rule.** The
  definition states a ceiling (§3); deriving what an individual call actually
  touches needs argument-level analysis and the invocation contract. Issue #57.
- **Parameter validation against `parameters_schema`.** The schema is carried
  (§4); validating a `PlanStep`'s parameters against it at selection time needs
  a JSON Schema implementation, which is a runtime dependency decision, and has
  no consumer until invocation exists.
- **Ranking and selection.** Which candidate to prefer among several — and how
  risk, cost and latency trade off — belongs to the selection stage in
  `orchestration`, informed by `permissions`. This ADR supplies the inputs.
- **Tool enablement and per-user configuration.** Whether a user has switched a
  tool off is policy state, not a property of the tool (§6).
- **A persistent registry.** In-memory only, for the reason in §6.
- **Capability namespacing or a published vocabulary.** Names are flat strings
  (§5). If collisions between integrations become real, a namespacing convention
  is additive.
- **Cost of transacted amounts** and the parameter-level spend policy that would
  consume them (§4).

## Consequences

- **The seventh first-vertical artifact exists**, and `permissions` and
  `orchestration` are unblocked — both on metadata, which is what both were
  actually waiting for.
- **Trust becomes a property of a declaration rather than of a list.** A policy
  can be written as "confirm anything at or above `HIGH`, refuse anything
  `IRREVERSIBLE` outside working hours" and it will govern an integration
  written after the policy was, which is the substance of VISION §3.
- **An under-declared tool does not load.** Making every safety field required
  converts the most likely integration bug — forgetting to say what a tool
  touches — from a silent under-protection into a construction error. The cost
  is real boilerplate on every definition, accepted deliberately.
- **A live trap in the obvious code is closed.** `RiskLevel.CRITICAL <
  RiskLevel.LOW` would be `True` under `StrEnum`'s inherited comparison; it is
  now `False`, and comparing a level against a bare string raises instead of
  answering wrongly.
- **ADR-0014 §4's "data only" convention is amended** to "no subsystem logic,
  intrinsic semantics allowed", with a three-part test for intrinsic (§2). This
  is a real widening of what may live in the most shared module in the codebase,
  and the mitigation is that the test is narrow enough to exclude the case
  ADR-0014 actually cared about — its own transition graph fails all three
  clauses. Reviewers now have a rule to apply rather than a precedent to argue
  from.
- **ADR-0014's capability debt is settled**: the vocabulary is open,
  registry-authoritative, and deliberately not an enum. Its **idempotency debt is
  not** — the guarantee is declarable here and unexercised until invocation, and
  §7 says so rather than letting a field name imply otherwise.
- **Gating is unconditional, so there is no predicate to get wrong.** No field
  or property on `ToolDefinition` exempts an invocation from `permissions/`;
  the type states facts and the policy draws conclusions. The cost is a
  permission round-trip for trivial reads, which ADR-0014 §4 already imposes by
  requiring an `approval_ref` on every claimed step.
- **A tool's off-device disclosure is a declared fact.** `discloses` gives
  ADR-0004 §2 something to police, and its required-ness means a tool that
  quietly transmits Tier 1 data has to say so in order to load.
- **A policy must read `discloses` alongside `reversibility`**, because a
  `REVERSIBLE` action can still be an irrevocable disclosure (§2). Keeping them
  independent preserves a scale that can tell a flight booking from a calendar
  entry; the cost is that a policy consulting only the reversibility scale would
  auto-grant something it should not, so this is a two-field rule `permissions`
  has to honour rather than a property the type enforces for it.
- **Data reach is a ceiling, so policy will over-prompt** (§3). Every
  `send_email` call is treated as a Tier 1 disclosure whether or not it is one.
  Accepted as the safe direction and as a bound a later per-call mechanism can
  tighten; the honest consequence is that ADR-0004 §7's minimisation rule is
  *not* enforceable from this contract alone (issue #57) — gating is, and that
  is what unblocks `permissions` to be written at all.
- **ADR-0004 §2 still reads as forbidding all tool egress**, and this ADR does
  not amend it — it cannot, without inventing the invocation contract. Ratifying
  this changes no egress behaviour because nothing is callable, but the
  contradiction is now recorded rather than latent, and closing it is a
  precondition on the invocation ADR. [Note (2026-07-20): **ADR-0017 supersedes that clause**, so the bullet above
  no longer states the live rule — tool egress is permitted in principle. The
  preconditions it names survive unchanged: the seam, per-call gating and the
  recipient rules are ADR-0017 §3's conditions on designating the boundary, and
  `tools/` transmits nothing until they hold in code and a later ADR ratifies
  that they do. Issue #52.]
- **Every integration ships at least as many definitions as it has operations**
  (§5). Gmail is not one tool. This is more registration code and it is the
  point — per-operation risk is the granularity a permission decision is made at.
- **A bad definition cannot be hot-fixed; it needs a restart.** An id is spent
  once used, so correcting a wrong `risk_level` means changing the code and
  starting again rather than re-registering over it. That friction is the
  intended direction for a security control, and it is what forecloses
  substituting a tool between approval and execution.
- **The ratified surface is four query methods.** Registration, the one part of
  a registry that will have to change when invocation lands, is not on the
  contract at all — so the change that is coming is a `tools/` change rather
  than a breaking Protocol change. The cost is that `orchestration` cannot
  compose a registry from parts; it receives one already populated, which is
  what injection means here anyway.
- **Nothing can be called yet.** A registry of definitions no executor can
  invoke is an unusual intermediate state, and the risk is that the contract is
  ratified without implementation contact — the failure CONTRIBUTING warns
  about. It is mitigated but not eliminated, and the mitigation is a
  **requirement on the implementation PR that follows this one, not something
  this ADR ships** — no code lands with the decision, by design (ADR-0015 §5).
  That PR must deliver an in-memory `ToolRegistry` and a shared conformance
  suite covering, at minimum: the id ordering of `find`/`all_tools`, a
  conflicting re-registration refused, a deregistered id refused on reuse, an
  unknown id and an unsatisfied capability both reading as empty rather than
  raising, and the §1/§3/§4 consistency rules rejected at construction —
  including the `discloses`-implies-`side_effecting` pair, a non-positive
  `idempotency_window` on a `KEYED` tool, a negative `latency`, a blank
  `description`, and a `PER_CALL` amount that is negative, infinite or `NaN`.
  It must also prove the immutability the audit story rests on: that a
  definition, the `ToolCost` nested inside it, and a `parameters_schema` left at
  its default all refuse mutation after construction. And it must pin the
  severity ordering in both operand orders, across all four operators, including
  that a comparison against a bare string raises rather than answering. The
  combinations that are deliberately *accepted* need pinning as well as the
  rejected ones — in particular a `REVERSIBLE` tool with a non-empty
  `discloses`, which §2 argues must stay legal and which a later reader would
  otherwise be tempted to "fix". Finally the **normalisations must be tested as
  observable behaviour, not assumed**: `capabilities()` fed duplicate,
  out-of-order capability names, and `reads`/`writes`/`discloses` constructed
  with duplicate, out-of-order tiers, each asserted to come back exactly sorted
  and de-duplicated. Both are promises this ADR makes about what consumers see;
  untested, two registries could satisfy every other requirement and still
  serialise an audit record differently. With those, the *lookup*
  seam is exercised; the *metadata's* fitness is argued from its two named
  consumers rather than demonstrated by one.
- **`cost` is an estimate nothing reconciles.** A tool whose declared
  `PER_CALL` amount is wrong will mislead a spend policy, and no mechanism
  detects the drift. `UNKNOWN` at least makes *absence* of the information
  visible; a wrong number stays invisible.
- **Declaring a tool is now wordy.** Nine required fields, two of them
  structured, before an integration author writes a line of behaviour. That is
  the deliberate trade of §1, and it will be felt most by the simplest tools —
  a clock reader must still state its cost basis, its idempotency, and three
  empty data-reach tuples.
- **Two substitution hazards are closed by decision, not by a type.** One
  registry only, and an id that cannot be rebound. The cross-restart residue —
  an approval that names an id rather than a definition — is genuinely open and
  is issue #54 against the invocation ADR.
- **New `core` surface:** `RiskLevel`, `Reversibility`, `CostBasis`,
  `ToolCost`, `Idempotency`, `ToolDefinition`, the `ToolRegistry` Protocol, and
  `ToolRegistrationError` — eight, against ADR-0014's fifteen, because execution
  state is not being modelled here.
- **Revisit when** invocation lands (does `ToolDefinition` need a timeout, or a
  rate limit? — and ADR-0004 §2 must be amended first), when `permissions`
  writes its first real `ActionPolicy` against
  these fields (the honest test of whether the metadata is the right metadata),
  or if capability-name collisions between integrations become real.
