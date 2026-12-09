# 447. A checked text from a work whose sight does not hold the owner's chats goes into a new conversation of the owner's, written outside the filter

- Status: Proposed
- Date: 2026-12-09
- Scope: the decision ADR-0445 §15 owes, on the write of a text into the owner's own hub chat for a
  work whose sight does not hold the owner's hub chat conversations, and lane PS, which builds it.
  It states its status and scope (§1); the one entry such a work is listed (§2); the checks a text
  into it meets (§3); the conversation the write makes, and the write (§4); which writes go
  outside the filter (§5); what the work is given (§6); what the written message makes visible
  (§7); the order (§8); what ends when (§9); what changes against `main` (§10); earlier decisions
  (§11); what it leaves (§12); and whose each point is (§13).
- Authorization: the owner's two answers of 2026-12-09, quoted verbatim in ADR-0445 §16 and cited
  from there, and the coordinator's rulings of 2026-12-09, given to the lane that wrote this
  decision, which the coordinator assigned 0447, one of them given anew after that lane stopped on
  it (§13). The work is owner-directed and under no milestone (the owner, 2026-12-06: "do the one
  build, no milestone needed"). **Every rule here is the coordinator's ruling, and every wording
  this decision's own** (§13), for the coordinator to ratify or turn back.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code. It decides a further write outside the filter, a conversation
  the hub starts for a work's text and an entry for a place not yet made, and which merged clauses
  stop describing the hub when they land, so it takes the adversarial and the architecture review.
- **Partially supersedes**, in the scope §11 gives, each from PS's merge: ADR-0387 (§3:1, §3:2
  and §7:4, each in the addition alone); ADR-0383 (§8:2 and §9:1, each in the addition alone);
  ADR-0364 (§3:2's *An entry is a connection with one place, or one place of a many-place
  connection* and §3:5, each in the addition alone, for the entry); ADR-0293 (§2:2, in the
  addition alone); and ADR-0445 (§3:4). It amends nothing else.

## Context

The owner ruled on 2026-12-09 that a work started by an event, a stranger or a shared chat may
send a message into the owner's own chat, checked like any other send, the chat offered as a place
to send to and its history staying hidden from that work (ADR-0445 §3, §16). ADR-0445 §3:4 kept
what the merged decisions give: a hub chat conversation a work's sight does not hold is not listed
to it and a text into one is not written, and §15 owed a decision and a lane of their own before
the build's deploy. This is that decision; lane PS builds it.

The first ruling put to this decision's lane had such a work listed one entry for the hub chat,
resolved at the write to the owner's most recently active conversation. The lane stopped on it:
the checks read a place when the text is authorized, so a conversation chosen later would be
written without the check that place's audience needs; the entry's presence would have marked
whether any conversation exists; the most recently active conversation can be one a stranger's
device is writing in; and the entry was no kind of entry ADR-0364 §3:2 names. The coordinator
withdrew it and ruled that the entry opens a new conversation, so that no existing conversation is
read, chosen or written into for it (§13).

**As built**, read at `main` `0288cb18a`:

- **The write.** Acting writes a text only where authorizing allowed it with an effect id
  (`PhasePath._message`): `PhasePath._written` takes the place's writer from `PhasePath._target`,
  claims the message's effect record through the plan store bound to the work's sight, naming the
  place, then calls `_ConversationWriter.deliver`, which calls `ChatWriter.send`.
  `ChatWriter._store_for` gives the unbound chat space where the place is one of the work's own
  (`ActivationState.owns`) and the store bound to its sight otherwise, whose append raises
  `UnknownConversationError` for a conversation it does not hold, logged `chat_message_unwritten`.
  `PlanStore.finish_activation_effect` records the outcome and position, and no member changes an
  effect record's place.
