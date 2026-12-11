# 4. Privacy and data handling

- Status: Accepted, partially superseded by ADR-0017 (§2's egress clause), ADR-0124 (§6's delete clause and §7's gating clause, each only as it reaches a device the owner has enrolled), ADR-0125 (§3's reader clause), ADR-0126 (§6's Tier 0 purge clause as it reaches a credential held outside the keyring, and §7's gating clause, each only for the offline whole-installation delete), ADR-0155 (§2's residency clause), ADR-0172 (§3's keyring clause, §6's Tier 0 purge clause and §7's gating clause, each only as it reaches a web-session credential), ADR-0202 (§3's keyring clause and §7's gating clause, each only as it reaches the remote browser listener's TLS key material) and ADR-0268 (§6's view and export limbs, each only as they reach one datum: the goal authorization store's per-goal closure record — a goal identifier, a goal version and whether that store's write fence stands — which is reached by no export and no viewing surface and carries no content of the user's. §6's deletion limb binds entire and the record is erased with the store's rows; §6's retention limb is reached by those rows before it is reached by the record; no other store and no other datum takes this scope) and ADR-0314 (§6's view and export limbs, each only as they reach the diagnostic record, which no surface shows and no export carries, and which the owner reads and copies as files on the server) and ADR-0327 (§7's gating clause, only as it reaches a gateway's verification of the sign-in edge's assertion on a hosted listener) and ADR-0452 (§6's view, export and delete limbs, each only as they reach a record the owner's sight does not hold, which no surface shows, no export carries and no delete reaches, for the length of the build and to be ruled before any deploy)
- Date: 2026-07-16
- Amended: 2026-07-19 (§2 — egress is permitted to the user-configured *set* of
  model providers, not exactly one, enabling ADR-0013 routing; see the amendment)
- Partially superseded: 2026-08-09 by ADR-0124 — **two clauses, each narrowly, and
  both because a second machine now exists.** ADR-0124 ratifies the hop off the
  device: the hub may serve a client on another device the owner enrolled, and the
  hub may not dial that device.

  **Replaced — §6's delete clause, only as it reaches an enrolled device.**
  "Deleting the user's data purges Tier 0 (keyring entries) and Tier 1 (database
  rows) together." That was written when one machine held everything. An enrolled
  device holds a Tier 0 credential in its own keyring, and a delete performed at
  the hub cannot reach it. In its place ADR-0124 §8 puts an **unenrolment act at
  the device** that purges that device's entry and needs no hub, a **hub-side
  delete that revokes every enrolment** so no device is left holding a credential
  to a store that is gone, and an obligation that the delete surface **report the
  devices it could not purge** rather than presenting itself as complete.
  Everything else §6 grants — view, export, delete, retention rules, and the purge
  of every Tier 0 and Tier 1 artifact on the hub's own machine — is untouched.

  **Replaced — §7's gating clause, only for a client's bootstrap credential
  read.** "Access to Tier 0/1 data and every side-effecting tool call is gated by
  the `permissions/` layer and recorded in an **audit trail**." A client reads its
  credential in order to reach the hub, and `permissions/` and the audit trail live
  behind that connection, so the gate is circular for that one read and for no
  other. ADR-0124 §6 exempts exactly it, against three replacements it requires
  together: the read is confined to one purpose and one path; custody is the
  operating system's own control on the keyring, the mechanism §3 below already
  chose; and every *use* of the credential is recorded at the hub, admissions and
  refusals alike. ADR-0124 states plainly that these are weaker than §7 — an OS
  prompt is custody rather than a policy decision about this access, and a device
  that reads the credential and never connects leaves no trace anywhere.

  **Not replaced — everything else, which is nearly all of it.** §1's tiers; §2's
  residency and telemetry clauses, ADR-0124 §3 finding every sentence of both still
  true and sending the residual question about residency's *intent* to **#95**;
  §3's keyring rule, which ADR-0124 §6 applies rather than narrows and to which it
  adds a third `SecretStore` consumer as a stacked addition; §4's at-rest posture;
  §5's redaction; §6's other rights; and **§7's minimisation clause and its gate
  over every other Tier 0 and Tier 1 access**, on the hub and on the device alike.
  ADR-0124 forbids citing its exemption to widen it to a second access. #74, which
  asks whether §7's gate reaches the model provider credential, is untouched and
  stays open on that subject.
