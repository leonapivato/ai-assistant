# 402. A tap is an input from the person who tapped, at the level the tap came by

- Status: Partially superseded by ADR-0403 (§4:1, whole: a request that ends expired starts no work and makes no input) and ADR-0407 (§2:3 and §3:1, in the lowest of levels: a text naming no person lowers no level) and ADR-0408 (§5:1's *an approval's work's place list*, in the addition alone: the text a ticket holds also goes into the place its request records) and ADR-0413 (§2:1, §2:2 and §3:1, in *the level the tap came by*, for an approve: normal) and ADR-0439 (§2:2, in *at that level as its sureness*, for the length of the build: the work's sureness is the lowest sureness of its confirmer's stamps in its trigger's score, never above the tap's)
- Date: 2026-12-01
- Scope: an amending decision of milestone 23 (acceptance #3798, batch #3800), its authority half.
- Authorization: the owner's words, verbatim, on 2026-12-01, walking #3869's second question. The
  owner asked: "Would shouldnt the input from my tap carry my authority?" The coordinator answered
  yes, proposed "Treat the tap as an input from the person who tapped, at the level the tap came
  by", with the ordinary rules doing the rest, and asked: "rule the tap (a tap is an input from the
  person who tapped, at the tap's level). Yes to both?", the other being to ratify ADR-0401. The
  owner: "ok yes to both". That rule is the owner's; everything else is **the coordinator's
  working-out, not an owner ruling** (§10). The coordinator assigned 0402.
- **Contract-surface decision; a decision only.** It changes no type or code; it takes both reviews.
- **Partially supersedes** ADR-0361 (§6:1, §6:4), ADR-0364 (§9:4), ADR-0368 (§2:2, §3's table,
  §4:1, §7's table), ADR-0382 (§3:1, §3:3, §4:3 to §4:5), ADR-0392 (§6:5), ADR-0395 (§3's table,
  §3:3), ADR-0397 (§2:4, §6:6) and ADR-0398 (§5:3), each for a tap's outcome alone (§7).
- Partially superseded: 2026-12-01 by [ADR-0403](0403-an-expired-card-starts-no-work-and-its-card-alone-says-it-expired.md) — §4:1, whole ("An expiry stays as built"): a request that ends expired starts no activation and makes no input, so there is no expiry's input or work to carry a level or an authority (ADR-0403 §2:1). §9's item for the owner, whether an expiry's work should lower later works, is settled by the owner's ruling ADR-0403 records. Every other clause stands. This replacement takes effect on ratification of ADR-0403. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-02 by [ADR-0407](0407-a-works-authority-is-the-set-of-voices-whose-words-it-holds-each-checked-at-its-own-strength-a-fetch-is-an-ordinary-call-and-the-audience-alone-bounds-what-a-work-sees.md) — §2:3 and §3:1, in the lowest of levels: a text naming no person lowers no level (ADR-0407 §5:2). Every other clause stands. This replacement takes effect on ratification of ADR-0407. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-02 by [ADR-0408](0408-a-text-that-needs-a-yes-is-asked-on-a-card-as-any-call-is-its-request-holding-the-place-it-goes-into-and-its-ticket-spent-by-the-texts-own-record.md) — §5:1's *an approval's work's place list (ADR-0361 §6:7, ADR-0364 §9:4's list)*, in the addition alone: the text a ticket holds also goes into the place its request records, checked again as it stands; every other message keeps the list (ADR-0408 §5:3, §5:4). Every other clause stands. This replacement takes effect on ratification of ADR-0408. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-04 by [ADR-0413](0413-a-voice-is-a-speaker-at-a-sureness-always-ask-is-the-same-check-at-confirmed-a-trusted-entitys-voice-is-skipped-and-a-model-may-lower-its-requester.md) — §2:1, §2:2 and §3:1, in *the level the tap came by*, for an approve: the approve is recorded at normal (ADR-0413 §4:5); a deny stands as merged. Every other clause stands. This replacement takes effect on ratification of ADR-0413. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0439](0439-for-the-length-of-the-build-how-stored-requesters-are-found-and-read-by-what-is-built.md) — §2:2, in *at that level as its sureness*, for the length of the build: a tap's outcome's work has its confirmer as its stored requester, and its sureness is derived as the lowest sureness of its confirmer's stamps in its trigger's score, which carries the tapper's voice at the tap's level taken together with the request's (§2:3), so it is never above the tap's level and is below it where the request's level was (ADR-0439 §6:1). §2:2's other limbs and every other clause stand. This replacement takes effect on ratification of ADR-0439. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0368 §3's table gives an approval's outcome no authority, at none; ADR-0361 §6:1 has its input
carry none, as "its kind establishes no author as the user"; ADR-0392 §6:5 keeps it. So its work
starts at none (ADR-0395 §5:1, §5:6), as do its episode and every later work shown it (#3869).
**What is recorded** (`main` at `65820ac1b`): `ApprovalRequest.answer`, an `ApprovalTap`, holds who
tapped and at what level (ADR-0377 §4:1), as `TelegramCards._marked` and `tap_on_approval_panel`
write it and `work_facts.tap_runs_for` reads it. A request ends approved, denied or expired. A bare
section reference, such as §2:1, is to this decision.

## Decision

We will read a tap's outcome as an input from its tapper, at the level the tap came by, and let the
ordinary rules do the rest.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0395 §1:2), changes
> nothing about whose tap answers a card (ADR-0361 §4:8, ADR-0367 §10, ADR-0377 §3), and nothing
> it builds decides before the checking decision's switch (ADR-0395 §1:3, ADR-0397 §7:6).

### 2. The rule

> **Normative.** An approval's outcome a person's tap made, approving or denying (a **tap's
> outcome**), is an input from its **tapper**, the person ADR-0377 §4:1 records, at the level the
> tap came by, each read as ADR-0377 §4:2 to §4:4 read them; a tapper at none counts as an
> unidentified sender does (ADR-0368 §3:4, §9:4).

> **Normative.** Its work carries its tapper's authority, now, at that level as its sureness
> (ADR-0368 §2:2, §2:3), and is for the request's person, as before (ADR-0361 §6:1).

> **Normative.** As its work's input it carries its tapper's say taken together with its
> request's, and the lowest of the tap's level and its request's (ADR-0391 §2:2, ADR-0395 §4:3).

> **Normative.** Its tapper is no sender: its parties stay empty and its trigger records no sender
> (ADR-0361 §6:1, §6:6), so every rule that reads a work's senders or its inputs' parties reads it
> as before, its sight, what it is shown first and what it fetches among them (ADR-0383 §6:5,
> ADR-0394 §2:2, §2:4, §2:5, ADR-0398 §5:3's first limb).

> **Normative.** Its work is checked, shown its tools and keeps its say and level as any work whose
> facts give it authority is (ADR-0395 §5, ADR-0397 §2 to §6).

So an approval of a request a work at weak wrote runs at weak (ADR-0395 §5:1); a further call that
needs a yes asks its tapper on a card (ADR-0391 §3:3); the ticket's call stays checked for its
tapper at the tap's level (ADR-0367 §5:5); its writes, its episode included, carry its say and
level (ADR-0395 §5:6); its message ADR-0382 §2:1 places is a reply checked as every reply is
(ADR-0391 §6:1), not as ADR-0391 §6:4's. A deny is a tap. It does nothing its asking work could
not at its request's level but the call its card showed: from the switch a work carrying none
writes no request (ADR-0361 §2:3, ADR-0368 §7:5), so the tapper (ADR-0377 §3:1) is whose authority
the asking work carried, and one such a work wrote while the check only counted holds its level,
none (ADR-0368 §7's table), where only what anyone holds applies (ADR-0367 §5:2).

### 3. The joined case

> **Normative.** Taken by the work that asked (ADR-0361 §6:4), a tap's outcome counts there as
> §2:3 gives, and lowers that work's sureness and level of context to the tap's level where that
> is lower (ADR-0368 §4:1, ADR-0395 §5:1); it changes no authority that work carries and raises
> no level (ADR-0368 §2:5, §9:2).

So a tap never raises the asking work, whose own level its request's is, and lowers it only where
it came by a less sure link; an offer stays within one person (ADR-0361 §7:1).

### 4. An outcome no person made

> **Normative.** An expiry stays as built: its input carries its request's say and level, and its
> work no authority, at none (ADR-0368 §3's table, ADR-0392 §6:5).

### 5. What stands

> **Normative.** The card, the ticket and what a tap approves, one call (ADR-0361 §4, §5); whose
> tap answers (§1:2); an approval's work's place list (ADR-0361 §6:7, ADR-0364 §9:4's list);
> ADR-0401, for records from before its build; and every other row of ADR-0368's and ADR-0395's
> tables stand.

With several people the tapper is the request's person (ADR-0377 §3:1, ADR-0367 §10:2); where that
is not whose authority the asking work carried (ADR-0367 §5:6), its say still holds the asker's.

### 6. What a person would see

Nothing before the switch. After it, later works recall an answered card as any other history, at
weak where it came from outside content; an expired one still lowers them (§4).

### 7. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0361,
> ADR-0364, ADR-0368, ADR-0382, ADR-0392, ADR-0395, ADR-0397 and ADR-0398 and in a dated header
> note on each, under ADR-0070 and ADR-0082, preserving their ratified bodies. They take effect on
> this ADR's ratification.

| Clause, for a tap's outcome alone | Becomes |
| --- | --- |
| ADR-0361 §6:1, "its kind establishes no author as the user, so it carries no authority"; ADR-0368 §2:2, in the addition alone, and §3's and §7's rows for an approval's outcome | §2:1, §2:2, §2:5 |
| ADR-0361 §6:4, "and no authority"; ADR-0364 §9:4, "Their inputs carry no person's authority" | §2:2; the waiver and the list stand |
| ADR-0368 §4:1's example; ADR-0382 §4:5, "and lowers no level"; ADR-0395 §3:3's last sentence | §3:1 |
| ADR-0382 §3:1 and §3:3; §4:3's "passes the check, for no one, and is not done" and §4:4's "and a text the list allows is not done"; ADR-0392 §6:5's and ADR-0397 §2:4's "an approval's outcome's" | §2:2, §2:5: a text is checked as any work's, the places §4:3 and §4:4 keep off ADR-0382 §2:1 staying off it |
| ADR-0395 §3's row "An approval's outcome, as its own work's input"; ADR-0397 §6:6, "and for ADR-0391 §6:4"; ADR-0398 §5:3's last limb | §2:3, §2:5 |

Read through and standing: ADR-0361 §2:3, §5, §6:2, §6:3, §6:5 to §6:7, §7:1; ADR-0367 §5:5,
§10; ADR-0368 §2:5, §3:2, §7:5, §9:5; ADR-0377 §3:1, §4; ADR-0391 §3:3, §6:1, §6:4; ADR-0395 §5.

### 8. A build note

An outline; the coordinator redraws it. `work_facts.started` and `joined` read the request's answer,
as `started` reads a task, `joined` keeping the work's authority (§3:1); `Engine._admit_approval`
gives the trigger and joined message §2:3's say and level. No `core` type, member or stored format
changes: the answer holds both, and `AuthorityKind.SENDERS` names the tapper, as its docstring says.

### 9. What this decision leaves

- **The owner:** whether an expiry's work, whose episode carries none, should lower later works.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 10. Whose each point is

The owner's, in the words the Authorization quotes: the rule, the ordinary rules doing the rest.
**Everything else is the coordinator's working-out, not an owner ruling.** The evidence (#3869,
counts only): one card approved live at 15:21Z on 2026-12-01 ran at none; on a copy taken at
16:48Z the owner's works then ended at none and the check's count fired 13 times over 18 works,
against 0 over 10 before the tap; live at 17:28Z a plain question ended at none, lowered by it.

## Consequences

An answered card no longer lowers later works recalling it. **Revisit** at a second person.

## Alternatives considered

- **The tapper as a sender for every rule.** Set aside: it widens what it sees (ADR-0394 §2:5).