- **The checks.** `AuthorizingStage._message` admits the input's place, a taken input's place or a
  shown place, and in a work that keeps a list a place on the list alone.
  `AuthorizingStage._message_decided` sorts the text (`_sorted_text`): `reply` where its place is
  one an input of the work came from, `to_self` where `place_acts.whose_own` names a requester, and
  a text that is no reply into a place whose holder cannot be read is broken (ADR-0427 §3:4).
  `PhasePath._messages_owned` reads each holder when the round is authorized, and the check of a
  send reads the audience handed in with the place, `place_acts.audience_of`, the place's kind's.
  From PO-d a place's audience is read from its settings (ADR-0444 §2:5, §5:2; ADR-0420 §8:1).
- **The listing.** `Engine._shown_connections` lists the most recent conversations through the
  store bound to the work's sight, the origin added from the input, the line's chat where
  connected, the schedule, the approvals and the accounts.
- **A conversation's start.** `Engine.start_conversation` starts one for a device:
  `DeviceChecks.starting` refuses a device not in "my devices" and passes the hub itself, and
  `ConversationLifecycle.start` writes `ConversationStore.start` with `start_score` of
  `source_home`, which is the owner's home whoever asks. The store mints a fresh id, writes the
  conversation empty and shown on "my devices" in one transaction, and records the change. The
  system's own chat has one thing record, which names the owner, written at every start
  (`place_connection` gives `conversation` for every conversation). A place's settings are written
  only for a place the hub has (`place_acts._hub_has` reads the conversation by its id), so a
  conversation not yet started has none. An empty unstamped conversation is dropped by
  `ConversationStore.drop_if_eligible` once its last activity passes the retention horizon.
- **What a model is shown of a send.** A `send_text` call's episode entry holds a
  `RecordedDelivery`, whose `went` `_did_text` in `orchestration/planning.py` renders by the
  place's `L` label or, where the work holds none, by its kind and instance id; `_Request._delivered`
  renders it by label or by the place string.

**Words** are ADR-0445's and ADR-0420's. **The entry** is §2:1's. **The entry's conversation** is
the conversation §4:1 starts for a work. **A work listed the entry** is one §2:1 names. A bare
section reference, such as §3:1, is to this decision.

## Decision

We will list a work whose sight does not hold the owner's hub chat conversations one entry for the
hub chat, everywhere the hub chat is wired; check a text into it against a fixed place, a new
conversation of the hub chat; start that conversation, the owner's, when acting writes an allowed
text, and write the text into it outside the filter, one conversation per work; write a checked
text into an owner's conversation the work's sight holds outside the filter too; give the work
only whether the write was made; and leave what the written message makes visible as built.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §7 hold from PS's merge and do not end with the build; while one person is
> admitted they reach the owner's chats alone. §8 holds from this decision's merge until PS's.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core` type,
> field, value, stored shape or wire frame.

### 2. The entry

> **Normative.** A work whose bounds by requester and by sender are not all a `person` bound for
> the owner (ADR-0442 §9:2), and that keeps no list, is listed one entry for the hub chat, in
> ADR-0445 §4:2's form and at `HUB_STAMP`, wherever the hub chat is wired, whatever the conversation
> store holds. Its place is a new conversation of the hub chat, the owner's own, not yet made.

> **Normative.** The entry is listed only where the hub chat's thing record can be read and names
> the owner (ADR-0445 §7:2, ADR-0427 §3:3).

> **Normative.** A work whose bounds are all a `person` bound for the owner is listed the owner's
> conversations as `main` lists them, and not the entry; a work that keeps a list, a task's or an
> approval's, is listed nothing new (ADR-0445 §3:2); and the line's chat stays its own entry.

> **Normative.** The entry shows no count, order, identifier, instant or label of any
> conversation and nothing stored in one, and no conversation store is read to list it: ADR-0387
> §4:3, ADR-0383 §7:7 and §8:4 and ADR-0369 §10:6 stand.

> **Normative.** `search_connections` never returns the entry (ADR-0445 §5:1).

A work listed the entry is still listed, as on `main`, every conversation its bound store gives
back: its own origin, and a conversation it holds through a message it sees by its score. The
entry's presence turns on the work's bounds and the hub's wiring alone, so it marks nothing a store
withholds; that the hub can start a conversation is no record.