- Partially superseded: 2026-08-09 by ADR-0125 — **one clause, and it is about
  which Protocol a reader is handed rather than about the keyring.** ADR-0125
  declares the `SecretStore` Protocol §3 provisions and has never had, splitting
  the seam into a reading face and a writing one.

  **Replaced — §3's reader clause.** "The `models/` and `tools/` layers read
  credentials through a small `SecretStore` Protocol (added to
  `core/protocols.py`) so the keyring backing can be faked in tests and swapped
  per platform." Those two layers only read, so ADR-0125 §8 hands them `Secrets` —
  the reading face — and states that neither holds `SecretStore`. A reader holding
  only §3 would wire them with the wider Protocol, which is ADR-0070 §1's first
  limb. The sentence's stated purpose is carried unchanged: `Secrets` is in
  `core/protocols.py`, is fakeable in tests, is swappable per platform, and is the
  only path either layer has to the keyring. What the split buys is that a layer
  which only reads cannot overwrite or delete the credential it reads.

  **Not replaced — everything else of §3, which is the part with the teeth.** Tier
  0 secrets still live in the OS keyring via the `keyring` library, never in the
  memory database and never in a committed file; ADR-0125 §7 applies that rule by
  forbidding any fallback to a file, an environment variable or a backend without
  the operating system's own access control, and requiring a visible refusal
  instead. §3's third consumer, the stacked addition ADR-0124 §12 recorded, is
  untouched and ADR-0125 adds no fourth — its scope enum is closed at three, so a
  fourth consumer owes its own ADR. §1's tiers, §2's residency and telemetry
  clauses, §4's at-rest posture, §5's redaction, §6's rights and §7 are all
  untouched: ADR-0125 §9 states that it gates nothing, discharges no ADR-0017 §3
  condition, and does not widen ADR-0124 §6's exemption. **#74 stays open on its
  own subject**, and ADR-0125 §8 records that the existing environment read of the
  provider key is pre-existing and not authorised by it.
- Partially superseded: 2026-08-10 by ADR-0126 — **one clause, one act, and the
  act is the one that gives §6's delete right a surface.** ADR-0126 rules that
  "deleting the owner's data at the hub" is the destruction of the contents of
  `Settings.data_dir`, performed by an offline console entry point in `service/`
  under the hub's instance lock with the hub stopped.

  **Replaced — §6's Tier 0 purge clause, only as it reaches a credential held
  outside the keyring.** "Deleting the user's data purges Tier 0 (keyring entries)
  and Tier 1 (database rows) together." §1 defines Tier 0 by what a value *is* —
  "OAuth tokens, API keys, refresh tokens" — and the parenthetical "(keyring
  entries)" is §3's assumption rather than §6's scope. On the hub's machine today
  that assumption does not hold for one value: the model provider credential the
  provider SDK reads from the process environment, which ADR-0125 §8 records as
  pre-existing and not authorised by it and which **#74** is open on. The act
  cannot reach a shell profile this system did not write, so ADR-0126 §6 requires
  it to **name that credential as not purged** and to name the act at which the
  owner removes it, and forbids it describing Tier 0 as purged. This is the same
  instrument ADR-0124 §8 used on this same sentence for an enrolled device's
  keyring entry — one unreachable custodian, named to the owner rather than
  silently missed — and it is **self-limiting**: it lapses for any credential a
  later lane moves into the keyring under §3, and authorises no new credential to
  be held outside one. **#909** carries the separate question of how a hub-side
  delete would reach a keyring entry at all, given that ADR-0125 §5 puts the
  deletion path on the consumer and §8 keeps `service` out of the seam.

  **Replaced — §7's gating clause, only for that act.** "Access to Tier 0/1 data
  and every side-effecting tool call is gated by the `permissions/` layer and
  recorded in an **audit trail**." Both halves are structurally unavailable to it:
  `permissions/` runs inside the hub and this act requires the hub stopped, and the
  audit trail is `<data_dir>/audit.db`, a file the act destroys — so a record of the
  act would be written into the thing being removed. ADR-0126 §11 puts three
  replacements in its place, and an implementation that omits any of them does not
  have the exemption: the act is confined to one purpose and one path; custody is
  the operating system's own control on an owner-only data directory and on the
  instance lock; and the owner confirms against the resolved path before anything
  is destroyed.

  **The audit residue is forbidden rather than merely absent, and that is why this
  is a supersession rather than an unmet obligation.** A durable record saying the
  owner destroyed everything is Tier 1 data about the owner surviving in a system
  they asked to hold nothing — §6's purge and §7's record cannot both hold for the
  act that empties the installation, and ADR-0126 §11 rules that the one giving way
  is the one whose purpose is to make *later* accesses reviewable.

  **Not replaced — everything else, which is nearly all of both sections.** §7's
  minimisation clause; §7's gate over every other Tier 0 and Tier 1 access, in the
  hub, in the other offline tools and on every device; §1's tiers; §2, §3, §4 and
  §5. And nearly all of §6: the user can still view, export and delete, `memory/`
  still exposes both, retention rules stand, and the act performs the purge of
  every Tier 1 artifact on the hub's own machine and of every Tier 0 artifact that
  is in the keyring — which today is none, because nothing writes one there yet.
  ADR-0126 §11 states that it does not cite, rest on or widen ADR-0124 §6's
  exemption, which stays confined to a client's bootstrap credential read; **#74**
  is untouched and this ADR's §3 keyring rule is applied rather than narrowed.