### 3. The checks

> **Normative.** A text into the entry is a call checked as ADR-0445 §5:2 has every text checked,
> against a fixed place: its holder is the one the hub chat's thing record names (ADR-0427 §3:2),
> and its audience is that of a conversation with no settings record, the hub chat kind's declared
> audience, the owner, with no carrier (ADR-0420 §8:2, §8:3).

> **Normative.** A text into the entry is never sorted `reply` (ADR-0418 §4:8): the entry is no
> place an input of the work came from.

> **Normative.** A text into the entry whose holder cannot be read is a broken call (ADR-0427
> §3:4), and makes no conversation.

> **Normative.** Nothing here passes a send the checks would stop.

The audience read at authorization is the audience the write meets. A settings record is written
only for a place the hub has, and the entry's conversation does not exist until acting starts it
under a fresh id, so no command can set its audience or its starting viewers before the text is
written. A command made on it after it is started can change its settings between the start and
the append, as one can for any conversation between a text's authorization and its write; a text
already checked is not checked again for it, on `main` or here. The check of a send reads the
audience the place's kind declares until PO-d and the place's settings from it, and both give a
new conversation the owner.

### 4. The entry's conversation, and the write

> **Normative.** Acting starts the entry's conversation for a text whose verdict allows it, after
> the claim's own checks of the work's home and score and before its effect record is claimed, so
> that record names it: started as `Engine.start_conversation` starts one, empty and shown on "my
> devices", in the owner's home, with no device and no person asking.

> **Normative.** The text is written into the entry's conversation by §5's write.

> **Normative.** A text refused, broken, asked about or not done makes no conversation. A claim
> refused after the start, or a write not made, leaves the conversation empty, kept as any empty
> conversation is until the owner deletes it or retention drops it.

> **Normative.** A work's later text into the entry goes into the conversation its first made,
> held by the work from that start for its life, a re-run's pass included, and found by reading
> no store; where that conversation is gone, the text is not written, and no further conversation
> is made for that work.

> **Normative.** No existing conversation is read, chosen or written into for the entry.

`ConversationStore` has no member that starts a conversation and appends a message in one step,
and adding one is a Protocol change (§1:3), so the start comes first. It comes before the claim
because the claim fixes the effect record's place, which no member changes afterwards, and the
place must be the conversation (§6:2). An abandoned start costs one empty conversation on the
owner's devices, and is reached only where a stop is set on the work between its verdict and its
claim, or where the store fails.

A work's own effect records cannot say which of them made the entry's conversation:
`ActivationEffect` carries no field naming the entry, and a call's `RecordedCall` names no effect
record. So the work holds that conversation from the moment it starts it. A re-run is a second
pass of the same activation, on the same state. A work that took another's inputs (ADR-0349
§7:21) is another activation, and starts its own. A process restart ends every work.

### 5. The writes outside the filter

> **Normative.** A text the checks passed, into a hub chat conversation whose thing record names
> the owner (`place_acts.whose_own`, ADR-0427 §3), is written through the unbound conversation
> store, as ADR-0387 §3:1's writes into a work's own places are, where it is the entry's
> conversation or a conversation the work's sight holds.

> **Normative.** Where the record is missing or cannot be read, the bound store writes it, as on
> `main`; nothing else of a work's is written outside the filter.

> **Normative.** Each such write is made with every check of the store's own (ADR-0387 §3:3): a
> write repeated under an effect is that message (ADR-0350 §12:9), and a conversation absent or
> stamped deleted refuses it.

A work can write only into a place it was shown (`AuthorizingStage._message`), and a hub chat
conversation it is shown is its own place, one its bound store gives back, or the entry's. So the
writes this section adds reach the entry's conversation and a conversation the sight holds, into
which the bound store writes as the unbound one does: for that one the outcome is unchanged, save
a conversation whose home cannot be read, which cannot exist on a deployed hub (§10).

### 6. What the work is given