- Partially superseded: 2026-08-14 by ADR-0155 — **one clause, and it is the one
  #95 has been open on since 2026-07-19.** ADR-0155 answers #95: it decides what
  §2's residency clause governs, now that ADR-0154 has designated the `tools/`
  egress seam and a write-capable integration is about to be registered against it.

  **Replaced — §2's residency clause.** "All persistent data lives on the user's
  machine, under a single platform-appropriate data directory… No cloud storage by
  default." Read flatly that sentence forbids every write-capable integration —
  sending an email persists it in a mailbox — which contradicts §3, which provisions
  credentials for exactly those integrations, §7, which gates "every side-effecting
  tool call", this ADR's own Consequences, and ADR-0017 §1's rule as ADR-0124 §1
  restates it and ADR-0154 §1 designates the second boundary under. In its place
  ADR-0155 §1 puts the clause's **surviving scope**: it governs the assistant's own
  store — the persistent data this system keeps on the owner's behalf under the
  directory `Settings.data_dir` resolves — which lives on the owner's machine, under
  that one directory, and no part of which any component may place in a service
  another party operates. Membership is decided by where this system persists a
  value, never by what it contains. Persistence a connected service performs as the
  ordinary consequence of an egress call the owner authorised is outside the clause's
  scope, and is governed by ADR-0017 §1, ADR-0017 §3 and ADR-0148 instead.

  **And a prohibition this clause never carried is added beside it.** ADR-0155 §3
  defines **covered content** — a value obtained from any store under the data
  directory, and the output of any operation, model call or otherwise, supplied
  covered content, propagating through every operation and decided at each supply site
  from recorded origin rather than by inspecting content — and then forbids it
  reaching an egress span under two clauses that partition it by quantifying over
  every path the content derives from a store by: one governs content **any** of whose
  covered paths carries no model call, the other content **all** of whose paths do.
  The two are exclusive and exhaustive, so nothing escapes both, content merging a raw
  record with model output falls to the absolute clause, and no authorisation cures
  either — not a per-call user decision, not a standing policy, not a configuration or a
  connected
  account. It is deliberately the maximally restrictive reading and carries no time
  predicate and no exception. The ordinary send path is untouched because nothing on
  it *introduces* covered content — ADR-0150 §4 makes a span a key of the request's
  own parameters, so the runner carries what was composed, and the binder's connection
  read reaches the binding rather than a span. The model-chain clause is an **interim**:
  it forbids the case outright and reserves to an owner ruling only whether to ratify
  that permanently or to commission a later ADR designing a content-bearing approval
  surface compatible with ADR-0150 §10, under which a relaxation could then be
  considered. An owner ruling alone does not relax it. Both arms and their costs are
  named there; until then, the restrictive reading governs.

  That closes the hole adversarial review of PR #72 identified in
  the reading ADR-0017 declined to adopt: assistant-derived memory written into a
  calendar and excused because "the data now lives in the user's account". ADR-0155
  §4 states in a marked clause that **nothing in the tree enforces §3 mechanically
  today**, and names the recorded-origin surface that would, with an issue and a
  trigger. So the clause is narrower in reach and stronger in force than the sentence
  it replaces, and ADR-0155 §1 states what refusing the flat reading costs rather
  than arguing that the flat reading was never meant.

  **Not replaced — everything else, which is nearly all of it.** §2's egress clause
  is ADR-0017's and stays so; §2's telemetry clause and the configured-set amendment
  are untouched, as are §1's tiers, §3's secrets rule, §4's at-rest posture, §5's
  logging and redaction, §6's data rights and §7's gate and minimisation rule.
  ADR-0155 §5's third clause states in terms that §6's rights reach this system's own
  store and have never reached a message the owner sent, and §5's second clause
  states that ADR-0119 §12's absolute no-egress clause on evaluation traces is
  stricter and untouched. ADR-0155 adds no `core` surface, attests no condition of
  ADR-0017 §3 and relaxes and adds none, registers no tool and authorises no
  destination.
  **#95 is answered**; #57, #74, #83, #89 and the residues ADR-0154 §6 carries stay
  open on their own terms. The enforcement gap ADR-0155 §4 names is **#1154**.
- Partially superseded: 2026-08-21 by ADR-0172 — **two clauses, one narrow class,
  and the class exists because a browser has no keyring and no way to reach the
  hub's gate.** ADR-0168 ruled `track:web-client` milestone 13's browser gateway
  (#1230): a spoke binding a loopback TCP listener, admitting a browser on a **web
  session** it mints, holds in process memory and destroys when its process ends.
  ADR-0168 §6 classified that session's two halves and its single-use bootstrap
  value as Tier 0 under §1, found §3 and §7 engaged by them, and made one narrowly
  scoped supersession covering both a **prerequisite of the implementing lane**.
  ADR-0172 is that supersession, and it engages a **third** clause ADR-0168 did
  not name — §6 — because authorising a Tier 0 credential outside the keyring
  gives that clause a holder no delete act at the hub can reach.

  **Replaced — §3's keyring clause, only for the web-session credential class.**
  "Tier 0 secrets are stored in the **OS keyring** via the `keyring` library." A
  browser has no keyring, no `SecretStore` and no path to `select_backend`, whose
  five-prefix allow-list correctly admits only the operating systems' own
  keyrings — so there is nothing to wire, and ADR-0172 §2 records that **no
  browser session design escapes the clause**: whatever admits a returning
  browser is a value the browser holds, and a cookie is no more the OS keyring
  than web storage is. In its place ADR-0172 §2 puts four replacements, an
  implementation omitting any of which does not have the exemption: the values are
  read on the admission path and for no other purpose; on this system's side they
  never leave process memory and are held as verifiers rather than as values, so
  nothing this system writes holds the class at all — a stronger posture than the
  clause it replaces on the side this system controls, and silent about the
  browser's side, which is why §6 is engaged; on the browser's
  side custody is the browser profile's own file permissions, which is the
  operating system's own access control this clause itself chose; and every value
  is minted by this system and **ceases to admit anything** no later than the end
  of the gateway process — a session half also at ADR-0168 §8's absolute or idle
  bound, the bootstrap value also on its single use. That fourth replacement
  binds the value's *capacity to admit* and never the persistence of
  its bytes — no implementation is obliged to make a browser forget anything, and
  bytes a browser keeps past that point verify against nothing, because ADR-0168
  §4 has the gateway reconstruct no session from what a browser presents after a
  restart. **The rest of the same bullet is applied rather than
  superseded** — no value in the class is written to the memory database or any
  other database, none is ever committed, and the `.env` sentence authorises
  nothing. ADR-0172 §2 also states that a **durable** browser-held credential is
  not authorised: the bound is a condition of the exemption, so a design removing
  it loses the exemption instead of inheriting it. The class is closed at those
  three values; a **verifier** the gateway retains is expressly not in it and not
  Tier 0, on ADR-0124 §6's rule that retaining only a verifier means holding no
  Tier 0 secret at rest.

  **Replaced — §6's Tier 0 purge clause, only as it reaches that same class.**
  "Deleting the user's data purges Tier 0 (keyring entries) and Tier 1 (database
  rows) together." A live web session is held in a browser profile and in a
  running gateway process, and a delete act reaches neither: the gateway
  ordinarily runs on the browsing device rather than the hub's machine (ADR-0168
  §2), and ADR-0126 §2 requires the offline delete act to run with the hub
  stopped. ADR-0172 §4 puts two replacements in the clause's place: **the act that
  removes the class is stopping the gateway process**, performed at the machine
  that runs it and needing no hub, after which every session has ended (ADR-0168
  §4) and what a browser still holds verifies against nothing; and a delete act
  that cannot perform it **names the class as not purged** and names that act,
  never describing Tier 0 as purged. No clause obliges a delete act to reach,
  stop or enumerate a gateway. This is the **third** unreachable holder this
  sentence has acquired — after ADR-0124 §8's enrolled device and ADR-0126 §6's
  operator environment — and it takes the instrument both took. ADR-0172 §4
  records why ADR-0126's supersession does not extend to it: that scope reaches a
  credential "on the hub's own machine", its report clause describes the
  operator's environment credential, and it forbids any lane citing it to hold a
  new credential outside the keyring. Everything else §6 grants — view, export,
  delete, retention rules, and the purge of every Tier 1 artifact and every
  keyring-held Tier 0 artifact a delete act does reach — is untouched.

  **Replaced — §7's gating clause, only for a gateway's reads and verifications
  of that class on the admission path.** "Access to Tier 0/1 data and every
  side-effecting tool call is gated by the `permissions/` layer and recorded in an
  **audit trail**." Both halves are the hub's — `permissions/` runs inside it and
  the audit trail is `<data_dir>/audit.db`, a Tier 1 store ADR-0083 gives it
  exclusively — and the access is the one by which a browser becomes able to reach
  the hub at all, so the gate is circular in ADR-0124 §6's exact sense. It is also
  self-defeating here in a way ADR-0124's case was not: ADR-0168 §9 requires the
  gateway to serve its listener whether or not the hub is reachable, so a
  hub-gated admission could never deliver the message that the hub is down.
  ADR-0172 §3 puts three replacements in its place: one purpose and one path;
  operating-system custody at both ends, where `permissions/` cannot run; and the
  **session's admission** *recorded* under ADR-0168 §6's record clause — the mint
  that created it and every refusal, a failed verification included. ADR-0172 §3
  states the replacements as weaker than §7 in three distinct ways: the record is
  **emitted and not retained**, since ADR-0168 §6 has the gateway retain none of
  it and where it lands is the operator's; custody is not a policy decision about
  *this* access; and an admission is not a use.

  **ADR-0172 §4 rules the question ADR-0168 §6 left open by name.** No record is
  written for a Tier 0 read a live session admits. The ground is not cost: a rider
  on a live session issues its requests through the owner's own browser, over the
  owner's own connection, carrying the owner's own two halves, so a per-request
  record increments identically for the owner and the rider and cannot
  distinguish the case it would exist to reveal. The shortfall is stated rather
  than closed — an auditor sees the mint and every failed attempt, not the
  successful verifications — and the ruling is scoped to a session whose power
  ends with its gateway process, so milestone 16's durable session reopens it and
  may not inherit it. Nothing in ADR-0172 decides whether this system's logging
  should carry a retention policy; ADR-0168 §6 declines that as a project-wide
  question and it stays declined.

  **Not replaced — everything else, which is nearly all of both sections.** §3's
  second bullet, the reader clause as ADR-0125 §8 replaced it, is untouched and
  read neither more widely nor more narrowly: no value in the class travels
  through `Secrets` or `SecretStore`, so neither Protocol gains a consumer and
  ADR-0125 §7's refusal of a backend without the operating system's own access
  control is applied rather than narrowed. §7's minimisation clause and §7's gate
  over every other Tier 0 and Tier 1 access stand, in the hub, in the offline
  tools, on every device and elsewhere in a gateway. §1's tiers are used as
  given — the class is Tier 0 *because* of §1, and ADR-0172 refuses
  reclassification as the way to avoid this record. §2, §4 and §5 are untouched,
  §5 being what shapes ADR-0168 §6's record into an enumeration of permitted Tier
  2 facts. ADR-0172 §1 closes the
  class at three kinds of value, puts the gateway's own device credential
  expressly outside it, and forbids any lane citing the ADR to place another Tier
  0 value outside the keyring or to widen the class by resemblance. It neither
  cites nor widens ADR-0124 §6's exemption or ADR-0126 §11's, and **#74 stays open
  on its own subject**. That §7 now carries three narrow exemptions, and whether
  the clause should be restated rather than exempted a fourth time, is **#1321**.