> **Normative.** What the start and the write give back reaches the work only as whether the text
> was written, as ADR-0387 §3:4 and §5:1 have it: no field of the conversation either returns
> reaches a stage, a model or a surface, and the message's position is kept in the work's effect
> record alone.

> **Normative.** The text's episode entry names the entry as where it went, never the
> conversation, and so does every rendering of it to a model; the effect record names the
> conversation, as code's delivery bookkeeping (ADR-0350 §8:11, §12:9; ADR-0387 §3:4), and no reader
> renders an effect record's place where it is an entry's conversation.

> **Normative.** A text not written is answered as a message into a place gone is: the place took
> no message.

`_did_text` would put the conversation's id before the work's later rounds, and before any work
later shown the episode, were `went` the conversation: the work holds no label for it. The readers
of an effect record's place on `main`: `PhasePath.written_in`, which links a window's message to the
activation and round that wrote it, rendering no place; `TaskSchedulerSensor.confirm`, which
confirms an unknown write from its place; and `TaskManager._where_written`, which renders by label
the places a work the Task Scheduler started wrote into. Neither of the last two reaches a work
listed the entry, a task's work keeping a list (§2:3).

### 7. What the written message makes visible, left as built

> **Normative.** The entry's conversation holds the work's message at the work's score, not met
> with its audience (ADR-0412 §6:1). Where that privacy is anyone, a sight whose bounds are not all
> the owner's holds the conversation through that message (ADR-0442 §9:2), so another such work,
> the writing work's later rounds among them, is listed it, finds that message's text by a search
> and may write into it; it holds no message of the owner's until the owner writes there, and every
> message whose privacy names the owner stays withheld. This decision changes nothing of it.

It is `main`'s rule wherever a message of anyone is written into the owner's conversation: an
event's work's on `main`, and an owner's work's in a place set to anyone
(`SqliteConversationStore._conversation_seen`, under production's `SIGHT_MODE` and
`SCORE_SIGHT_MODE`). It is listed so that it is seen, and the coordinator tells the owner of it.

### 8. The order

> **Normative.** PS is one change, one lane and one pull request, the entry and its write together,
> so that no entry is listed whose write cannot be made.

> **Normative.** PS merges after PI-a, so that an event's work is tested on the sight it will meet,
> and after PT-b, whose entry form and listing it adds to, and before the build's deploy.