- Partially superseded: 2026-08-27 by ADR-0202 — **two clauses, one closed class,
  and the class exists because a browser will not hand a microphone to a page that
  is not in a secure context.** ADR-0174 §7 ruled that the gateway's remote browser
  listener speaks plain HTTP, decided no transport-layer security arrangement for
  it, and made a lane that finds the surface needs a secure context **stop** and owe
  "a ratified decision on the scheme". `track:voice` milestone 19 asks for
  push-to-talk in a browser on another device, which fired that stop (#1668).
  ADR-0202 is the scheme decision: the listener serves HTTPS on a certificate the
  overlay obtains for a name it assigns, terminated in the gateway's own process,
  and it refuses to bind without one. Its private key is a **file** on that machine,
  which is what engages this ADR.

  **Replaced — §3's keyring clause, only for the remote browser listener's TLS key
  material.** "Tier 0 secrets are stored in the **OS keyring** via the `keyring`
  library." The key is Tier 0 under §1 and it is not in the keyring. Two ratified
  clauses close that route before any code: ADR-0125 §2 shuts `SecretScope` at
  three members and rules that a fourth consumer needs a fourth member, "which is
  `core` surface and therefore its own ADR", and ADR-0125 §8 rules that
  `interfaces` — where the gateway lives — holds neither face of that seam. So the
  keyring would cost two contract decisions ahead of any TLS code. It would also
  **buy nothing**: the key is not this system's to mint, since the overlay agent
  generates it on the machine, writes it, and rewrites it on every renewal, so
  routing it through the keyring means copying a Tier 0 value into a second durable
  store and keeping the copy in sync or serving a stale one. **The class is closed
  by role and by path, not by provenance** — the key at the path ADR-0202 §8 names
  and the certificate beside it, read at bind and for the sole purpose of building
  that listener's TLS context — and ADR-0202 §3 forbids any lane citing it to place
  another Tier 0 value outside the keyring, "however closely it resembles this one".
  **The rest of the same bullet is applied rather than superseded**: the key is
  never in the memory database and never in a committed file.

  **Replaced — §7's gating clause, only as it reaches the same class.** "Access to
  Tier 0/1 data and every side-effecting tool call is gated by the `permissions/`
  layer and recorded in an **audit trail**." Both halves are **structurally**
  unavailable rather than declined: `permissions/` runs inside the hub, the trail is
  `<data_dir>/audit.db` which the hub owns exclusively (ADR-0083), and the read
  happens at process start — before any hub connection, any session and any request
  exists. There is no principal to check; the reader is the process the owner
  started, on the machine whose key it is, opening a file the owner placed there.
  ADR-0202 §10 puts **three replacements** in that exemption's place, an
  implementation omitting any of which does not have it: the read is confined to
  **one purpose and one path**, at bind, after which nothing else reads the key;
  **custody is the operating system's own control**, on a file the gateway's user
  owns with no group or other permission and the ancestor walk `wire/custody.py`
  already performs; and the **bind is disclosed** to the owner, while a failure to
  read is a gateway that does not start and reports why. That third replacement
  reaches a **bind and not a use**, and its **emission and not its retention**: it
  is a line on standard output, it makes no read reviewable after the fact, and
  ADR-0202 forbids any lane presenting it as a durable or reviewable record. The
  custody predicate is **ownership and mode** and is expressly not a claim that no
  other user can read the key — ADR-0084 §1's caution that a filesystem walk "can be
  wrong — a bind mount, an ACL, a symlinked ancestor" comes with it unchanged.
  **§7's second bullet — data minimisation — is not superseded**, and neither is
  §7's gate over every other Tier 0 and Tier 1 access anywhere in this system.

  **Examined and not superseded.** §6's Tier 0 purge clause is untouched: unlike
  ADR-0172's class there is a file at rest, but it is the overlay agent's to write
  and remove and no delete act of this system's is made to miss it by ADR-0202,
  which adds no store and no retention. §1's tiers are used as given — the key is
  Tier 0 *because* of §1, and ADR-0202 refuses reclassification as the way to avoid
  this record. §2, §4 and §5 are untouched; §4's `0600` posture is applied rather
  than modified, and §5's rule that logs carry Tier 2 only is applied by ADR-0202's
  Tier 2 classification of the bind disclosure. **ADR-0172 §3's bar on citing its
  exemption toward a fourth is honoured**: ADR-0202 §10 makes the argument from
  scratch and says so, and if that argument is rejected this exemption falls rather
  than surviving on ADR-0172's, ADR-0124 §6's or ADR-0126 §11's. That §7 now carries
  a fourth narrow exemption, and whether the clause should be restated rather than
  exempted again, remains **#1321**.
- Partially superseded: 2026-09-15 by ADR-0268 — **two limbs of one clause, one datum, and the
  datum exists because an authority now has to be refused while its goal is closed.** ADR-0268
  ends every authorization of a goal when a closing act of that goal is taken, and makes the
  ending total by having the authorization store hold a **closure record** per goal: a goal
  identifier, the `goal_version` the act carried, and whether the store's write fence stands. The
  record is raised by the ending, lowered by nothing, and lifted — not removed — when a reopen
  clears the fence, because a record that could be removed leaves a paused earlier act able to
  retire an authorization the reopened request established and to fence a live goal. That it
  survives is what engages this ADR.

  **Replaced — §6's view and export limbs, each only as they reach that record.** *"The user can
  **view, export, and delete** their data."* The record is Tier 1 by its key, and ADR-0268 states
  that no `export` and no surface carries it: ADR-0254 §16 fixes that store's export over its
  **rows**, and the record is not a row. The sharpest case is a goal fenced while the store holds
  no row of it, where no row of that store carries the identifier either.

  **What stands in its place, and it is stated rather than assumed.** The record carries **no
  content** — no goal statement, no argument value, no span of the user's words, no basis, no
  instant, no disposition — which is the Tier-1 content §1 and ADR-0254 §16 name. Its identifier
  is the goal's, which `PlanStore.export` carries as a matter of course. And it accumulates one
  record per goal the user closed, against one row per authorization that ADR-0254 §16 retains
  forever with no `delete(id)`, so §6's *"data does not accumulate indefinitely"* limb is reached
  by those rows before it is reached by the record.

  **§6's deletion limb binds entire** and is what the record takes: `clear` erases it with the
  rows, and §6's Tier-0-and-Tier-1 purge clause is untouched. **§§1-5 and §7 stand entire**, and
  **no other store and no other datum takes this scope** — a lane reading it as licence to retain
  anything else outside an export has breached it. Whether the projection that would satisfy both
  limbs should be built, and what it would cost (a `core` type, a third store member and a scope
  on ADR-0254 §16's export clause), is **#2410**.
- Partially superseded: 2026-10-13 by ADR-0314 — **two limbs of one clause, one store.**
  ADR-0314 adds a diagnostic record, opt-in and off by default: one file per activation in
  the data directory holding what each phase was given and returned. It is Tier 1, and it is
  safe to hold only because nothing in the system reads it back.

  **Replaced — §6's view and export limbs, each only as they reach that record.** No surface
  of the system shows it and no export carries it; the owner reads and copies its files on
  the server, as JSON lines. **§6's deletion limb binds entire**: deleting the owner's data
  destroys the record with the data directory (ADR-0126 §1:2). §6's retention limb is
  answered by the record's window, which deletes each file after 30 days by default.
  **§§1-5 and §7 stand entire**, and no other store takes this scope. This scoped replacement
  takes effect on ratification of ADR-0314. This reciprocal header record accompanies the
  numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below
  are preserved.
- Note (2026-07-20): **§2's egress clause is superseded by ADR-0017.** That
  clause named `models/` the only component permitted to send user data
  off-device; ADR-0017 §1 replaces it with `models/` plus a designated
  integration seam inside `tools/`. This is a note, not a status — the `Status`
  line above is this ADR's only status field. Everything else here stands: §1,
  §§3–7, and §2's residency and telemetry clauses. See the note at the end
  of §2.
- Note (2026-07-26): §2's configured-set amendment (2026-07-19, an in-place
  amendment) predates ADR-0070's amend-vs-supersede test and is left as-is — it
  is **not precedent** for in-place decision changes, which ADR-0070 §1 now
  governs. Retrofitting it would itself violate append-only (ADR-0070
  Consequences; issue #71). Appended note, not a status change.
- Partially superseded: 2026-10-18 by ADR-0327 — one scope. §7's gating clause, only
  as it reaches a gateway's verification of the sign-in edge's signed assertion on a
  hosted listener's admission path, which `permissions/` cannot gate because it sits
  behind the hub connection that admission decides. Three replacements stand in its
  place (ADR-0327 §9): the assertion is read for admission alone, on one path; its
  custody is the box's loopback and the gateway's process memory for one check; and
  every mint and refusal is recorded. The assertion stays Tier 0 under §1, and §3 and
  §6 are not superseded, because this system stores no assertion anywhere. Every other
  access stays under §7. This replacement takes effect on ratification of ADR-0327.
  This reciprocal header record accompanies the numbered draft under ADR-0070 and
  ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-11 by [ADR-0452](0452-for-the-length-of-the-build-the-sights-outcomes-beyond-the-rows-a-storys-notes-held-by-their-own-stamps-and-a-converted-join.md) — three limbs of one clause, for the length of the build alone, from PI-a's merge, and to be ruled, by the owner's word or a decision, before any deploy (ADR-0452 §3:3). §6's view, export and delete limbs, each only as they reach a record whose privacy neither is anyone nor names the owner: the owner's own act's sight holds no such record (ADR-0420 §6:9), so no surface shows it, `export_domain` exports it by neither domain, and the owner's forget, delete and the other acts answer as for a record never written, a conversation keeping such a message included (ADR-0452 §3). Such a record reaches a hub by a fault, by a place or a connection whose starting viewers the owner's own command set without the owner, or by a story narrowed to no one; the memory and notification purges still take an episode, a memory with a deadline and a notification with a retention at their deadline. §6's retention limb, and the deletion of the owner's data whole, bind entire; every other record stays under §6. This replacement takes effect on ratification of ADR-0452. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

The assistant's value comes from knowing its user deeply: goals, routines,
relationships, communication style, and — via tool integrations — access tokens
for calendars, email, GitHub, messaging, and smart-home devices. That makes the
data it holds among the most sensitive a person owns. Trust is a core product
pillar (see `README.md`), and `memory/`, `tools`, and `permissions` all depend
on how we classify, store, protect, and expose this data. We need a ratified
policy before those subsystems are built, rather than retrofitting one.

ADR-0002 already commits us to a **local-first** architecture (SQLite by
default) and confines model access to the `models/` layer. This ADR builds the
data-handling rules on top of that foundation.

## Decision

### 1. Data classification

Every piece of stored data is one of three tiers, and its tier determines how it
is handled:

- **Tier 0 — Secrets/credentials:** OAuth tokens, API keys, refresh tokens.
- **Tier 1 — Personal data:** user-model facts, memories, conversation history,
  anything identifying the user or third parties (PII).
- **Tier 2 — Operational:** non-sensitive settings, caches, logs (which must
  never contain Tier 0/1 data — see §5).

### 2. Residency and egress (local-first, minimal egress)

- All persistent data lives on the user's machine, under a single
  platform-appropriate data directory (resolved via `platformdirs`, e.g.
  `~/.local/share/ai-assistant/` on Linux). No cloud storage by default.
- The **only** component permitted to send user data off-device is the
  `models/` layer, and only to the model provider the user has configured.
  Every other egress is a bug. (Singular here reflects the single-adapter
  `models/` of the time; see the **Amendment** below, which reads this as the
  configured *set*.)
- **Telemetry is off by default and there is no data egress for
  observability.** pydantic-ai's `logfire-api` is a no-op unless Logfire is
  explicitly installed and configured; instrumentation that transmits data
  requires a documented, opt-in setting.

**Amendment (2026-07-19): "the model provider" becomes the configured set.** The
egress rule above was written when `models/` held a single adapter and no way to
choose between providers. Its wording — "only to **the** model provider the user
has configured" — therefore reads as *exactly one*. ADR-0013 adds routing and
fallback, where a failure at one provider re-sends the conversation (Tier 1) to
the next candidate, which that wording forbids.

The rule is amended to: **user data may be sent only to model providers the user
has explicitly configured.** Singular becomes a set; nothing else changes.

The property this ADR is protecting is *minimal egress to endpoints the user
chose*, and that is untouched — "explicitly configured" carries the same weight
for the fifth provider as for the first. What the original wording additionally
implied, accidentally, was a cardinality limit, and no argument in this ADR
supports one: §2's rationale is about **who** receives data, never **how many**.

Constraints that make the plural safe live in **ADR-0013 §6** and are binding
here:

- A route list may contain only providers the user explicitly configured;
  fallback is not permission to reach a provider the user never chose.
- `RoutingProvider` never acquires a provider — it receives fully-constructed
  ones by injection, so it cannot widen the set of reachable endpoints, only
  re-send to one already wired in. The obligation therefore falls on whoever
  composes the pipeline (`orchestration`).
- A configured route must require its own credential, so a provider the user has
  not set up cannot become a silent fallback.

**Accepted cost.** A user who configured a fallback and then forgot may not
expect a prompt to reach it during an outage. Which provider answered a request
is not currently surfaced anywhere; ADR-0013 §6 records that as an open gap to
close once there is an interface to report it. Until then the mitigation is that
every provider in a route list is one the user deliberately configured and
credentialed.

**Scope.** This amends the wording of §2 only. §1 (tiers), §3 (secrets), §4
(encryption at rest), §5 (logging and redaction) and §6 (data rights) are
unchanged, and "every other egress is a bug" still holds — the amendment widens
*which* providers are legitimate recipients, not *which components* may transmit.
`models/` remains the only one.

**Note (2026-07-20) — §2's egress clause is superseded by ADR-0017.**
Appended without altering anything above it. The clause above is **no longer
the live rule**: user data may leave the device from `models/` or from a
designated integration seam inside `tools/`, per **ADR-0017 §1**. ADR-0017
argues that the clause contradicted the tool layer §3, §7 and this ADR's
Consequences already provision for. Read the clause above as the historical
rule and ADR-0017 for the current one.

Two things this does not change. `tools/` transmits nothing today — its seam is
approved in principle and stays undesignated until ADR-0017 §3's conditions
hold in code and a later ADR ratifies that they do. And the configured-set
amendment's closing sentence ("`models/` remains the only one") stands as
written, an accurate record of what that amendment decided and deliberately
declined to decide; ADR-0017 §6 explains why it is annotated rather than
rewritten.

### 3. Secrets/credentials (Tier 0)

- Tier 0 secrets are stored in the **OS keyring** via the `keyring` library —
  never in the memory database, never in a committed file. `.env` is for local
  developer convenience only and is git-ignored.
- The `models/` and `tools/` layers read credentials through a small
  `SecretStore` Protocol (added to `core/protocols.py`) so the keyring backing
  can be faked in tests and swapped per platform.

### 4. Encryption at rest (Tier 1)

- The memory database is created with owner-only file permissions (`0600`) in
  the user's data directory.
- **Baseline** protection assumes the host uses OS full-disk encryption; this
  assumption is documented for the user.
- **Application-level encryption of the memory store is supported and
  configurable** (via SQLCipher), with the key held in the OS keyring. It is
  **off by default** and opt-in: for a single-user local app the baseline
  (OS full-disk encryption + `0600` perms) is adequate, and default-on
  encryption would impose real key-management/recovery burden (a lost key means
  unrecoverable memory). Users who cannot rely on disk encryption can enable it.

### 5. Logging and redaction

- Logs are Tier 2 only. Tier 0/1 data must never be logged.
- structlog is configured with a redaction processor that drops/masks known
  sensitive keys (tokens, secrets, message bodies, PII fields) as a safety net;
  redaction failing closed is preferred over leaking.

### 6. User data rights (retention, export, deletion)

- The user can **view, export, and delete** their data. `memory/` exposes
  export (portable JSON) and delete operations from day one.
- Memory supports **retention rules** (e.g. TTLs, size caps) so data does not
  accumulate indefinitely; specifics are set per memory type when `memory/` is
  designed.
- Deleting the user's data purges Tier 0 (keyring entries) and Tier 1 (database
  rows) together.

### 7. Permissions, audit, and minimization

- Access to Tier 0/1 data and every side-effecting tool call is gated by the
  `permissions/` layer and recorded in an **audit trail**, making the
  assistant's behaviour transparent and reviewable (a Tier 1 store itself).
- **Data minimization:** collect and store only what a capability needs, and
  send the minimum necessary context to the model provider. Prefer references
  over copies where practical.

## Consequences

- New dependencies when the relevant subsystems land: `keyring` (Tier 0) and,
  if application-level encryption is adopted, a SQLCipher binding — each with a
  fake for tests.
- `core/protocols.py` gains a `SecretStore` Protocol; `memory/` must implement
  export/delete/retention and owner-only file permissions; `tools/` must read
  credentials only via `SecretStore`; `permissions/` owns the audit trail.
- We will add an import-linter contract asserting that only `models/` (and the
  designated `tools/` integration boundary) imports network/provider clients, so
  the minimal-egress rule is mechanically enforced like the other boundaries.
- Application-level encryption remains available but off by default; users
  relying on it accept that a lost keyring key means unrecoverable memory.
- Building for user data rights (export/delete/retention) from the start is
  cheaper than retrofitting them into a populated store later.