Between PI-a's merge and PS's an event's work reaches no hub chat conversation of the owner's
(ADR-0445 §13's row 21), and `main` is not deployed in that time (ADR-0417 §9:5). No clause orders
PS and PO-d: §3:1's audience is the owner on either side of PO-d.

### 9. What ends when

| Clause | Ends |
| --- | --- |
| §2 to §7 | Do not end with the build; with a decision that admits a second person's chats, or that rules where such a message lands |
| §8 | When PS merges |
| §11's records | Do not end |

While one person is admitted every chat the hub holds is the owner's (ADR-0425 §2:2). Whose chat the
entry names, whose home its conversation takes and whether a work is listed another person's entry
are left to the decision that admits a second person (§12).

### 10. What changes against `main`

Each row is a case where PS, by this decision, gives a work otherwise than `main` after PI-a and
PT-b, in production composition with one person admitted, marked *newly written*, *unchanged*,
*cannot occur* or *test-only*, with the checks that stand before it. "V" is read on `main` at
`0288cb18a` or in the merged text; "U" is not verified.

| Row | Case | `main` (after PI-a, PT-b) | From PS | Mark | Checks before it | V/U |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | A stranger's work (an unlinked device's message in the owner's hub chat), and the owner's hub chat | Not listed any conversation but its origin and those it holds through a message of anyone; never written elsewhere (ADR-0445 §13's row 20) | Listed the entry; a text into it written into a new conversation of the owner's | Newly written | Place shown; sorted by audience; `check_authority` on its voices; the check of a send against the owner | V by reading |
| 2 | A stranger's work, and its own origin | Written outside the filter | The same | Unchanged | As on `main`, sorted `reply` | V |
| 3 | A stranger's or an event's work, and an owner's conversation it holds through a message of anyone | Listed; written through the bound store | Listed; written outside the filter | Unchanged | As on `main` | V |
| 4 | An informational event's work, from PI-a | Not listed any conversation of the owner's but those it holds through a message of anyone | Listed the entry; a text into it written into a new conversation | Newly written | As row 1; a call short on privacy not done and no request raised (ADR-0444 §9:5) | V by reading; U its production privacy |
| 5 | An informational event's work, on `main` before PI-a | Listed the owner's conversations, its sight the owner's alone | — | Cannot occur: PS merges after PI-a (§8:2) | — | V |
| 6 | A work that is no person's: a kind with no row, a work with no facts, an entity requester's, a work whose requesters hold the owner beside Unknown | Not listed conversations its sight does not hold | Listed the entry; a text into it written into a new conversation | Newly written | As row 4; `to_self` where the owner is among its requesters | V by reading; U which kinds have no row and entity inputs in production |
| 7 | An owner's work in a default, a sensitive or a wider chat | Listed the owner's conversations; written through the bound store | Listed the same; written outside the filter; no entry | Unchanged | As on `main` | V |
| 8 | A task's or an approval's work | Its list alone; written through the bound store, or outside it for an asked place | Its list alone; written outside the filter; no entry (§2:3) | Unchanged | As on `main`, the list | V |
| 9 | The line's chat, from every work | Sent with no conversation store on the path | The same | Unchanged | As on `main` | Read from the code, not run |
| 10 | A second text of one work into the entry, in a later round or its re-run | — | Into the conversation its first made | Newly written | As row 1 | V by reading |
| 11 | A work that took another's inputs, and the entry | — | Its first text makes its own conversation | Newly written | As row 1 | V by reading |
| 12 | The entry's conversation deleted before a later text | — | Not written; told the place took no message; no new conversation | Newly written (a refusal) | As row 1 | V by reading |
| 13 | A stop set between a text's verdict and its claim | — | An empty conversation left on the owner's devices | Newly written (an empty conversation) | As row 1 | V by reading |
| 14 | The hub chat's thing record missing or unreadable | The text into a conversation that is no reply broken | The entry not listed; a text into it broken | Unchanged in outcome | ADR-0427 §3:4 | V |
| 15 | An owner's work, and a conversation whose home cannot be read | Refused through the bound store, which withholds it from every sight | Written outside the filter | Cannot occur on a deployed hub: the build deploys onto a fresh data directory (ADR-0428); test-only before | — | V |
| 16 | A harness whose fake conversation store counts | Every conversation listed and written | The same, and the entry where the bounds call for it | Test-only | — | V |

No row passes a send its checks would stop: every newly written text is the call it was, checked
against the place the write goes into.

**The tests that pin today's refusal**, which PS changes:
`tests/orchestration/test_a_works_own_turn.py`'s
`test_a_message_into_a_place_not_its_own_is_refused_as_one_never_written` keeps its refusal for a
conversation the sight does not hold, which no work is now shown;
`test_the_connections_section_names_its_origin_and_reads_the_rest_by_its_sight` and
`test_a_works_own_places_stay_listed_and_any_other_is_read_by_its_sight` add the entry and keep
every conversation read through the sight; and
`tests/orchestration/test_no_unbound_store.py`'s `OWN_TURN_HOLDERS` admits the chat writer under
§5 beside ADR-0387 §7:4, its assertion that every value is ADR-0387 §7:4 changing with it.

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0293, ADR-0364, ADR-0383, ADR-0387 and ADR-0445 and in a dated header note on each,
> atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; the
> replacements take effect on this ADR's ratification and bind from PS's merge.

| Decision | Clauses | What a reader holding them alone would expect that the hub no longer does |
| --- | --- | --- |
| ADR-0387 | §3:1, §3:2 and §7:4, each in the addition alone | Three kinds of write outside the filter, every message into a place not the work's own written through its bound store, and the chat writer using the unbound store for those alone; from PS a checked text into the entry's conversation, or into an owner's conversation the sight holds, is written outside the filter too (§4, §5) |
| ADR-0383 | §8:2 and §9:1, each in the addition alone | A write naming a conversation its reader does not see answered as one never written, and no holder but those named holding the store unbound; from PS a work's later text into the entry's conversation, which its sight need not hold, is written, by the holder §5 admits (§4:4, §5) |
| ADR-0364 | §3:2's *An entry is a connection with one place, or one place of a many-place connection*, and §3:5, each in the addition alone, for the entry | Every entry one place, and the hub chat shown by its most recent places; from PS a work listed the entry is shown the hub chat by one entry for a place not yet made (§2) |
| ADR-0293 | §2:2, in the addition alone | No conversation created because a message is sent; from PS the hub starts one for a work's text into the entry, as a start of its own before the message (§4:1) |
| ADR-0445 | §3:4 | A hub chat conversation the work's sight does not hold neither listed nor written; from PS such a work is listed the entry and its text written into a new conversation (§2, §4) |

| Clause | How this decision reads or applies it | Where |
| --- | --- | --- |
| ADR-0445 §3:1, §3:2, §4:2, §4:3, §5:1, §5:2, §7:2, §12, §15 | Applied: the entry in §4:2's form, a list's bound, every text checked; §3:4 ends with this decision, which binds from PS's merge, as §12's row ties it | §2, §3 |
| ADR-0387 §3:3, §3:4, §4:3, §5:1, §6:1; ADR-0350 §8:11, §12:9 | Applied, and left standing: §5's writes made as §3's, given back as §3:4's | §5, §6 |
| ADR-0383 §7:4, §7:5, §7:7, §8:4; ADR-0369 §10:6 | Left standing: no store is read to list or find the entry; §7:5 is not reached, the writes not being made through a bound store, as ADR-0387 §7's note reads it | §2:4, §4:4 |
| ADR-0442 §9:2 | Left standing: nothing a sight holds moves; §7 is its effect | §2:1, §7 |
| ADR-0427 §3:2 to §3:4; ADR-0420 §8:2, §8:3; ADR-0424 §3:1; ADR-0418 §4:8; ADR-0444 §2:5, §5:2, §9:5 | Applied: the fixed place a text into the entry is checked against | §3 |
| ADR-0293 §2:1; ADR-0425 §2:2 | Applied: the hub starts the conversation as a start in the medium, the owner's | §4:1 |
| ADR-0412 §6:1 | Applied | §7 |
| ADR-0417 §9:5; ADR-0420 §12:2 as ADR-0442 §3:6 reads it | Applied | §8 |
| ADR-0070 §1, §4; ADR-0082 §1, §2 | Applied: each clause tested; no scope names another decision | this section |

ADR-0387 takes its record because §3:2 alone would have every such text written through the bound
store, and §7:4 the chat writer use the unbound store for §3's writes alone; its unmarked §8,
"Four things go through the unbound conversation store, and nothing else does", stops being true
too. ADR-0383 takes one because §8:2 alone would refuse a work's later text into its entry's
conversation where its message did not make the sight hold it. ADR-0364 takes one because a reader
holding §3:2 or §3:5 would expect no entry for a place not yet made. ADR-0293 takes one because §2:2
alone would have no conversation made for a message: the start is the hub's own, made before the
message, and §2:1 stays true of it. ADR-0445 takes one because §3:4's limbs stop describing the hub,
with its §15's item on the write and its Consequences' *What the owner's ruling still lacks*. Read and left
true: ADR-0387 §4:1, which names a work's own places; ADR-0442 §9:2; ADR-0383 §7:5 and §7:7; ADR-0369
§10:6. No other sentence becomes false (ADR-0082 §1).

### 12. What this decision leaves to others

- **PS's brief**: every name, module and test; how the entry's place is spelled and where the work
  holds its conversation; the words a text not written is answered with.
- **The owner**: where on the page such a message lands in the finished design, and whether it
  should join a conversation the owner is already in; whether a work that is no person's may
  raise a confirmation request (ADR-0441 §6:2 stands until then); and §7's effect.
- **The decision that admits a second person**: another person's chat as a send target, whose
  chat the entry names and whose home its conversation takes.
- [#3918](https://github.com/leonapivato/ai-assistant/issues/3918), a name that tells two places
  of one kind apart, stays open: the entry adds none.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rulings do not name.

### 13. Whose each point is

**The owner's**, as ADR-0445 §16 quotes them and no more: on 2026-12-09, "Yes, checked", choosing
"Yes, checked like any other send (my pick). The chat is offered as a place to send to; its history
stays hidden from that work.", and "Yes, replace it".

**The coordinator's rulings**, given on 2026-12-09:

- In the lane's brief: §5, the unbound write, with the record falling back to the bound store;
  §6:1; §7, as a known effect left as built; §8; and the cases §10 lists.
- Given anew after the lane stopped on the first entry ruling (the Context): the entry opens a new
  conversation and no existing one is read, chosen or written for it, as the coordinator's reading
  of the owner's "The chat is offered as a place to send to; its history stays hidden from that
  work"; the entry listed wherever the hub chat is wired (§2:1, §2:4); the fixed place the checks
  read (§3:1); the conversation made at the write (§4:1, §4:3); one per work (§4:4); §6:2; and the
  records on ADR-0364 and ADR-0445.
- The lane's findings, on which those rulings rest: that the checks read a place when the text is
  authorized and, from PO-d, its settings; that the entry's presence must turn on nothing a store
  holds; that the most recently active conversation can be one a stranger's device writes in; that
  ADR-0364 §3:2 names no entry for a connection as a whole; and that `RecordedDelivery.went` is
  rendered with a conversation's id where no label is held.

**This decision's own:** every wording; the sorting of the rulings into clauses; the "As built"
account; §2:2 (the entry where the hub chat's record reads); §3:2 and §3:3; the start before the
claim (§4:1, its note); the work holding its conversation in its running state rather than finding
it in its effect records, which carry nothing that says which made it (§4:4's note); §5's note;
§9; §10's rows; and the record on ADR-0293.

## Consequences

- An event's work, a stranger's work and any work whose sight does not hold the owner's chats can
  reach the owner in the hub chat, as the owner ruled, in a conversation of its own that the owner's
  devices show and no stranger's device does, without being shown anything of the owner's
  conversations.
- Every such text is the call it was, checked against the place it is written into.
- The owner may find a new conversation for each such work, and an empty one where a work was
  stopped between its verdict and its claim.
- A conversation such a work started with a message of anyone is open to every other such work,
  as `main` already opens one (§7).
- **Revisit** if a second person is admitted, if the owner rules where such a message lands, or if
  a store member comes to start a conversation and write its first message in one step.

## Alternatives considered

- **The entry resolved to the owner's most recently active conversation (for §2 and §4).** The
  first ruling. The checks read a place when the text is authorized, so a conversation chosen at the
  write is one they did not read; listed only where a conversation exists, the entry marks what a
  store withholds; and the most recently active conversation can be one a stranger's device is
  writing in, where no check sees who reads it.
- **Listing the recent conversations by label (for §2).** It shows a count and an order the sight
  withholds.
- **A write-only store handle (for §5).** A Protocol change, needing its own decision first, and it
  collides with the sight by stamps' changes to the same Protocol.
- **A store bound to the owner's act's sight (for §5).** Only the engine's members make that sight
  (ADR-0383 §9:2 as ADR-0385 left it), and it would be a read capability far wider than one start and one append.
- **The line's chat alone (for the ruling).** It narrows the owner's ruling to one chat and reaches
  nothing where the line is not connected.
- **A store member that starts a conversation with its first message (for §4).** A Protocol change;
  §4:3 bounds what the two steps cost.
- **Finding the entry's conversation in the work's effect records (for §4:4).** No field says which
  record made it, and adding one is a `core` change.
