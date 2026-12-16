# 420. Every call is checked on the whole score against its kind's audience, a look-up returns only what the present privacy covers, and the owner's commands set places and providers

- Status: Partially superseded by ADR-0422 (§3:9's, §8:1's, §8:8's and §8:12's gate and maker, and §9:1's maker and sureness, in a build of ADR-0422: each command is admitted by its kind's rows, its speaker is `by` and the maker, and a record it writes carries its one voice) and ADR-0423 (§3:6's *and a target it cannot read ... stand as they are*: a `send_text` call whose target or audience its sorting cannot read is a broken call) and ADR-0424 (§8:5, and §8:6's *and a place becomes one only by `set_starting_viewers` naming that group*: a place with no settings record whose audience is not anyone starts as a default chat; §10:1's first limb, and §10:2 for a connection that is no chat: every declaration, and the schedule, the approvals and each account connection, are shown stamped `HUB_STAMP`) and ADR-0429 (§8:7's *and no other member sets it*, for a link `create_person` makes, which that command makes lowered to Unknown; §5's note's *is never gained* and §16's handoff row's *given by no act of this build*, for a person `create_person` makes) and ADR-0442 (§6:9, in *one `person` bound for the owner*, and §6:10, in *read by nothing from PI*, for the `domain` kind and `SightBound.domain`: until the last lane, the owner's sight for `export_domain` alone keeps its one-domain bound) and ADR-0443 (§9:1, in *adds to what it writes one stamp, the command's own*, for the length of the build: a later write to a stored story by a person's command, and the story a split mints, are handed the viewers the command names as their privacy and take no speaker of it, a suggestion a command decides narrows to those viewers and takes no stamp of the command's, and the change and the part an accepted field suggestion writes take the suggestion's score narrowed to those viewers and no stamp of the command's) and ADR-0444 (§4:9, for the length of the build, for the one case where the asking work's whole score covers the line's chat's audience and not the approvals panel's: no request is written and the asking call comes back not done) and ADR-0445 (§10:2, §10:4's first and third limbs, ruling 17, §10's note on it and the Consequence of its strict effect, for a chat that is the owner's own as a send target: offered to every work, and shown where its own stamp would change the start by an entry stamped `HUB_STAMP`; and, for the length of the build, §10:2's *and `HUB_STAMP` where none does*, for a chat whose thing record is missing or cannot be read: it is shown with no stamp of its own) and ADR-0449 (§6:8, in *its present privacy*, for the `covers` bound, and §9:4, in *covers the present privacy*, for the length of the build: the bound, and what a profile part's score must cover to be shown, is the work's starting privacy met with each join's, never a present privacy a shown block has narrowed; and §7:1, in *whose privacy does not cover the cut's privacy*, for the length of the build: no privacy ground for a block rendered from records a bound store returned while its contribution is a conversion of people sets) and ADR-0452 (§6:6, in *no count, no label and no name of a record left out*, from PI-b3's merge for the length of the build in two cases alone: what a held story gives with it, while that outcome holds and ending before any deploy, its member entries, log lines and lineage naming and counting a record left out and giving no text of it; and what a request's and a task's write checks answer, while they are read without the covers bound, an equal request waiting or a pending or chain limit's refusal reflecting a record that bound leaves out) and ADR-0455 (§7:1, for a first-pass block whose people are no one, for the length of the build: the privacy ground is not given for it) and ADR-0456 (§6:6, in *no count, no label and no name of a record left out*, from PI-b3's merge for the length of the build, for a held memory's supports and track record entries alone, while that outcome holds and ending before any deploy: they may name an episode left out, every value the memory computes from them taking it in, giving no text of it) and ADR-0458 (§11:4, in *a third fixed ground*: `holder_ticket` carries the widening tool's own rule on its holders' tickets and is no third ground, the permissions decision's grounds staying two; §11:7, in *and every copy of it an episode holds as a part*, for the length of the build: no episode or part of one is left out for a vouch) and ADR-0457 (§6:6, in *no count, no label and no name of a record left out*, from PI-b3b's merge for the length of the build, for the claim's `ALREADY_DONE` answer alone: where a write's step goes through the writing sight's store and its claim matches an effect that store holds and the work's sight does not, giving nothing else of it)
- Date: 2026-12-06
- Scope: the third contract decision of the one build of ADR-0413, ADR-0414 and ADR-0415, the
  one ADR-0417 and ADR-0418 call "the privacy-in-use decision". It fixes the types, Protocol
  members, stored shapes and order of lanes a build of ADR-0414's privacy in use needs, and
  decides nothing about how the product behaves that ADR-0413 to ADR-0418 have not decided, save
  the rulings §21 credits. It states its status and scope (§1); covering, and an activation's
  privacy (§2); a kind's audience (§3); the check on the way out (§4); a privacy shortfall (§5);
  the way in (§6); the re-run (§7); places, connections and providers (§8); what a person's
  command writes (§9); tools shown (§10); widening and vouching (§11); a rule for the length of
  the build (§12); then where the scenarios went (§13), the deploy order (§14),
  the contract surface (§15), earlier decisions and their handoffs (§16), what building it would
  need (§17), what it leaves (§18), the questions for the owner (§19), whose each point is (§20)
  and the rulings it carries (§21).
- Authorization: the owner's words to the coordinator on 2026-12-06 (UTC), "do the one build, no
  milestone needed, can you ratify when the permissions is done and work overnight": one build of
  ADR-0413, ADR-0414 and the permissions decision, under no milestone. The coordinator assigned
  0420 and ratifies this decision under that instruction and the owner's standing delegation of
  2026-10-21, after an independent read of this text; the owner has not read it and is told what
  it accepted. The owner ruled none of its types, members or shapes: **every rule below that is
  not a quotation of a merged clause or of the owner is this decision's own** (§20), and the
  coordinator's rulings in it are credited as such (§21).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code, and builds, wipes and migrates nothing. It decides `core/types.py` values and one
  function, members of `AssistantEngine`, `PermissionTableStore`, `PlaceSettingsStore` and the
  stores that hold a record a person may widen, the values `KindTable.audience` starts at, and the
  meaning of `Sight` and `SightBound` once a record has no home (§15), so it takes the
  adversarial and the architecture review. Building it is a breaking contract change under golden
  rule 5, landed by later lanes, each a triad change where it touches a Protocol (§17).
- **Supersedes and amends nothing.** It writes no header note on any earlier ADR (§16).
- Partially superseded: 2026-12-06 by [ADR-0422](0422-a-power-is-a-row-in-a-hub-commands-kind-whose-thing-a-command-acts-on-sorts-its-kind-changing-the-tables-is-a-kind-of-its-own-and-deleting-removes-only-ones-own-hold.md) — §3:9's, §8:1's, §8:8's and §8:12's gate and maker, and §9:1's maker and sureness: each of those members is admitted by the rows of its kind read for the one voice, and by no role, save the hub's own machine; `by` and the maker are the command's speaker, so a trust mark is its maker's own; and a record a command writes carries the command's one voice, its speaker at the sureness its device or connection establishes, a command of the hub's own machine keeping the stamp as built until device roles decide (ADR-0422 §2:4, §3:3, §3:11, §6:10). These take effect in a build of ADR-0422, not in the one build (ADR-0422 §1:3). Every other clause stands. This replacement takes effect on ratification of ADR-0422. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-06 by [ADR-0423](0423-three-rules-go-authority-reads-the-activations-score-alone-every-call-falls-into-one-of-its-tools-kinds-and-the-policys-two-refusal-settings-retire.md) — §3:6's *and a target it cannot read ... stand as they are*: ADR-0418 §4:8's last limb goes, and a `send_text` call whose target or audience its sorting cannot read is a broken call, coming back not done before any table is read (ADR-0423 §3:2). The rest of §3:6 and §3:5 stand. ADR-0423 §2 drops ADR-0418 §6:22, which §4:2, §4:12, §4's note, §16's table and a Consequence cite: §4:2 and §4:12 stand as privacy's own clauses, read as ADR-0423 §2 gives. Every other clause stands. This replacement takes effect on ratification of ADR-0423. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-06 by [ADR-0424](0424-every-tool-is-the-hubs-and-shown-in-every-chat-for-now-and-every-place-starts-as-a-default-chat.md) — §10:1's first limb, with its *the stamp being read from the account*, and §10:2 for a connection that is no chat, a chat being a connection a text message may go into: every declaration the running hub makes, and the schedule, the approvals and each account connection, are shown stamped `HUB_STAMP` (ADR-0424 §2:1 to §2:3); with them go §10's note on §10:1 and its note "What a default chat can use before anything is set", ruling 10's first limb and §20's credit of §10:1 to it, and the Consequences that a default chat is shown no account, no schedule and no approvals until set and that a tool acting through a person's account is offered exactly where that account is shown. §8:5: a place with no settings record has as its starting viewers its audience with its carrier together with `group:common-providers`, so it is a default chat wherever its audience is not anyone (ADR-0424 §3:1, §3:4); with it go §8:6's *and a place becomes one only by `set_starting_viewers` naming that group*, §8's note from *§8:5 restates ADR-0372 §2:2* to the end of that paragraph, §16's row on ADR-0372 §2:2, the Consequence that a new hub chat conversation is a sensitive chat until set, and the alternative that every place without a record is a default chat. §14's step 6 keeps only the places the owner names made sensitive and, on a carried data directory, a converted place the owner wants a default chat; its last paragraph's *a place with no record starting at its audience (§8:5)* reads as ADR-0424 §3's note. §19's second, third and fourth questions are answered. §3, §4, §5, §8:4, §8:6's definition, §8:10, §10:4, §10:6 and ruling 17 stand. Every other clause stands. This replacement takes effect on ratification of ADR-0424. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-07 by [ADR-0429](0429-a-person-in-the-owners-life-with-no-access-to-the-hub-has-an-identity-the-owner-makes-one-by-command-and-links-their-address-so-a-send-to-them-names-them.md) — §8:7's last limb, *and no other member sets it*, for a link `AssistantEngine.create_person` makes: that command links a person with no access's address and records on the link a lowering to Unknown in the same step, so the link establishes no speaker, and no command lowers it further or withdraws that lowering (ADR-0429 §3:1, §4:1, §4:2). §5's note, where it says the identity of a person outside the household *is never gained*, and §16's handoff row on ADR-0417 §5's note, where it says that person's identity is *given by no act of this build*: such a person's identity is given by `create_person`, an address a standing link ties to them is a target identified as them, and on the yes the confirmer's stamps on the sent record gain them, as §5:4 and §5:6 have it (ADR-0429 §5:1, §6:1, §6:2). §3:4 to §3:6, §4, §5:4 to §5:6 and the rest of §8:7 stand. Every other clause stands. This replacement takes effect on ratification of ADR-0429. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Amended: 2026-12-07 by [ADR-0430](0430-a-link-the-owners-command-makes-to-a-provider-or-to-a-person-with-no-access-is-recorded-against-the-bars-on-linking-it-crosses.md) — the header's *Supersedes and amends nothing* and §16's first sentence, *This decision supersedes and amends nothing, and writes no header note*, are wrong on one point: §8:8's `AssistantEngine.link_entity` makes a link and adds an account identifier, against ADR-0373 §6:1, which ADR-0430 records as replaced for that member alone (ADR-0430 §2:2). §8:8 stands as merged (ADR-0430 §2:1), every clause of this ADR stands, and no ratified text below is rewritten; this line's `Status` carries the leading `Partially superseded by` token, so under ADR-0082 §2 no qualifier for this amendment is written there. The amendment takes effect on ratification of ADR-0430.
- Partially superseded: 2026-12-08 by [ADR-0442](0442-for-the-length-of-the-build-the-way-in-is-cut-in-three-and-reads-what-adr-0420s-way-in-leaves-open.md) — until the build's last lane alone. §6:9, in *one `person` bound for the owner*, and §6:10, in *read by nothing from PI*, for the `domain` kind and `SightBound.domain`: `export_domain` reads by the owner's `person` bound and the one-domain bound `Sight.of_owners_act` gives for the domain it names, a record seen by that bound where `derived_home` gives its score that domain, and that sight alone reads the `domain` kind; every other owner's act reads by one `person` bound for the owner, and the last lane builds ADR-0417 §7:6 as it removes the kind (ADR-0442 §8:4, §8:5). Every other clause stands, and so does the amendment recorded above. This replacement takes effect on ratification of ADR-0442. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0443](0443-for-the-length-of-the-build-a-persons-command-names-its-viewers-stamps-what-it-mints-and-only-narrows-a-story-or-a-suggestion-it-changes.md) — for the length of the build alone. §9:1, in *adds to what it writes one stamp, the command's own*: `link_story`, `unlink_story`, `merge_stories`, `move_story_members` and `split_story` on the story it splits are later writes to a stored story under ADR-0433 §2:1 and §2:2, handed the viewers the command names as their privacy, narrowing and adding no speaker; the story `split_story` mints takes ADR-0436 §4:1's score, its source's narrowed to those viewers, and none of the command's speakers; a suggestion decided by `accept_person_suggestion`, `dismiss_person_suggestion`, or `set_profile_field` or `pin_memory` accepting it in the same write, narrows to those viewers as ADR-0436 §2:1 and §2:2 have it and takes no stamp of the command's; and the change and the part an accepted field suggestion writes take the suggestion's score narrowed to those viewers and no stamp of the command's, accepting being no review (ADR-0395 §3:6, ADR-0436 §2:1 to §2:3) (ADR-0443 §3:3 to §3:5, §4:1, §4:2, §4:4). The command's own stamp still goes into what a command mints, a profile field's change and part, a pin, a story's note and a header `create_story` mints, and into the pin or mark `unpin_memory` or `remove_style_mark` changes (ADR-0443 §3:1, §3:2). Every other clause stands, and so does the amendment recorded above. This replacement takes effect on ratification of ADR-0443. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — for the length of the build alone. §4:9, for the one case where the asking activation's whole score covers the line's chat's audience and not the approvals panel's: every request written is listed on the panel and no stored field says on which surfaces a request may be shown, so no request is written and the asking call comes back not done, saying that no place can show its card (ADR-0444 §8:3). Every other clause stands, and so does the amendment recorded above. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the way out's swap, its PO-d (ADR-0444 §2:5). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-09 by [ADR-0445](0445-for-the-length-of-the-build-tools-shown-is-cut-in-two-and-reads-what-adr-0420s-tools-shown-leaves-open-and-every-chat-of-the-owners-is-a-place-any-work-may-send-into.md) — §10:2, §10:4's first limb (*shown at the start only where their stamp changes nothing ... any other is not shown and cannot be reached from that activation*) and third limb (*a call that would act through a connection not shown is answered as one through no such connection*), §21's ruling 17, §10's note paragraph on it (*A place is a connection ... checked by §4:8 alone*, save its last three sentences, which stand) and the Consequence *A strict effect: ...*, each for a chat that is the owner's own as a send target: from tools shown's swap every such chat the hub lists to a work is offered to it as a place a text may be sent into, within its list where a work keeps one, a hub chat conversation the work's sight does not hold being neither listed nor written as before (ADR-0445 §3:4); where its own stamp would change the activation as it starts it is shown by an entry hub code writes from nothing private, stamped `HUB_STAMP`; its history, window and what a search finds in it stay bounded by §6 and §10:4; and a text into it is checked as every call is, by the owner's rulings of 2026-12-09 ("Yes, checked"; "Yes, replace it") (ADR-0445 §3 to §5). For the length of the build, §10:2's *and `HUB_STAMP` where none does* does not reach a chat whose thing record is missing or cannot be read: such a chat is shown with no stamp of its own, by that entry where it is the work's own origin, a place on its list or a place where an approval's request was asked, and otherwise not shown (ADR-0445 §7). §10:4 stands for every tool, every connection that is no chat and what a chat holds, and §10:4's last limb stands. Every other clause stands, and so does the amendment recorded above. This replacement takes effect on ratification of ADR-0445 and binds from the merge of tools shown's swap, its PT-b (ADR-0445 §2:3). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-11 by [ADR-0449](0449-for-the-length-of-the-build-the-reads-by-stamps-are-cut-in-three-and-bound-by-a-works-starting-privacy-and-a-default-chat-with-providers-does-not-recall-what-default-chats-wrote.md) — for the length of the build alone. §6:8, in *its present privacy*, for the `covers` bound: `Sight.of_work` takes, for that bound, the work's starting privacy met with each join's as it stands when the sight is made, the privacy the build's floor keeping bounds by, and never a present privacy a shown block has narrowed; the sight is made at the work's start, at each join and at each re-run's start, and the bound is left out once understanding's ask has answered, as §6:8 has it (ADR-0449 §4:1). §9:4, in *covers the present privacy*: a profile part is read through that sight, so it is shown where its score is within the ceiling and covers that privacy. §6:3 stands and is met: a record that covers that privacy covers every present privacy within it. §7:1, in *whose privacy does not cover the cut's privacy*: the privacy ground is not given for a block rendered from records a store bound to the work's sight returned, a story's view, a matter's standing, a task listing, a ticket or a line window's message among them, while that block's contribution is ADR-0438 §2:3's conversion, and ends for a source with ADR-0438 §2:4 (ADR-0449 §4:2); it is given as §7:1 has it for every other block. Every other clause stands. The replacement takes effect on ratification of ADR-0449. The ratified body below is preserved.
- Amended: 2026-12-11 by [ADR-0451](0451-for-the-length-of-the-build-the-way-outs-swap-is-cut-in-two-and-reads-what-adr-0444-leaves-open.md) — §4's note, *`reaches_named_addresses` is kept: ADR-0418's sorting and the email kind's target read the addresses it reads*, does not hold: the sorting reads a place, and the email's target is read by the look-up of a call's audience from `to`, `cc` and `bcc` itself, so once the way out's swap removes `_call_send`, its one reader, nothing reads it, and that change removes it with `RoundToAuthorize.reaching_named` (§12:1; ADR-0451 §7:1). No clause of this decision changes by this note: an amendment under ADR-0070 §1; this line's `Status` carries the leading `Partially superseded by` token, so under ADR-0082 §2 no qualifier for this amendment is written there. It takes effect on ratification of ADR-0451.
- Partially superseded: 2026-12-11 by [ADR-0452](0452-for-the-length-of-the-build-the-sights-outcomes-beyond-the-rows-a-storys-notes-held-by-their-own-stamps-and-a-converted-join.md) — for the length of the build alone, from PI-b3's merge, and only while #4145 is open and no decision has ended the outcome, which must end before any deploy (ADR-0452 §6:3). §6:6, in *no count, no label and no name of a record left out*, for what a held story gives with it alone: a story store bound to a work's sight gives a story it holds its member entries, its log lines (ADR-0442 §9:5) and its header's `merged_into` whole, so a view's member rows and member count, its current summary's pending episodes, its log lines and its lineage, with the label planning mints from it, may name or count an episode, a note or a story that sight leaves out; no text of such a record is given (ADR-0452 §6). Where #4145 is not fixed when PI-b3 is briefed, PI-b3's brief carries that it builds §6:6 for every read save those, and its pull request names that exception (ADR-0452 §6:4). And, from PI-b3's merge for the length of the build, ending when the build no longer scores a request and a task at a people set that names no entity and at the latest at the last lane, what the write checks ADR-0388 §6:2 names answer a person's work whose requester is the owner, read against its bounds by requester and by sender and not its `covers` bound: that an equal request already waits for its answer, since when and that it is on the approvals panel, and a spawn's refusal by the pending or the chain limit, each of which may reflect a request or a task that bound leaves out, as `main`'s answers do (ADR-0452 §4:3, §4:6). What those checks answer once that scoring ends, where an equal waiting record is still one the bound leaves out, is left to a decision before the last lane is briefed. This record reaches nothing else of the clause. This replacement takes effect on ratification of ADR-0452. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Amended: 2026-12-11 by [ADR-0452](0452-for-the-length-of-the-build-the-sights-outcomes-beyond-the-rows-a-storys-notes-held-by-their-own-stamps-and-a-converted-join.md) — unmarked text ADR-0452 §8:1 makes false, for the length of the build. §6's note, *a default chat's activation reads nothing a sensitive chat wrote*, and the Consequence *A look-up, recall and the place's window return only what covers the present privacy: a default chat reads nothing a sensitive chat wrote*: from PI-b3 a default-chat work with providers that takes in a joined input the build converted at a people set, its own approval's yes among them, a work whose own message a fault fixed at no one, and an approve's work and a task's firing whose starting privacy is such a conversion, each read what a sensitive chat wrote, as `main`'s floor of the owner alone already lets them (ADR-0452 §8). No marked clause changes by this note: an amendment under ADR-0070 §1, recorded in this note alone, the status line carrying the leading `Partially superseded by` token (ADR-0082 §1, §2). It takes effect on ratification of ADR-0452.
- Partially superseded: 2026-12-11 by [ADR-0455](0455-for-the-length-of-the-build-the-reads-by-stamps-swap-is-cut-in-three-and-reads-what-adr-0449-leaves-open.md) — for the length of the build alone, until the check of a send against the mark is replaced by `check_privacy` and at the latest the last lane. §7:1, for a first-pass block whose people (`people_of`, as `RunBlocks.shown` meets them) are no one, a block whose reading is missing and another work's entry whose say holds a stranger, adds no one or was not read among them: the privacy ground is not given for it, beside the exception the record above from ADR-0449 makes for a converted block a bound store's records make, so it is not shed and no re-run is owed on it on that ground: such a block alone never makes the work re-run, and where nothing else re-runs it the work's mark keeps it as on `main` (ADR-0455 §6:1, §6:2). Where another ground re-runs the work, a re-run `main` does not run sends a reply or card `main` refuses for a block the re-run was not shown, as §7:3 has it (ADR-0455 row X14). Every other limb of §7:1, and §7:2 and §7:3, stand. This replacement takes effect on ratification of ADR-0455. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-12 by [ADR-0456](0456-for-the-length-of-the-build-what-the-sight-by-stamps-lets-a-work-write-a-storys-notes-in-an-export-and-a-memorys-supports.md) — for the length of the build alone, from PI-b3's merge and for as long as ADR-0456 §3:1 holds, which must have ended before any deploy. §6:6, in *no count, no label and no name of a record left out*, for a held memory's supports and track record entries alone: they may name an episode the work's sight leaves out, and every value the memory computes from its supports and entries, held or not, takes it in, its evidence summary's and track record's counts, its standing, its attestation and its holders among them, which planning's memory tag and recall's item show a model; no text of it is given; a change of PI-b3 building §6:6 while that outcome holds names the exception in its pull request (ADR-0456 §3:4). This replacement takes effect on ratification of ADR-0456. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-12 by [ADR-0458](0458-for-the-length-of-the-build-widening-and-vouching-are-cut-in-seven-and-read-what-adr-0420s-widening-and-vouching-leave-open.md) — §11:4, in *that code finds a third fixed ground, a new `FixedGround` member, `holder_ticket`*: the member `holder_ticket` carries ADR-0415 §7:3's rule, the widening tool's tickets from the holders of the record it widens, found by the widening tool's code alone, no threshold and lowered by no one, and ADR-0415 §7:1's grounds stay two; the rest of §11:4 stands, the call asking whatever its row says and closed by §5:1's one path (ADR-0458 §4:1, §4:2). §11:7, in *and every copy of it an episode holds as a part*, for the length of the build alone: no episode and no part of one is left out for a vouch, every episode being read as it would be with no vouch standing, while the stores give the vouch in the named record's place wherever that record itself is read; whether that meets ADR-0414 §11:2 is put to the owner (ADR-0458 §8:3, §8:6, §10). Every other clause stands, and so do the amendments recorded above. This replacement takes effect on ratification of ADR-0458. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Amended: 2026-12-12 by [ADR-0458](0458-for-the-length-of-the-build-widening-and-vouching-are-cut-in-seven-and-read-what-adr-0420s-widening-and-vouching-leave-open.md) — unmarked text a fact makes false. §11's note, *a third fixed ground ... as each fixed ground does* and *It is no third ground of ADR-0415 §7:1's*, §16's row on *ADR-0418 §6:5, §6:9 and the note after §6*, *A third fixed ground*, and §21's ruling 13, *a third `FixedGround` member*, read with the record above: `holder_ticket` is `FixedGround`'s third member and no third ground, carrying ADR-0415 §7:3's rule. §15's row giving `StoryFirstNote` a `vouched_from`: a story's first note is stored and read as a `StoryNote`, and `StoryFirstNote` takes no such field (ADR-0458 §7:9). No marked clause or ratified text below is rewritten; this line's `Status` carries the leading `Partially superseded by` token, so under ADR-0082 §2 no qualifier for this amendment is written there. The amendment takes effect on ratification of ADR-0458.
- Partially superseded: 2026-12-12 by [ADR-0457](0457-for-the-length-of-the-build-how-the-swap-is-read-the-counts-the-writing-sight-of-an-unminted-work-a-tasks-zone-the-links-stage-and-the-rows-it-owes.md) — for the length of the build alone, from PI-b3b's merge. §6:6, in *no count, no label and no name of a record left out*, for the claim's `ALREADY_DONE` answer alone: where a request's write or a spawn's step is made through the plan store bound to the writing sight (ADR-0452 §4:3) and the effect its claim matches, of an activation in a story this activation is in, as its sight reads them, is one that store holds and the work's sight does not, the claim answers `ALREADY_DONE`, as `main` answers, and nothing else of that effect is given (ADR-0457 §4:7). It is the hub's guard against running an effect twice; the owner, asked whether to keep such safety refusals as a stated exception, answered on 2026-12-15 “Whatever you think”, and the coordinator's pick is to keep it, with the equal request and the pending limit, the answers that question named. It ends as ADR-0452 §4:4 ends §4:3, and at the latest at the last lane. It is no release for any other answer: a spawn's replace and wait leave no trace (ADR-0457 §4:2), and the other records on this clause keep their endings. This record reaches nothing else of the clause. This replacement takes effect on ratification of ADR-0457. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0414 states the privacy rules on one value: every block a model is shown, a **CUB**,
carries a **stamp** of speaker, viewers and sureness; a thing's privacy is whoever is in the
viewers of every hold on it; every call is checked on the privacy of the activation's whole
score against its kind's audience; a shortfall is one more ground on which a call requires
confirmed; a look-up returns only what the activation's present privacy covers; and widening and
vouching are calls. ADR-0415 makes a permission a row in a kind's table beside the kind's
audience. ADR-0417 fixes the stamp, the score, viewers and the stored shapes. ADR-0418 fixes the
authority check, the table store and `FixedGround`, whose `privacy_shortfall` it sets "nowhere
before that decision's lane" (ADR-0418 §6:6). Each leaves named work to this decision (§16's
handoff table).

**What is built today**, read at `main` `d6e099744`. The way out is ADR-0396's send check:
`send_outcome`, `card_outcome`, `inside_the_mark`, `email_audience` and
`reaches_named_addresses` in `orchestration/send_check.py`, deciding since `SEND_CHECK_MODE` is
`SendCheckMode.DECIDE` in `app/composition.py`, read in `orchestration/authorizer.py` by
`_call_send`, `_call_sent`, `_asked_sent`, `_message_sent` and `_card_checked`, whose card
"asking for the mark's yes passes". A place's audience is what its kind declares,
`audience_of` and `kind_audience` in `orchestration/place_acts.py` (the owner for a private
kind, anyone otherwise), and its start level is set by `AssistantEngine.set_start_level`
through `set_level`, "the place's own audience or anyone". The way in reads through `Sight`
and `SightBound` in `core/types.py`, which see a record by its home (`homes_seen`) and, for
the kinds `seen_by_score` names, by its score; the cut and the re-run are `orchestration/cut.py`'s
(`keeping`, `TakenCut.below_on`, `RerunGround`, `ask_answers`), the look-ups
`orchestration/lookups.py`'s (`LookUpScope`) and `orchestration/episode_lookups.py`'s
(`EpisodeLookUpReads`), and recall `orchestration/recall.py`'s (`RecallStage`). What a work is
offered and shown is filtered by authority in `orchestration/could_use.py`
(`capabilities_it_could_use`, `connections_it_could_use`). A call that falls short on authority
comes back refused with "it needs approval: ask for it with request_approval"
(`_ASK_BY_REQUEST` in `orchestration/planning.py`), and the model then asks through the
built `request_approval` call (`REQUEST_APPROVAL` in `orchestration/approvals.py`): two calls
and one card. `core/types.py` holds ADR-0417's `Viewers`, `Stamp`, `Score`,
`scores_together`, `viewers_meet`, `privacy_of`, `holders_of`, `HUB_ENTITY_ID`, `HUB_STAMP` and
`stamp_may_be_stored`, and since the identities lane `COMMON_PROVIDERS_GROUP_ID`; ADR-0417's
requesters value is not yet built, nor anything of ADR-0418.

**Words** are those of ADR-0413 to ADR-0418: a CUB, a stamp, a hold and its holder, viewers, a
score, a thing's privacy, a place's starting viewers and audience, the common providers, a kind,
a row, a requester, a confirmation request, a ticket, `FixedGround`. New here: a viewers value
**covers** another where everyone the other names may see what the first lets see (§2:1); an
activation's **present privacy** is the privacy of its score as it stands (§2:3); a call's
**audience** is §3:8's; a target is **unidentified** where the hub can name no identity for it
(§3:5); a place's **carrier** is the provider entity a service outside the hub that carries the
place is (§8:3); and a **default chat** is §8:6's. A **sensitive chat** is ADR-0414 §6:7's, a
place whose starting viewers lack the common providers. The lanes this decision names are
§12's: **PA** (places and providers), **PI** (the way in), **PO** (the way out), **PT** (tools
shown) and **PW** (widening and vouching); **T**, **R**, **Q** and **M** are ADR-0418's, and
**the format step**, **the identities lane**, **the writes lane** and **the last lane** are
ADR-0417's. A bare section reference, such as §4:2, is to this decision. Examples name the
owner, a second person, a person outside the household, a web search provider and the messaging
line.

## Decision

We will compare, at every call, the privacy of the activation's whole score, taken together with
any stored record the call names, against the call's audience: its kind's stated audience, its
provider and its target's audience looked up; hand a shortfall to the authority check as its
fixed ground, so that one confirmation request raised through the built asking call closes both;
widen the confirmer's own stamps on the record of what was sent, never for a target with no
identity; read every way in by covering, a line chat's own lines from the records of what was
sent, with no look-narrower and no look-for-a-tool step; set
places, carriers, providers and the common providers by the owner's commands; show a tool or a
connection at the start by its stamp alone; build widening and vouching on store members that add
viewers and on the minting members; and land it in five lanes after ADR-0417's and ADR-0418's.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes, migrates and re-labels nothing, and changes no rule
> of ADR-0412 to ADR-0418: where a type here would read a merged clause one way rather than
> another, the clause governs.

> **Normative.** This decision decides nothing of the authority check, rows, requesters or the
> confirmation request's shape, which are ADR-0418's, save the fixed ground §11:4 adds as
> ADR-0418's note after its §6 lets a later decision add one, nothing of the stored shapes
> ADR-0417 fixed save the fields and values §15 adds, and nothing of what a routine job reads,
> which is ADR-0416's.

### 2. Covering, and an activation's privacy

> **Normative.** One `core` function, `viewers_cover`, says whether `outer` covers `inner`:
> where `outer` is anyone, it does; where `inner` is anyone and `outer` is not, it does not;
> otherwise it does exactly where every identifier `inner` names is one `outer` names, so that it
> is `viewers_meet(outer, inner) == inner`.

> **Normative.** A group named in an audience or in a place's starting viewers is resolved to its
> present members by the code that reads it before any covering is read, as ADR-0417 §3:7 has the
> code that fixes a stamp resolve one, and no `core` function resolves a group.

> **Normative.** An activation's **present privacy** is `privacy_of` its score as it stands, the
> score ADR-0414 §2:2 gives it, which the writes lane holds on the activation.

§2:1 is the built `inside_the_mark` (`orchestration/send_check.py`) and the negation of the
built `below` (`orchestration/cut.py`) carried to `Viewers`, one function in place of two. A
stamp's viewers name no group (ADR-0417 §3:7), so a privacy names none and §2:1 is exact on it;
§2:2 makes an audience or starting viewers naming the common providers exact too.

### 3. A kind's audience

> **Normative.** A kind's **stated audience** is `KindTable.audience`, a `Viewers` (ADR-0418
> §10:5), and is the part of its every call's audience that §3:3 and §3:4 do not add.

> **Normative.** Every kind's starting stated audience, `StartingTable.audience`, is no one, the
> audience of a kind that puts nothing in front of anyone (ADR-0414 §6:2), since every part of a
> call of a kind the running hub declares that someone will see is a provider or a target, which
> §3:3 and §3:4 add.

> **Normative.** A call of a kind reached over a connection outside the hub adds its **provider**
> (ADR-0414 §6:12): the entity the identity store links to the connection the tool's code beside
> its declaration names as the service its values travel to, which for `search_web` and
> `read_forecast` is the account connection registered for their account kind and for
> `send_email` the email account it acts through; where no entity is linked to that connection,
> the provider is **unresolved**.

> **Normative.** A call of a kind that sends to a target adds its **target's audience**, the
> tool's code beside its declaration naming which parameter names the target (ADR-0414 §6:13):
> for a place, the place's audience as §8:2 and §8:3 give it; for an address or any other target
> the identity store holds no identity for, unidentified (§3:5).

> **Normative.** An **unidentified** target and an unresolved provider are covered only by a
> privacy of anyone (§4:3), so a call to either is short wherever the activation's privacy is not
> anyone, and a place whose audience cannot be read is an unidentified target.

> **Normative.** ADR-0418 §4:8's sorting of a `send_text` call reads, of its target's audience,
> the persons it names alone: an entity it names, a carrier or a provider, is no one outside the
> household, and ADR-0418 §4:8's other limbs, an audience of anyone and a target it cannot read,
> stand as they are.

> **Normative.** A call adds no provider through a connection the hub carries itself, a hub chat
> conversation, the schedule and the approvals among them, and a `send_text` call adds none by
> §3:3, its place's carrier coming with its target's audience (§8:3).

> **Normative.** A call's **audience** is one `core` record, `CallAudience`, holding its three
> parts apart: its stated audience; its provider, an entity's identifier, none or unresolved; and
> its target's audience, a `Viewers`, none or unidentified.

> **Normative.** A kind's stated audience is written only by whoever acts for the hub (ADR-0415
> §3:7, §6:11), by one member, `AssistantEngine.set_kind_audience`, which calls one member of the
> table store, `PermissionTableStore.set_audience`, with `by` the owner's identity, is gated as
> the row commands are (ADR-0418 §9:4), and refuses first with `unknown_kind` where no
> declaration the running hub makes names the kind.

> **Normative.** `PermissionTableStore.set_audience` records each change with who made it and
> when, keeps every earlier value in the kind's history, and answers a `RowChange` of `changed` or
> `unchanged` or a refusal as ADR-0418 §3:8 has the row members answer, so that a kind's audience
> is recorded as a row is (ADR-0415 §6:14).

§3:2 gives every kind of ADR-0418 §3's table the stated audience no one: the look-ups, the
notes, the tasks, the matter calls, the profile calls, `remember_fact`'s kinds, widening and
vouching put nothing in front of anyone; `send_text`'s kinds add the place they send into (§3:4);
`send_email` adds its email account's provider (§3:3) and its recipients, unidentified (§3:5);
`search_web` and `read_forecast` add their account's provider (§3:3); and `booking_availability`
and `book_stay`, through no connection (`reaches_named_addresses`'s note on `book_stay`) and
reaching "no system outside the deployment" (ADR-0273 §7, the simulated provider), add nothing.
A kind whose effect others notice (ADR-0414 §6:14) would state them; no kind the running hub
declares has one. §3:5 is ruling 3 of §21 read for the check: the built `email_audience` already
reads every address as anyone. §3:6 is ruling 4: today a place's audience names people only, so
it changes no sorting, and it keeps a text into the owner's own chat from a work no person
requested `to_household` once §8:3 adds the line's carrier to that chat's audience, wherever that
chat is shown to the work at all (§10's note). ADR-0418
§3's note leaves the threshold of a search with no cost entered as ADR-0418 §3:15 has it; the
audience changes nothing of that.

### 4. The check on the way out

> **Normative.** From PO, every call a model makes, its nested call where it is a
> `request_approval`'s, is checked on privacy by one function, `check_privacy`, in
> `orchestration/`, of the call's `CallKind`, the call's audience as §3 finds it, the activation's
> score, the scores of the stored records the call names and whether the call runs under a ticket,
> with no store, clock or model of its own.

> **Normative.** The score `check_privacy` reads is `scores_together` of the activation's score
> and the score of each stored record the call names, as its tool's code reads them from its
> parameters and as each stands when the call is checked (ADR-0418 §6:22, §6:23), and the privacy
> it compares is `privacy_of` that score.

> **Normative.** A call is **covered** where the privacy covers its stated audience, its provider
> where it names one, and its target's audience where it is a `Viewers`, each by `viewers_cover`,
> and has no unresolved provider or unidentified target unless the privacy is anyone; it is
> **short** on privacy otherwise.

> **Normative.** The outcome is one `core` record, `PrivacyCheck`: its `kind`; the `privacy` it
> compared; the call's `CallAudience`, whole; and a `PrivacyVerdict`, a closed `core` enum of
> `covered`, `short` and `answered_by_ticket`.

> **Normative.** Where a call is short, its caller hands `FixedGround.PRIVACY_SHORTFALL` to
> `check_authority` (ADR-0418 §6:5), and nothing else sets that ground (ADR-0418 §6:6).

> **Normative.** A call run under a ticket is checked by `check_privacy`, which records
> `answered_by_ticket` where it would be short and hands on no ground, the ticket answering the
> privacy check for every stamp in the call's score (ADR-0414 §10a:3, ADR-0418 §6:9).

> **Normative.** Each call's record keeps its `PrivacyCheck` in a new field,
> `RecordedCall.privacy`, optional and absent by default.

> **Normative.** A round's own message is checked by `check_privacy` as a call of the `send_text`
> kind `reply` into the place it goes into, and where it is short it is not sent and comes back
> to planning as ADR-0412 §5:3 has it, never asked about on a card.

> **Normative.** A card is a send onto each surface it would be shown on (ADR-0414 §6:3): it is
> shown on a surface only where the asking activation's whole score, as §4:2 takes it, covers that
> surface's audience, and where it covers none, no request is written and the asking call comes
> back not done, saying that no place can show its card.

> **Normative.** From PO, no card passes for asking a yes, and `send_outcome`, `card_outcome`,
> `inside_the_mark`, `email_audience`, `counted`, `SendCheckMode`, `SendKind`,
> `SendCheckOutcome` and `SEND_CHECK_COUNTED` in `orchestration/send_check.py`, `SEND_CHECK_MODE`
> in `app/composition.py`, and `_call_send`, `_call_sent`, `_asked_sent`, `_message_sent` and
> `_card_checked` in `orchestration/authorizer.py` are removed, and so is every other reader of
> them: the authorizer's `send_check` property and its construction's `send_check` argument,
> `send_check_mode` and `_covers` in `orchestration/phase_path.py`, the `send_check` argument of
> `mark_recorded` in `orchestration/mark_recording.py` and the engine's call of it in
> `orchestration/engine.py`.

> **Normative.** From PO, whether a work's privacy covers a place it may write into, for ADR-0412
> §4:6's line to planning (`_not_covered` in `orchestration/phase_path.py`) and for the fixed
> "couldn't finish" message, is `viewers_cover` of the work's present privacy and that place's
> audience as §8 gives it, and the fixed message is written into no place it does not cover, as
> §4:8 holds a round's own message (ADR-0414 §6:8).

> **Normative.** A call naming a stored record its activation's sight does not see (§6:7, §6:8) is
> answered as for no such record: none of that record's score is read, and nothing in the answer
> differs from the answer to a label that names nothing; ADR-0418 §6:22 and §4:2 so reach only a
> record the sight sees.

§4:1 and §4:2 are ADR-0414 §6:1, §6:2 and §6:9 with ruling 5 of §21: "the activation's whole
score" taken together with the named records', since a record named and never shown is in no
score the activation holds (ADR-0418 §6's note). A named record lowers the privacy compared for
that call alone; the activation's score does not take it (ADR-0418 §6:22 gives it to the check,
not to the score). §4:6 records what the ticket answered, so that the trace shows a privacy
shortfall closed by a yes and not missed. §4:8 is ADR-0414 §6:8's "as for any call that falls
short" for the message that is no call, and ADR-0412 §5:3, which stands (ADR-0414 §19). §4:9 is
ADR-0414 §6:3 with ADR-0413 §4:8, which stands: a card shows only where its confirmer stands at
normal, and §4:9 adds the privacy condition beside it. The surfaces a card is shown on are the
built ones, the approvals panel and the line's chat (ADR-0361 §2:7); their audiences are §8's.
`reaches_named_addresses` is kept: ADR-0418's sorting and the email kind's target read the
addresses it reads.

### 5. A privacy shortfall

> **Normative.** A call short on privacy, on authority or on both is closed by one path: it is not
> done and the model is told that it needs approval, as a call short on authority is told today,
> and the confirmation request is raised by the built `request_approval` call naming the same
> call, whose nested call is checked as its own kind on both checks (ADR-0415 §2:4); no other
> mechanism raises one.

> **Normative.** The request's addressees are those `check_authority` finds (ADR-0418 §6:8),
> whichever grounds it was short on, and one request carries one card (ADR-0414 §10a:2).

> **Normative.** The card shows the exact call, its content and its target (ADR-0413 §4:1,
> ADR-0414 §10a:2): a place by the name ADR-0408 §4:1 gives it, an unidentified target by
> what the call names it by, and a stored record the call names by its label by that record's
> exact text.

> **Normative.** When a call run under a ticket sends, each record the send's own write mints
> holding what it sent, its `ActivationEffect` and, for a text into a place whose transcript the
> hub keeps, the `TranscriptMessage` it writes there, carries the activation's score taken
> together with the score of every stored record whose content it carries (§4:2, ADR-0414 §5:3),
> with every stamp of that whole whose speaker is the confirmer gaining the call's audience, and no
> other stamp changed (ADR-0414 §10a:4).

> **Normative.** A stored record a call passed on unchanged keeps its stamps when the call runs,
> and nothing it was built from is widened (ADR-0414 §10:10).

> **Normative.** A confirmer's stamp gains, from each part of the call's `CallAudience` that is
> known, its stated audience, a named provider and a target's audience that is a `Viewers`, each
> person and entity it names that `stamp_may_be_stored` admits, or anyone where that known part is
> anyone; and nothing for an unresolved provider or an unidentified target, which is never written
> into a stamp as anyone and which no stamp names.

§5:1 is ruling 2 of §21 and matches the build: `check_authority`'s verdict `asks` (ADR-0418
§6:7) is what the built "needs you" verdict is, and planning tells the model, by `_ASK_BY_REQUEST`,
to ask with `request_approval`. ADR-0414 §6:8's "asks, on a call that sends it, for the yes
§10a names" is that asking call, and ADR-0414 §10a:1's "closed as ADR-0413 §4 closes any call
that requires confirmed" is the same path: two calls and one card, described once. Planning's
part is the built asking call and the check's part §4:5; neither is built twice (#3988's second
point). A text into a hub chat conversation stays unasked as ADR-0408 §3:6 and §3:7 have it
(§8's note on #3918).

§5:4 to §5:6 are rulings 1 and 3 of §21. "The CUB it sent" (ADR-0414 §10a:4, §10:10) is read as
the record of what was sent, and the stored original stays as it was (#3988's first point, its
intended reading). The episode's record of the call is no record of what was sent: it is the
activation's trace, written as ADR-0414 §5:6 has it. The audience gained is the whole audience
the check compared, the carrier and the provider among it, so that after the send the
confirmer's own words are level with where they went. ADR-0417 §10:2 refuses a stamp naming a
person other than the owner, so in this build the identity of a person outside the household,
where none is given (ADR-0415 §1:5), is never gained, and an email's recipients never are (§5:6):
the sent record stays narrower than where it went, as ADR-0414's Consequences have it where
another holder's words went. Gaining the whole audience, not the target alone, is this decision's
own reading of ruling 1's "gains the target": the carrier and the provider saw what was sent as
much as the target did.

§5:4's gain reaches a later activation in the place the text went into only where that place's
window reads the record it reaches. A hub chat conversation's window reads its transcript, so a
confirmed text there is in the window, level with the place. A line chat's window is built today
from episodes read through the work's sight (`_window` in `orchestration/telegram.py`): it finds
the hub's own lines by the activations of the episodes it returns, through their effect records
(`PhasePath.written_in` over `PlanStore.activation_effects`), and takes their words from those
episodes' rounds; an `ActivationEffect` holds a message's place and position and no words. The
episode of an activation that read narrower than the place is not returned there (§6:3), so built
so, the sent text would never be in that place's later window, whatever its `ActivationEffect`
gained. §6:12 reads the hub's own lines from their `ActivationEffect` records instead, each on its
own score, so a text sent on a yes is in a line chat's later window wherever its record, as §5:4
left it, covers that window's work. Another holder's words in it keep it narrower, as above, and
then it is not.

### 6. The way in

> **Normative.** An activation's **ceiling** is what every requester may see (ADR-0414 §8:1): a
> record is within it where its privacy is anyone or names every requester that is a person or an
> entity, and, for an activation with Unknown or the hub among its requesters, only where its
> privacy is anyone, save as ADR-0416 §4 has the hub's own work read.

> **Normative.** An activation's **starting privacy** is the privacy of the stamps of the inputs
> that started it, each fixed when it arrived from its place's starting viewers (ADR-0414 §2:6,
> §8:2), of a task's firing its instruction's score's, and of an approve's work its request's
> (ADR-0414 §5:9).

> **Normative.** Every read that puts a record in front of a model of an activation, recall's
> searches, every look-up, an episode look-up, a story's view, the place's window and what is
> shown without asking (ADR-0410 §2), returns only a record within the ceiling and the work's
> bounds by sender (§6:8) whose privacy covers the activation's present privacy (ADR-0414 §8:3).

> **Normative.** No new look-narrower step and no look-for-a-tool step is built in this build: no
> call a model makes and no field a model returns reads past §6:3, save understanding's ask as
> ADR-0412 §4:3 builds it and §6:5 reads it.

> **Normative.** ADR-0412 §4:3's ask is read with stamps: it answers only in an activation whose
> one requester is a person and whose starting privacy is anyone or names a person other than that
> requester, an entity named counting as no person, and where it answers, the second pass and
> every later stage read within the ceiling and the work's bounds by sender (§6:8), with no bound
> from its present privacy.

> **Normative.** A read leaves out a record §6:3 does not return without a trace in what it shows:
> no count, no label and no name of a record left out (ADR-0414 §10:15, ADR-0383 §8:3).

> **Normative.** `SightBound` sees by stamps: a `person` or an `entity` bound sees a record whose
> privacy is anyone or names that identity, an `anyone` bound one whose privacy is anyone, and a
> new kind, `covers`, holding a `Viewers`, one whose privacy covers it.

> **Normative.** `Sight.of_work` takes a work's requesters, the sender of every input it holds,
> its joined inputs among them, as its inputs record them, its present privacy and whether
> understanding's ask has answered for it, and makes one bound per requester, `anyone` for Unknown
> or the hub; one bound per sender, a `person` or an `entity` bound for a sender identified as that
> person or entity and an `anyone` bound for a sender not identified; and one `covers` bound, which
> alone it leaves out once the ask has answered, so that the second pass and every later stage read
> within the ceiling and the bounds by sender (§6:5); a work's sight sees a record where every
> bound does or the activation made it (ADR-0383 §7:4).

> **Normative.** `Sight.of_owners_act` makes one `person` bound for the owner, so an owner's own
> act sees what the owner may see.

> **Normative.** `SightBound`'s `no_one`, `group` and `domain` kinds, `SightBound.domain`,
> `Sight.homes_seen`, `seen_by_score`, `Sight.sees_by_score`, `SightMode` and `ScoreSightMode`
> are read by nothing from PI, and the last lane removes them.

> **Normative.** Where one message is held twice, as a hub chat message is, in the conversation
> store and as a part of its episode, recall and every look-up of episodes show the episode's
> copy with the score it took as read (ADR-0417 §4:14), and the conversation store's copy is shown
> through the place's window and its older history alone.

> **Normative.** From PI, a line chat's window shows the hub's own lines in it from their records
> of what was sent, each read as a record of its own under §6:3 on its own score, not on its
> episode's: a new member, `PlanStore.place_messages`, returns the newest message effects done
> into one place, as many as the caller names at most, in position order, read through the work's
> sight as the window's every read is (ADR-0383 §7:7); a line's words are a new field,
> `ActivationEffect.text`, optional and absent by default, the words a message is to send, which
> the code that sends it sets on the record it claims; an effect holding no words is not shown; a
> person's messages are shown from the episodes the sight returns, as built; and a line shown from
> its effect is linked to its activation only where the sight returns that activation's episode
> (ADR-0414 §10:15).

§6:1 to §6:3 are ADR-0414 §8:1 to §8:3 in stamps. §6:4 is the owner's "Leave it out", said to
"build 'looking narrower' now, 'Yes, build it', or 'Leave it out'?" on 2026-12-06 (§20). It
declines a new step, and retires nothing built: ADR-0414 §17:1 keeps what it does not name as
merged and built, and ADR-0414 §19 reads ADR-0412 §4 as standing, so understanding's ask (ADR-0412
§4:3) stands, read with stamps. No new step, kind, row or tool is added, and no look narrower at
planning time, after a look-up or after understanding's first run, exists in this build. That
reading of the owner's words is the coordinator's (§21). §6:4's limb on looking for a tool rests
not on those words but on ADR-0415 §9:1, which gives looking for a tool no row until it exists,
and ADR-0414 §15:9, which makes it the same deliberate step: ADR-0414 §15:3's "an activation that
wants one looks for it" is not built in this build.

§6:5 reads ADR-0412 §4:3's "names a person other than that person" of persons: an entity among a
place's starting viewers is no person. The clause was written over people sets, which held no
entity, and ADR-0412 §8a:2 had a provider as no audience; the reading is this decision's own.
What follows, with one person admitted: in the owner's own chats, whose starting viewers are the
owner and entities, the ask never answers, so a default chat reads nothing narrower, and a private
note cannot be read there to be sent on. In a place whose starting viewers are anyone, or that
names another person once one is admitted, the ask answers as built, and the work's second pass and
later stages read whatever its ceiling and its bounds by sender admit. A narrower record is reached
only so: a look-up that returns nothing is followed by no look narrower, and nothing shown says a
narrower record exists (§6:4, §6:6).

§6:8's bounds by sender are ruling 18 of §21, the coordinator's, and keep what ADR-0414 keeps.
ADR-0414 §14's note: a work's sight "keeps its bounds by sender and by a task's requesters, read
from stamps"; ADR-0414 §19's row on ADR-0383 §6:4: "its bounds by sender and by a task's requesters
stand"; and ADR-0383 §6:4 itself: "a person bound for each identified sender, and an anyone bound
where any sender is unidentified", where "the senders are every sender of every input it holds, as
its inputs record them, and never only those whose authority it carries". A work's requesters are
fixed when it starts, "a join adding none" (ADR-0418 §5:4), so the sender of a joined input is no
requester and the ceiling (§6:1) leaves it out: its bound by sender is what keeps the work from
reading past what that sender may see. A sender identified as an entity is bound as an entity
(§6:7), since viewers may name one (ADR-0417 §3:4). The bounds by sender are kept when the ask
answers: ADR-0412 §4:3 lifts only the bound from the work's own privacy, its second pass "put in
front of what the work's sight admits with no bound from its starting privacy", and ADR-0412 §4:2's
limit, "in a work with an unidentified sender, what anyone may see", stands (ADR-0414 §19).

With §6:3 the way in is one-way: a sensitive chat's activation, whose privacy is narrower, reads
what a default chat wrote, which covers it, and reading something wider narrows nothing; a default
chat's activation reads nothing a sensitive chat wrote. So a profile part narrower than a place is
not shown there, save in a work the ask has made narrower, where what that work's sight then admits
is shown as any record is (§9's note).

§6:11 is ADR-0414 §10:5 with ADR-0417 §4:14: a widening widens the one CUB it names, and the
episode's copy is a part of a record built from the message, its score taken as read. Recall
showing that copy is right for two reasons: what recall finds in an episode is what that
activation saw, as it saw it, which is what an episode is for; and a widened message is shown in
the place it was widened for through that place's window and history, which read the conversation
store (`_item` in `orchestration/episode_lookups.py`). No widening tool reaches both copies, so
none has to keep them alike. A person's messages on the line are held only as episode parts, its
window reading them from episodes (`WindowSource.EPISODES`), so they have no copy a widening
reaches (§11:2).

§6:12 is ruling 16 of §21, the coordinator's, made so that ADR-0414 §10a:4, the owner's ruling of
2026-12-06 as ADR-0414 records it, reaches a line chat: the sent text sits level with where it went.
What the tree needed for it, read at `284620c91`: the built window finds the hub's lines only
through the activations of the episodes it returns (`PhasePath.written_in` over
`PlanStore.activation_effects`), so a read of the effects done into one place is a new member; and
an `ActivationEffect` holds a message's place and position and no words, its words being its
round's entry in the episode, so the effect gains them, set on the record a claiming member takes
whole (`PlanStore.claim_activation_effect`, `PlanStore.claim_ticket_message`), so that no member's
arguments change. The field lands in a schema change of the plan store's own, with its upgrade and
ADR-0326 §4:2's test (ADR-0417 §8:9). The hub's lines are then held twice, in the
episode and on the effect, as a hub chat message is held twice under §6:11: recall and the look-ups
of episodes show the episode's copy, and the window the effect's. A line whose effect a work's
sight does not see is left out as §6:6 leaves any record out. An effect holds no words where it was
written before PI, and none such is held on a hub the format step stepped (ADR-0417 §8:3), the plan
store among its dropped stores.

### 7. The re-run

> **Normative.** Beside the voices' ground, `RerunGround.AUDIENCE` is the privacy ground again
> (ADR-0414 §9:2): `TakenCut.below_on` gives it where the first pass was put in front of a block,
> not the work's own input, whose privacy does not cover the cut's privacy and which no link of
> the first pass's understanding names.

> **Normative.** The cut's privacy is the starting privacy met with each join's, and no link
> narrows it (ADR-0412 §3:3).

> **Normative.** A block the privacy ground sheds is not shown to the second pass, its voice and
> its hold together (ADR-0414 §9:1), and the work re-runs once whichever grounds apply.

Every run is bounded by §6:3 and by ADR-0412 §3:2, which stands, so the privacy ground has
nothing to do where the start withheld everything narrower (ADR-0414 §9's note): it reaches only
a block that came to the first pass unbounded. [#3978](https://github.com/leonapivato/ai-assistant/issues/3978)'s
cost, a lower record in a chat's window making every later unrelated request re-run, is cited and
not solved: on the voices' side it stands as built. [#3906](https://github.com/leonapivato/ai-assistant/issues/3906)
is not ended either: an episode's score holds every part's stamps (ADR-0417 §4:13), a re-run's
replaced first pass among them. Under §6:3 its privacy side makes no later work re-run, since an
episode narrower than a place is not returned there at all; its voices' side stays as ADR-0404
left it.

### 8. Places, connections and providers

> **Normative.** A place's starting viewers and its audience are its `PlaceSettings` record's
> (ADR-0417 §6), set by two members, `AssistantEngine.set_starting_viewers`, which replaces
> `AssistantEngine.set_start_level`, and `AssistantEngine.set_place_audience`, the owner's
> commands, gated as `set_start_level` is today, by the device's command role (ADR-0376 §6:2,
> §6:5); no tool sets either.

> **Normative.** A place whose record sets no audience has its kind's declared audience, as
> `audience_of` reads it today: the owner for a private kind and for the hub chat, anyone
> otherwise.

> **Normative.** To a place's audience, set or declared, the hub adds the place's **carrier**, the
> entity the identity store links to the place's connection, where a service outside the hub
> carries the place, as the line's chat is carried; a place the hub carries itself, a hub chat
> conversation and the approvals panel among them, has none; and a place carried from outside to
> whose connection no entity is linked is an unidentified target (§3:5).

> **Normative.** `set_starting_viewers` refuses viewers that do not cover the place's audience
> with its carrier, and `set_place_audience` refuses an audience that, with the carrier, its
> starting viewers do not cover (ADR-0414 §7:2).

> **Normative.** A place with no record has as its starting viewers its audience with its carrier,
> as ADR-0372 §2:2 has a place's start level: it is no default chat until set, and a sensitive
> chat where its audience is not anyone.

> **Normative.** A **default chat** is a place whose starting viewers name
> `group:common-providers` (ADR-0414 §6:7), and a place becomes one only by
> `set_starting_viewers` naming that group.

> **Normative.** A connection's sureness is the level of the link it arrives by, set and undone
> by the built `AssistantEngine.lower_link` and `AssistantEngine.withdraw_lowering` (ADR-0417
> §2's note, §5:5), and no other member sets it.

> **Normative.** A provider's identity is given by three members, each the owner's command gated
> as §8:1's are and recording the owner as its maker, its `by` the owner's identity, a person's
> identifier: `AssistantEngine.create_entity`, which mints an entity by
> `IdentityStore.create_entity`; `AssistantEngine.link_entity`, which ties the account of a
> connection the hub holds to an entity by `IdentityStore.link`, from an act of a new
> `LinkActHow` member, `command`, an owner's command, under which a link stands until a command
> ends it and which no following of the configuration or of a device's admission ends; and
> `AssistantEngine.set_group_members`, which changes a group's members by
> `IdentityStore.set_group_members`.

> **Normative.** The common providers' members are data the owner rules, changed only by
> `set_group_members`, and are, as the owner ruled on 2026-12-06, the web search provider's
> entity, the forecast provider's entity and the entity of the carrier of the owner's own line
> chat, and no other.

> **Normative.** `set_starting_viewers` sets the starting viewers of every connection the hub holds
> that is a place in its listing (`held_places` in `orchestration/place_acts.py`), the schedule,
> the approvals and each account connection among them, as it sets a chat's.

> **Normative.** `set_group_members` and `link_entity` check nothing against §8:4, and a place
> whose audience with its carrier falls outside its starting viewers after either has its starting
> viewers read as the two together, as ADR-0372 §2:2's second sentence reads a place's level.

> **Normative.** A trust mark is made and withdrawn by two members, each the owner's command gated
> as §8:1's are and recording the owner as its maker: `AssistantEngine.mark_trusted`, which records
> the owner's mark on an entity by `IdentityStore.mark_trusted`, and
> `AssistantEngine.withdraw_trust`, which withdraws it by `IdentityStore.withdraw_trust`, each with
> `by` the owner's identity, so that the mark is the owner's own; each refuses, before it calls the
> store, an identifier that is no entity's or is the hub's, and otherwise answers as the store's
> member answers; the wire and the CLI carry both.

§8:1 and §8:8 answer ADR-0417 §5's note ("which acts create an entity or change a group are not
decided here") and §12's ("which acts set a place's starting viewers and audience"). Who may
run any command is [#3801](https://github.com/leonapivato/ai-assistant/issues/3801)'s open
question on device roles; this decision decides nothing of roles, and the owner runs the hub
today (ADR-0415 §6:11). §8:3 is ADR-0414 §6:4 ("a service that carries a place, such as a
messaging carrier, is a provider too, and part of that place's audience") with ADR-0414 §6:5:
the hub is the brain's host and no provider, so a place it carries adds no one. §8:5 restates
ADR-0372 §2:2, which ADR-0414 does not name and so leaves standing: a new hub chat conversation
starts as a sensitive chat, and every search from it asks until it is set (§19). ADR-0417 §8:4's
conversion of place settings gives no place the group, so each place the owner wants a default
chat is made one by §8:6's command at deploy, at the owner's word (§14).

§8:8's `command` is ruling 15 of §21, the coordinator's. Read at `284620c91`, `LinkActHow` holds
`configured` and `device` alone: a `configured` link is ended at each start once no setting names
its account (`_follow_configured` in `memory/identity_store.py`, and the canonical fake's alike),
and a `device` link once its device's admission is revoked (`service/links.py`). A link a command
made from neither would so be ended by the next start, or never stand, and the carrier and every
provider would fall back to unresolved (§3:3, §8:3). `LinkActHow` is closed and added to, never
renamed, so `command` is added; no command of this build ends such a link, `IdentityStore.end_link`
being no person's act (ADR-0366 §3), so it stands. It lands with PA, in the identity store's own
schema change: a file at the earlier version reads correctly as it stands, so its upgrade is empty,
and ADR-0326 §4:2's test is owed (ADR-0326 §4's note), so that no earlier build opens a file
holding a link it cannot read (ADR-0326 §5:3, §5:4).

Every `by` the identity store's members take is a person's identifier, each member refusing any
other as an argument, so a provider command's maker is the owner's identity, as ADR-0376 §6:3 has a
command's. A trust mark is its person's own, `IdentityStore.mark_trusted(entity_id, *, by)`
recording `by`'s mark (ADR-0417 §5:6), so §8:12's commands make and withdraw the owner's own marks,
and ADR-0418 §6:4 reads them: "a person requester trusts the entities they have marked trusted and
not withdrawn". Read at `7093707b0`, no command calls `IdentityStore.mark_trusted`, so without §8:12
a deployed hub could mark no provider trusted. §8:12 is ruling 19 of §21, the coordinator's, and
lands with PA. Who may make these writes beyond the owner stays open with
[#3801](https://github.com/leonapivato/ai-assistant/issues/3801), as every command's does. Which
entities the owner marks trusted at deploy is the owner's (§14, §19).

The owner ruled §8:9's members in two answers of 2026-12-06: "Search and forecast", and then,
asked whether the carrier of their own chat is a common provider too, "Yes, add Telegram". So the
carrier of the owner's own line chat is among the common providers, and a default hub chat
conversation and the owner's line chat as a default chat have the same starting viewers, the
owner and the common providers, and read each other's records. What the owner was told it cost,
before answering: what is said in any default chat is treated as visible to the carrier, which for
the line chat it already is. That the members are these and no other is this decision's reading of
the two answers. A place carried by another carrier adds that carrier beside the common providers
under §8:3; another person's line chat on the same carrier, once another person is admitted, needs
nothing more.

A change of the group's members acts from then on (ADR-0414 §10:9, ADR-0417 §3:7). Adding a common
provider later hides every earlier default-chat record from the default chats: its stamps were
fixed without the new member, so it does not cover a default chat's present privacy (§2:2, §6:3),
while a sensitive chat still reads it. Removing one hides nothing.

[#3918](https://github.com/leonapivato/ai-assistant/issues/3918), a card that cannot tell two
places of one kind apart, is not ended by this design: a card being a send changes where it may
be shown (§4:9), not how it names its place, so a text into a hub chat conversation that needs a
yes stays not asked (ADR-0408 §3:6, §3:7).

### 9. What a person's command writes

> **Normative.** A command that writes a record ADR-0417 §6 gives a score, `set_profile_field`,
> `pin_memory`, `unpin_memory`, `add_story_note`, the story member acts and `remove_style_mark`
> among them, adds to what it writes one stamp, the command's own: its maker, the owner as built
> (ADR-0376 §6:3), at `normal`, the sureness of a command arriving by the wire from a device with
> the command role, with the viewers the command names; the store takes it together with every
> score ADR-0417 §6's row for that record has go into it, a story's records' and its earlier
> writes' among them, as it takes an activation's score.

> **Normative.** Each such member of `AssistantEngine` takes the viewers as a required parameter,
> the act naming its viewers, and the wire and the CLI carry it from the person; no default is
> ruled, and none is filled in by code.

> **Normative.** A place's setting, a row and a kind's audience are values, carry no stamp
> (ADR-0417 §6) and take no viewers.

> **Normative.** Each part of a profile (ADR-0419 §2:1) is read as a record under §6:3 on its own
> score: a model is shown the fields whose part's score is within the ceiling and covers the
> present privacy, and the others are left out as §6:6 leaves a record out.

> **Normative.** A part of a profile is shown at the start only where its stamps would change
> nothing about the activation as it starts, by §10:4's test, so a part holding Unknown is left
> out of an activation that does not already hold Unknown and comes in only by a read a model
> makes.

> **Normative.** ADR-0414 §14:4's "the profile's own stamp" is read as each part's.

§9:1 and §9:2 are this decision's readings beside ADR-0414 §2:6, under which a stamp's viewers
come "from the place or the store the CUB arrived in": a command arrives in no place, so the act
names its viewers; and its sureness is `normal` whatever the level of the link of the device it
came from, the device's command role being the command's one gate (ADR-0376 §6:2).

§9:4 to §9:6 answer ADR-0419 §3:1, which leaves to this decision "which fields of a profile a
place or an activation is shown where a part's score is narrower than the place's starting
viewers or holds Unknown, how a part is left out, or how ADR-0414 §14:4's 'the profile's own
stamp' is read against the parts"; they are the coordinator's rulings, written as this decision's
own (§21). A part narrower than the place is not shown there, save in a work understanding's ask
has made narrower, where what that work's sight then admits is shown as any record is (§6:5).
§9:5 has a cost: a field set by a confirmed call after a web page carries the page's Unknown stamp
(ADR-0414 §5:2, ADR-0419's second example), so it stays out of every ordinary activation; setting
the same value again logs nothing (ADR-0338 §3:3), so it cures nothing, and a profile vouch is
parked (§11's note). A pin made by command puts a memory in front of the models only where that
memory's own privacy covers the place (§6:3). The default viewers of a command's write are the
owner's to give (§19's first question).

### 10. Tools shown

> **Normative.** A declaration whose tool acts through one person's account, the account
> connection §3:3 has its code name whose thing record names that person (ADR-0381 §3:2), is shown
> as a CUB stamped with that person, that account connection's starting viewers and `normal`
> (ADR-0414 §15:2, ADR-0415 §6:10); every other declaration the running hub makes is the hub's
> text and is shown stamped `HUB_STAMP`; and `ToolDefinition` gains no stamp field, the stamp being
> read from the account.

> **Normative.** A connection a model is shown in its Connections section is a CUB stamped with
> the person its thing record names (ADR-0381 §3:2), the connection's starting viewers and
> `normal`, where a record names a person, and `HUB_STAMP` where none does (ADR-0414 §15:1,
> §15:2).

> **Normative.** The system prompt, the time and every block hub code writes from nothing private
> carry `HUB_STAMP`, and a block hub code builds from stored records carries those records'
> stamps with it (ADR-0414 §3:6).

> **Normative.** A tool and a connection are shown at the start only where their stamp changes
> nothing about the activation as it starts (ADR-0414 §15:3, §15:7, §15:8): its viewers cover the
> starting privacy, and its voice is skipped or its speaker is held in the start at a lowest
> sureness no higher than the stamp's own (ADR-0414 §15:8); any other is not
> shown and cannot be reached from that activation: a tool not shown is not offered, a call naming
> it is answered as a call naming no tool is, a call that would act through a connection not shown
> is answered as one through no such connection, and `search_connections` returns only what §10:4
> would show.

> **Normative.** From PT, nothing filters what a work is offered or shown by authority:
> `capabilities_it_could_use`, `connections_it_could_use`, `records_it_needs` and
> `LookUpScope.shows` read no row and no line, and a work is offered every declaration the hub
> offers save as ADR-0416 §6 has it, subject to §10:4 alone (ADR-0414 §15:6, ADR-0418 §6:21).

> **Normative.** Every stamp a shown tool or connection carries is in the activation's score from
> the start, whether the tool is used or not (ADR-0414 §15:4).

§10:1 is the coordinator's ruling, written as this decision's own (§21): a tool acting through a
person's account is offered exactly where its account is shown. ADR-0414 §15:3's "an activation
that wants one looks for it" is not built in this build (ADR-0415 §9:1, §6:4).

What a default chat can use before anything is set. ADR-0381 §4:1 writes, at every start, a
thing record naming the owner for every connection the hub holds, so §10:2's "where none does"
names no connection in this build: every connection entry carries the owner's stamp with its
starting viewers. A connection with no settings record starts at its audience (§8:5), the owner
alone for the schedule, the approvals and every account. So in a default chat, before §14's step
sets them, no account, no schedule and no approvals connection is shown: `search_web`,
`read_forecast` and `send_email` are not offered, and no call can reach the schedule or the
approvals through them, so a task cannot be set and no confirmation can be asked there; what is
left is every tool that acts through no account, a reply into the place, and the places whose
starting viewers cover it. In a sensitive chat at the owner alone all of them are shown. A tool
shown may still fall short when called (ADR-0414 §15:6).

A place is a connection, reached as a tool (ADR-0414 §15:1), so as a send target it is gated by
§10:2 and §10:4 as any connection is: a place whose starting viewers do not cover the activation's
starting privacy is not shown there, and a `send_text` into it is answered as one through no such
connection. So from a wider place a model cannot send into a narrower one: not into the owner's own
chat from a shared chat, and not into one member's chat from a shared chat. This is ruling 17 of
§21, the coordinator's, and a strict effect of this build (Consequences). It decides what a model
is shown, not the check of a send: a `send_text` into a place that is shown is still checked
against that place's audience (§4:3), as ADR-0412 §5:1 and §6:3 have it. Nor does it decide where a
card is shown: a card is shown on a surface by §4:9's test, the asking activation's whole score
against that surface's audience, and never by §10:4, so a card may be shown in a place the asking
activation could not send into; the asking call itself reaches the approvals only where §10:4
shows them, as above. A round's own message is no call a model addresses to a connection, and is
checked by §4:8 alone.

### 11. Widening and vouching

> **Normative.** Widening and vouching are each one tool declaring one kind, `any`, whose starting
> rows ADR-0418 §3's table gives (ADR-0415 §5:10), and whose stated audience is no one (§3:2).

> **Normative.** The widening tool and the vouching tool each name one stored record that is a CUB
> of its own and that the caller's activation's sight sees, by its label, of three types: a
> `TranscriptMessage`, a `StoryNote` or `StoryFirstNote`, and a `ScheduledTask`'s instruction;
> neither names a `ProfileChange`, an episode or a part of one.

> **Normative.** Each store holding a type §11:2 names gains one member, `add_viewers`, of a
> record's identifier, a set of speakers, the viewers to add and `by`, which adds those viewers to
> every stamp of that record whose speaker is in the set, in one atomic step, changes no other
> stamp and no record built from it (ADR-0414 §10:5, ADR-0417 §4:14), and answers that it changed
> the record, that the record already held those viewers, or that it refused: no such record, or
> a set naming none of its holders.

> **Normative.** The widening tool's code finds the holders of the record whose stamp lacks the new
> viewers and widens on a ticket from each (ADR-0414 §10:3), the caller's own yes taken from its
> confirmation request where the caller is one (ADR-0414 §10:2); wherever the widening needs a
> ticket of a holder and the call holds none, that code finds a third fixed ground, a new
> `FixedGround` member, `holder_ticket`, and its caller hands it to `check_authority`, so that the
> call asks whatever its row says and is closed by the one path of §5:1, the request's addressees
> being those ADR-0418 §6:8 finds; and where a person whose ticket the widening needs is not among
> those addressees, or, under a ticket, is not its confirmer, the call is not done, saying another
> holder would be asked (ADR-0414 §10:12).

> **Normative.** The **voucher** is the vouching call's confirmer where it runs under a ticket, and
> otherwise its activation's one requester that is a person; a vouching call that names no one
> voucher so, or that names a record the voucher may not see (ADR-0414 §11:1), is not done,
> saying why.

> **Normative.** A vouch writes one new record of the named record's type, carrying the named
> record's score converted as ADR-0414 §11:3 has it and a new field, `vouched_from`, naming the
> named record, which stays as it was (ADR-0414 §11:2, §11:6): for a story note or a story's first
> note, a `StoryNote` by `StoryStore.append_note` in the same story; for a task, by a new member,
> `PlanStore.vouch_task`, which in one atomic step mints a task with the named task's text,
> schedule and rule, the voucher alone as its requesters, and ends the named task's falling due,
> its text and stamps unchanged, and refuses a task that no longer falls due or that a vouch has
> already replaced; and for a hub chat message, by a new member,
> `ConversationStore.vouch_message`, which keeps the new record beside the original in its
> conversation, never as a new message of the place, and refuses a message the conversation does
> not hold.

> **Normative.** A read for an activation one of whose requesters wrote a vouch leaves out the
> record that vouch's `vouched_from` names and every copy of it an episode holds as a part, and
> shows the vouch's record wherever that read would have shown the named record (ADR-0414
> §11:2).

> **Normative.** The log of a vouch is the audit trail's record of the vouching call (ADR-0414
> §11:5), and the new record names no other speaker.

> **Normative.** No ground of vouching's own and no rule beside its row makes a vouch ask, and
> `holder_ticket` is never found for a vouching call, being found by the widening tool's code
> alone: vouching's row starts at `confirmed` and stays its speaker's to change (ADR-0415 §5:10,
> §6:2), while `privacy_shortfall` and `deliberate_repeat` reach a vouching call as they reach any
> call (§4:5, ADR-0418 §6:5, §6:6).

With one person admitted, every ticket the widening tool needs is the owner's: their own holds,
an Unknown hold, which any one who may see the record widens (ADR-0414 §10:4), a hold of the
hub's narrower than anyone, held as an Unknown hold is (ADR-0414 §3:8), and the hold of an entity
the owner holds (ADR-0414 §3:4). So a widening is one card to the owner, and nothing waits on
asking someone else; a holder other than the owner arises only once another person is admitted. A
person is asked once whatever stamps they hold (ADR-0414 §10:3), and ADR-0415 §7:3 stands: a
holder is asked whatever the widening row says. A widening changes the stored record it names and
nothing built from it: not an episode's copy of a message (§6:11), not a reply built from it
(ADR-0414 §10:5). On a vouch's card the owner said, on 2026-12-06: "For the vouch, in practice yes,
but no need to set that constraint at the momment i think"; §11:9 is the coordinator's reading,
that no constraint is set and the merged rows stand.

§11:4's `holder_ticket` is ruling 13 of §21, the coordinator's. Without it a widening whose row is
lowered has no route to its holders' tickets: its call passes `check_authority` with no addressees
(ADR-0418 §6:7, §6:11), and a confirmation request takes its addressees from the asking call's as
ADR-0418 §6:8 found them (ADR-0418 §7:1), so no request could be raised. ADR-0415 §7:3 is the
merged rule it serves: "The widening tool's tickets from the holders of the block it widens
(ADR-0414 §10:3) are that tool's own rule and no threshold: a speaker who lowers their own widening
row is still asked, as a holder, wherever the widening needs a ticket of theirs." ADR-0418's note
after its §6 leaves the room for it: "`FixedGround` is a closed enum added to and never renamed, so
a later decision may add a ground on which a call asks whatever its row says without changing
`AuthorityCheck`'s shape." `holder_ticket` makes a widening's call require `confirmed` of every
voice it checks, as each fixed ground does (ADR-0418 §6:5), and a ticket answers it as it answers
the other two (ADR-0418 §6:9). It is no third ground of ADR-0415 §7:1's: those two reach any call,
while `holder_ticket` is §7:3's rule of the widening tool's own, which ADR-0415 §7:3 sets beside
them, and is found for no other tool's call. It is no ground for vouching either (§11:9). With the
row lowered, then, a widening takes the same one card to the owner as with it at `confirmed`, and
where `read_row` gives its requester no row it is not done, no one to ask (ADR-0418 §6:7, §6:8).

A vouched task's requesters are the voucher alone because every stamp of its instruction is then
the voucher's (ADR-0414 §11:3), and ADR-0418 §6:2 refuses a score that holds no stamp of a
requester; it is ADR-0413 §5:6's task a confirmed call set, with its confirmer as its requester,
read for a vouch. A task an entity's or another person's work set and the owner vouches for so
becomes the owner's task, and each later firing is the owner's work, the owner its one requester.

A profile change can be neither widened nor vouched for in this build. A profile's part takes its
score from its field's latest change "as that change was logged (ADR-0417 §4:14)" (ADR-0419
§2:2), so widening the change would leave the part, which is what a model is shown, as it was;
and ADR-0338 §3:3 logs no change where a field is set to the value it already holds, so the
profile store's minting member writes no new change for a vouch, and an equal-valued change would
break the change's own rule that its old and new values differ. The cost: a field set narrow
stays narrow, and a field set after outside text stays lowered, until it is set to a different
value. Both are left to a later decision (§18). A vouch for a hub chat message leaves the
episode's copy as it was (§6:11); §11:7 shows the vouch's record in the original's stead and
keeps that copy from being shown to the voucher's later work. Which entity's holds "the owner
holds" (ADR-0414 §3:4) is read from the identity store's record of who made the entity (§8:8),
by PW.

A message that arrived by a line is stored only as a part of its episode, the line's window being
read from episodes (§6:11), so it can be neither widened nor vouched for in this build: §11:2
names no episode part. It is a real cost, since the owner's main chat is a line chat: a line
message of another person's cannot be made the owner's, and a line message cannot be let to more
viewers. Joining a line chat "with history" (ADR-0414 §7:3) has nothing to widen: the place's
earlier messages are episode parts. A later decision would have to settle the type of the record
a vouch for such a message writes, and whether a widening may reach an episode's part whose
message has no other stored record (§18).

### 12. For the length of the build

> **Normative.** No mode constant is added for this decision, and each lane swaps the mechanism it
> replaces whole, leaving no reader of it.

> **Normative.** The lanes land in this order, each after every lane named before it in its own
> limb: PA after ADR-0417's format step and identities lane, `viewers_cover` landing with it; PI
> after PA, ADR-0418's Q and ADR-0417's writes lane; PO after PI and ADR-0418's T and R; PT after
> PI; PW after PO; and the last lane after every one of them.

> **Normative.** `KindTable.audience` and `StartingTable.audience` land with PO, in a schema change
> of the table store's own that writes every held kind's stated audience as §3:2 gives it, with its
> upgrade and ADR-0326 §4:2's test (ADR-0418 §10:5, ADR-0417 §8:9).

> **Normative.** `main` is not deployed to a person's hub between R's merge and PO's, and a scratch
> hub used for QA in that window treats every call to a provider and every send as unguarded on
> privacy.

> **Normative.** Each lane of this decision bumps `PROTOCOL_VERSION` exactly where ADR-0124 §9:2
> requires it, in that lane's change.

§12:4 is the window the brief for this decision named: from R the policy's disclosure floor fires
on no request (ADR-0418 §6:19), and until PO no call is checked against a kind's audience, so a
hub has neither; the built send check still runs for messages, emails and cards until PO removes
it, and no provider was ever in its audience (ADR-0412 §8a:2, as built). ADR-0417 §9:5 already
holds `main` undeployed from the format step; §12:4 starts the hold at R where R merges first, as
ADR-0418 §10:4 lets it.

### 13. The scenarios

This decision carries no acceptance contract. The scenario tests, the made-up household they run in
and the test-only way they admit a person other than the owner are
[#4016](https://github.com/leonapivato/ai-assistant/issues/4016)'s, and each of its tests names the
clause it rests on. The scenario rows derived while this decision was written, with the fixture they
assumed, are kept, non-normative, in
[a comment on its pull request](https://github.com/leonapivato/ai-assistant/pull/4009#issuecomment-7464403415).
That the rows leave this decision is ruling 20 of §21, the coordinator's. Every decision a row carried is
stated where the row cited it: the flows' path to a narrower record, a look-up and then a look
narrower, is not built, and a narrower record is reached only where understanding asks on its first
run (§6:4, §6:5, §6's note); a message that arrived by a line is neither widened nor vouched for
(§11:2, §11's note); a vouched task fires as its voucher's (§11:6, §11's note); a widening whose row
is lowered still takes its holders' tickets (§11:4, §11's note); and a place a model is not shown is
not sent into (§10's note).

### 14. The deploy order

What a deploy of this build owes, decided by no lane and run at the owner's word; the build
itself runs none of it. Steps 1 to 3 are done with the hub stopped, step 4 is its first start on
the new build, and steps 5 to 7 are commands run on the started hub, in that order.

1. The owner's go-ahead for the deploy, their ruling on a fresh data directory or the carried
   one with ADR-0417 §8:3's seven stores emptied (#3998 covers the drop alone), and the backup
   and rehearsal every deploy takes; undo is ADR-0326 §5:4's.
2. Costs entered for search and forecast, since a kind's starting table reads its tool's cost
   when it is first written (ADR-0418 §3:15).
3. Any prompt override file named for the observer (`observer_*.txt`) or for the matters pass
   (`matters_pass.txt`) in the data directory moved aside at the owner's word, since an override
   naming no prompt makes the hub refuse to start (ADR-0334 §5:1) and the observer and the matters
   pass are removed under ADR-0416 §5:1; they are the owner's prompt text.
4. The first start.
5. The entities and their links, then the group's members: an entity for each provider the hub's
   kinds reach and for the line's carrier, by `create_entity`, each linked to its connection by
   `link_entity` (§8:8); then three of them made the common providers' members by
   `set_group_members`, the web search provider's, the forecast provider's and that of the
   carrier of the owner's own line chat (§8:9); then the trust marks the owner names on them, by
   `mark_trusted` (§8:12, §19).
6. The places and the connections: each place the owner names made a default chat by
   `set_starting_viewers` naming the common providers (§8:6), and the starting viewers of each
   connection the owner names set the same way, the search, forecast and email accounts, the
   schedule and the approvals among them (§8:10, §10's note, §19).
7. The profile name, set again, the format step having emptied the person model, with the viewers
   the owner names (§9).

Nothing in the build keeps a record from being written between steps 4 and 6. From the first
start the line's reader takes every message the configured account sends the bot, those sent while
the hub was stopped among them, since Telegram hands back every update no poll has confirmed
(ADR-0323 §5:6); and the hub chat takes every message an admitted device sends. What keeps a line
from writing a record before the entities, the group and the places are set is the deploy's own
discipline alone: the owner stops sending, on the line and in the hub chat, before step 1; the
hub is stopped in step 1 only once every message sent before it has been taken in, the last of
them answered, since an update a poll was interrupted before taking comes back at step 4
(ADR-0323 §5:6); and the owner sends nothing from then until step 6 is done. Nothing else writes one meanwhile: the format step left no task to fire
(ADR-0417 §8:3), and no routine job that reads content runs (ADR-0416). A record written before
step 6 is done is stamped without the common providers, a place with no record starting at its
audience (§8:5), and stays narrower than every later default chat (ADR-0417 §3:7, §6:3), so it is
never read there.

### 15. The contract surface

Every symbol is read on `main` at `d6e099744`, with ADR-0419 merged, and the identity store's
members, `IdentityStore.create_entity`, `link`, `set_group_members` and
`mark_trusted(entity_id, *, by)`, `LinkActHow`, `COMMON_PROVIDERS_GROUP_ID`
(`group:common-providers`), `ActivationEffect`, `PlanStore.activation_effects` and
`PROTOCOL_VERSION`, 158, at `284620c91`, after the identities lane merged, and
`IdentityStore.withdraw_trust(entity_id, *, by)`, with no member of `AssistantEngine` calling it or
`mark_trusted`, at `7093707b0`. ADR-0417's and
ADR-0418's names are used as they give them, `FixedGround` among them, under whatever name their
lanes give a value they leave unnamed.

| `core` file | Symbol | Added, changed or retired | Replaces | By | Lane |
| --- | --- | --- | --- | --- | --- |
| `types.py` | `viewers_cover` | Added | `inside_the_mark` (`orchestration/send_check.py`), `below` (`orchestration/cut.py`) | §2:1 | PA |
| `types.py` | `PrivacyCheck`, `PrivacyVerdict` | Added | `SendCheckOutcome`, `SendKind` | §4:4 | PO |
| `types.py` | `RecordedCall.privacy` | Added, optional, absent by default, in the episode store's own schema change | — | §4:7 | PO |
| `types.py` | `KindTable.audience`, `StartingTable.audience` | Added, at no one for every kind | A place's declared audience, for a kind | §3:1, §3:2, §12:3 | PO |
| `protocols.py` | `PermissionTableStore.set_audience` | Added | — | §3:10 | PO |
| `protocols.py` | `AssistantEngine.set_kind_audience` | Added | — | §3:9 | PO |
| `types.py` | `SightBound`, `SightBoundKind` | Changed: `entity` and `covers` added, sight by stamps | Sight by home | §6:7 | PI |
| `types.py` | `Sight.of_work`, `Sight.of_owners_act` | Changed: requesters, the senders of every input and present privacy | `WorkFor`, a domain | §6:8, §6:9 | PI |
| `types.py` | `ActivationEffect.text` | Added, optional, absent by default, in the plan store's own schema change | A line's words read from its episode's round | §6:12 | PI |
| `protocols.py` | `PlanStore.place_messages` | Added | A line's effects found by the activations of the episodes the window returns | §6:12 | PI |
| `types.py` | `SightBoundKind`'s `no_one`, `group`, `domain`; `SightBound.domain`; `Sight.homes_seen`, `Sight.sees_by_score`, `seen_by_score`; `SightMode`, `ScoreSightMode` | Read by nothing from PI; retired by the last lane | — | §6:10 | Last lane |
| `protocols.py` | `PlaceSettingsStore.set_start_level`, `AssistantEngine.set_start_level` | Changed: `set_starting_viewers` | Their `PeopleSet` | §8:1 | PA |
| `protocols.py` | `PlaceSettingsStore.set_audience`, `AssistantEngine.set_place_audience` | Added | A place's audience declared by its kind alone | §8:1, §8:4 | PA |
| `types.py` | `PlaceView` | Changed: starting viewers and audience as `Viewers`, the carrier named | `start_level`, `audience` as `PeopleSet` | §8:2, §8:3 | PA |
| `protocols.py` | `AssistantEngine.create_entity`, `link_entity`, `set_group_members` | Added | — | §8:8 | PA |
| `protocols.py` | `AssistantEngine.mark_trusted`, `AssistantEngine.withdraw_trust` | Added | — | §8:12 | PA |
| `types.py` | `LinkActHow` | Changed: `command` added, in the identity store's own schema change | — | §8:8 | PA |
| `protocols.py` | `AssistantEngine.set_profile_field`, `pin_memory`, `unpin_memory`, `add_story_note`, `create_story`, `link_story`, `unlink_story`, `merge_stories`, `split_story`, `move_story_members`, `remove_style_mark` | Changed: take the viewers the act names | `panel_score`, `PANEL_SAID` | §9:1, §9:2 | PA |
| `protocols.py` | `ConversationStore.add_viewers`, `StoryStore.add_viewers`, `PlanStore.add_viewers` | Added | — | §11:3 | PW |
| `types.py` | `TranscriptMessage`, `StoryNote`, `StoryFirstNote`, `ScheduledTask`: `vouched_from` | Added, optional, absent by default, in the conversation, story and plan stores' own schema changes | — | §11:6 | PW |
| `protocols.py` | `PlanStore.vouch_task`, `ConversationStore.vouch_message`; `StoryStore.append_note` | Added; changed: takes `vouched_from` | — | §11:6 | PW |
| `types.py` | `FixedGround` | Changed: `holder_ticket` added, found by the widening tool's code alone, in the episode store's own schema change | — | §11:4 | PW |
| `types.py` | `ToolDefinition` | Unchanged: no stamp field | — | §10:1 | — |

`check_privacy` (§4:1) is `orchestration/`'s and no `core` symbol, as `check_authority` is. The
built pieces outside `core` that each lane replaces: PO removes §4:10's list; PI changes
`keeping`, `ask_answers`, `TakenCut.below_on` and `RerunGround`'s documentation in
`orchestration/cut.py`, `LookUpScope` in `orchestration/lookups.py`, `EpisodeLookUpReads`, and
`RecallStage`'s reads, and `_window` and `_assistant_words` in `orchestration/telegram.py` and
`PhasePath.written_in` in `orchestration/phase_path.py` for the line's own lines; PA changes
`audience_of`, `kind_audience`, `start_level_now`, `whose_own`, `listing` and `set_level` in
`orchestration/place_acts.py` and `SqlitePlaceSettingsStore` in
`permissions/place_settings.py`, and `panel_score` and `PANEL_SAID` in
`orchestration/person_panel.py`; PT changes `capabilities_it_could_use`,
`connections_it_could_use`, `records_it_needs` and `CouldUse` in `orchestration/could_use.py`.
`reply_bar` and `ConnectionKind`'s reply lines go with R (ADR-0418 §6:20). These rows are a
breaking contract change under golden rule 5; a row that changes a Protocol lands as a triad
change (ADR-0137 §3).

Each Protocol row is a triad change in its lane, the Protocol, its conformance suite and its
canonical fake together: in PA, `AssistantEngine`'s place, provider, trust-mark and command members
and `PlaceSettingsStore`'s; in PI, `PlanStore.place_messages`; in PO,
`PermissionTableStore.set_audience` and `AssistantEngine.set_kind_audience`; and in PW,
`add_viewers` on the conversation, story and plan stores, `PlanStore.vouch_task`,
`ConversationStore.vouch_message` and `StoryStore.append_note`. Each row that changes what a store
holds lands in that store's own schema change, with its upgrade and ADR-0326 §4:2's test (ADR-0417
§8:9), empty where a file at the earlier version reads correctly as it stands (ADR-0326 §4's
note): in PA, the identity store's, for `LinkActHow.command`; in PI, the plan store's, for
`ActivationEffect.text`; in PO, the table store's, for `KindTable.audience` and each change
`set_audience` records (§12:3), and the episode store's, for `RecordedCall.privacy`; and in PW,
the episode store's, for `holder_ticket` in a stored `RecordedCall.authority`, and the
conversation, story and plan stores', for `vouched_from`. `PlaceSettings` already holds a place's
starting viewers and audience from ADR-0417's format step (ADR-0417 §6), `add_viewers` writes
stamps a record already holds, and `Sight`, `SightBound` and `PlaceView` are held by no store, so
none of them takes a schema change.

### 16. Relationship to earlier decisions

This decision supersedes and amends nothing, and writes no header note.

**The handoffs.** Every point ADR-0417, ADR-0418 and ADR-0419 leave to the privacy-in-use decision, and
where it is answered:

| Handoff | Answered by |
| --- | --- |
| ADR-0417 §4's note: which stamps the system prompt, the time, a tool's description and a list of connections carry, "set by the lane that builds what a model is shown" | §10:1 to §10:3, built by PT |
| ADR-0417 §5's note: which acts create an entity or change a group, which providers are the common providers, whether a person outside the household has an identity | §8:8, §8:9; that person's identity is given by no act of this build (§5:6, §19) |
| ADR-0417 §7's note: "how an activation's sight reads stamps" | §6:7 to §6:10 |
| ADR-0417 §12's note: which acts set a place's starting viewers and audience | §8:1 |
| ADR-0417 §15: a sight's reading of stamps, the acts that set starting viewers, audience and a connection's sureness, tool stamps, widening and vouching | §6, §8:1, §8:7, §10, §11 |
| ADR-0418 §4:8: how the hub looks a target's audience up | §3:4, §3:6, §8:2, §8:3 |
| ADR-0418 §6:6: where `privacy_shortfall` is found | §4:3, §4:5 |
| ADR-0418 §6:21: the removal of `could_use`'s authority filter | §10:5, by PT |
| ADR-0418 §6:23: how the privacy check reads a named record's score | §4:2 |
| ADR-0418 §7's note: where a request may be shown and what its card shows; #3906 and #3978 | §4:9, §5:3; §7's note |
| ADR-0418 §9:5: the member that writes a kind's audience | §3:9, §3:10 |
| ADR-0418 §10:5: `KindTable.audience`'s values and the lane that lands it | §3:2, §12:3 |
| ADR-0419 §3:1: which fields of a profile a place or an activation is shown, how a part is left out, how ADR-0414 §14:4's "the profile's own stamp" is read; and its note's profile vouch | §9:4 to §9:6; the vouch in §11's note and §18 |
| ADR-0418 §15: how a shortfall is found and shown, a kind's audience and its starting values, where a request may be shown, how a target's audience is looked up, the tool filter's replacement; #3988 | §3, §4, §5, §10:5; #3988 in §5's notes |

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0414 §6:1, §6:2, §6:9 | One check of the whole score against the call's audience | §4:1 to §4:3 |
| ADR-0414 §6:3 | A card checked per surface | §4:9 |
| ADR-0414 §6:4, §6:5 | A carrier in its place's audience; the hub no provider | §8:3 |
| ADR-0414 §6:7 | A default chat names the common providers | §8:6, §8:9 |
| ADR-0414 §6:8, §10a:1, §10a:2 | One path through the built asking call | §5:1, §5:2 |
| ADR-0414 §6:12, §6:13 | The provider and the target looked up | §3:3 to §3:5 |
| ADR-0414 §7:1, §7:2 | Starting viewers and audience set by command; audience inside them | §8:1, §8:4, §8:7 |
| ADR-0414 §8:1 to §8:3 | The ceiling, the starting privacy, covering | §6:1 to §6:3 |
| ADR-0414 §9:1, §9:2 | The privacy ground in `cut.py`'s terms | §7 |
| ADR-0414 §10:2 to §10:5, §10:10, §10:12 | The widening tool and its store member | §11:2 to §11:4 |
| ADR-0414 §10a:3, §10a:4 | The ticket answers; the confirmer's stamps on the sent record gain, and a line chat's window reads that record | §4:6, §5:4, §6:12 |
| ADR-0414 §11 | The vouch's new record and its job | §11:5 to §11:8 |
| ADR-0414 §14:4 | A profile shown by its stamps and the place's | §9's note |
| ADR-0414 §15 | Tools and connections by their stamps | §10 |
| ADR-0414 §15:1, §15:3 | A place as a send target is a connection, shown and reached only where its stamp changes nothing | §10:4, §10's note |
| ADR-0414 §14's note; ADR-0414 §19's row on ADR-0383 §6:4; ADR-0383 §6:4; ADR-0412 §4:2; ADR-0418 §5:4 | A work's sight keeps one bound per sender of every input, joined inputs among them, kept when the ask answers | §6:5, §6:8, §6's note |
| ADR-0412 §3:2, §3:3, §4:3, §5:3 | Standing (ADR-0414 §19), read with stamps | §4:8, §6:5, §7 |
| ADR-0372 §2:2 | A place with no record is a sensitive chat | §8:5 |
| ADR-0408 §3:6, §3:7 | A text into a hub chat conversation stays unasked | §8's note |
| ADR-0413 §4:8 | A card shown where its confirmer stands at normal | §4:9 |
| ADR-0415 §3:7, §6:11, §6:14 | The holder writes a kind's audience, recorded | §3:9, §3:10 |
| ADR-0415 §5:10, §6:2 | The widening and vouching rows | §11:1, §11:9 |
| ADR-0415 §7:3 | A holder still asked whatever the widening row says, by `holder_ticket` | §11:4, §11's note |
| ADR-0418 §6:5, §6:9 and the note after §6 | A third fixed ground, `holder_ticket`, found for the widening tool's call alone and answered by a ticket | §11:4, §11:9 |
| ADR-0417 §3:7, §4:13, §4:14, §10:2 | Groups resolved; parts; frozen as read; the person refusal | §2:2, §6:11, §5:6 |
| ADR-0418 §4:8, §6:5 to §6:9, §6:22, §6:23, §10:4, §10:5 | The sorting by persons; the ground handed on; named records; the lane order | §3:6, §4:5, §4:6, §4:2, §12 |
| ADR-0416 §4, §6 | The hub's own work's reads; `remember` and `note_reliance` not offered | §6:1, §10:5 |
| ADR-0366 §3; ADR-0417 §5:1, §5:6 | A link made by command stands; a trust mark its person's own | §8:8, §8:12, §8's note |
| ADR-0418 §6:4 | A trust mark the owner's command makes is the mark a person requester trusts by | §8:12, §8's note |
| ADR-0326 §4:2, §5:3, §5:4 | The identity store's and the plan store's own schema changes | §6's note, §8's note |

Read through and standing: ADR-0361 §2:7 and §5:1, ADR-0376 §6:2, §6:3 and §6:5, ADR-0381 §3:2,
ADR-0383 §7:4 and §8:3, ADR-0402 §2:2, ADR-0410 §2, ADR-0412 §3:1 to §3:3, §4 and §5:3, ADR-0413
§4, ADR-0414 whole, ADR-0415 whole, ADR-0416 whole, ADR-0417 whole and ADR-0418 whole.

What ADR-0414 §19 reads through as standing stands here too. Of it, what bears on sight, reads, the
re-run and sends, each restated, read or named: the rest of ADR-0383 to ADR-0389, a store bound to
a sight answering as though it held only what the sight sees, the sight read from stamps (§6:7 to
§6:10), its bounds by sender among them (ADR-0414 §14's note; §6:8); ADR-0361 §5:1 to §5:5, a
ticket one person's, for one exact call and spent by it (§4:6, §5:4); ADR-0402 §2:3 and §3:1, the
approval's input in the score, answered by the ticket (§4:6, §6:2); ADR-0390 §5:5 save for a
widened CUB, the rule along names (§4:2, §5:4); ADR-0408 §2, a text short on privacy asked through
`request_approval` as any call is (§5:1); ADR-0411, named; and ADR-0412 §3:1 to §3:3 and §3:5 (§6:2,
§7), §4, its limit (§4:2) and its ask (§4:3) among them (§6:5, §6:8), §5:1 and §5:3 (§4:3, §4:8),
§6:2 to §6:4 (§6:2, §10's note), and §7:1 to §7:3 (§6:2).

### 17. What building it would need

Named so the build can be scoped, each by what it delivers, and made by none of this decision.
Lanes that touch `core` never run together.

1. **PA, places and providers.** §8's members on `AssistantEngine` and `PlaceSettingsStore`, a
   place's audience with its carrier, `viewers_cover` and the refusals of §8:4, the provider
   commands and the trust-mark commands (§8:12) over ADR-0417's identity members, `LinkActHow`'s
   `command` in the identity store's schema change with its upgrade and test, and §9's viewers on
   the commands that write a record, on the engine, the wire and the CLI. After ADR-0417's format
   step and identities lane.
2. **PI, the way in.** The ceiling, `Sight` and `SightBound` by stamps with a bound per requester
   and per sender of every input (§6:8), every
   read of §6:3 bounded by covering, §6:5's reading of the ask, the episode's copy shown by recall
   (§6:11), the profile's parts read as §9:4 to §9:6 have them, the answer to a record outside the
   sight (§4:12), the privacy ground of §7 in `cut.py`, and a line chat's window read from its
   records of what was sent (§6:12), `ActivationEffect.text` in the plan store's schema change with
   its upgrade and test and `PlanStore.place_messages` as a triad change. After PA, Q and the
   writes lane, since a work's sight takes its stored requesters.
3. **PO, the way out.** `check_privacy`, `PrivacyCheck`, the provider and target look-ups, §3:6's
   reading for ADR-0418 §4:8, `KindTable.audience` with its schema change, upgrade and test,
   `set_kind_audience`, the card checked per surface, the ground handed to `check_authority`, the
   sent record's gain, `RecordedCall.privacy` in the episode store's schema change with its upgrade
   and test, and the removals and restatements of §4:10 and §4:11. After PI, T and R.
4. **PT, tools shown.** The stamps of §10:1 to §10:3 on what a model is shown, §10:4's rule, and
   the authority filter removed (ADR-0418 §6:21). After PI.
5. **PW, widening and vouching.** The two tools, their kinds' starting tables (ADR-0418 §3's
   table), `add_viewers` on three stores, `vouch_task` and `vouch_message` as triad changes,
   `vouched_from` with each store's upgrade and test, `FixedGround`'s `holder_ticket` found by the
   widening tool's code, in the episode store's schema change with its upgrade and test, and the
   reads that leave a vouched original out. After PO.
6. **The last lane's removals**, with ADR-0417 §9:6's and ADR-0418 §10:6's, and §6:10's.

### 18. What this decision leaves to others

- **Looking narrower and looking for a tool** as steps a model takes (ADR-0415 §9:1): looking
  narrower left out of this build by the owner's "Leave it out", and looking for a tool by ADR-0415
  §9:1 and ADR-0414 §15:9 (§6's note).
- **The identity of a person outside the household**, which lifts ADR-0417 §10:2's refusal and
  lets a sent record gain that person (§5:6).
- **Device roles** ([#3801](https://github.com/leonapivato/ai-assistant/issues/3801)): who may run
  the commands of §3:9, §8 and §9, a trust mark's and a group's among them, beyond the owner.
- **A card's name for a place** ([#3918](https://github.com/leonapivato/ai-assistant/issues/3918)).
- **The re-run's cost** ([#3978](https://github.com/leonapivato/ai-assistant/issues/3978)) and a
  re-run's first pass in its episode's score
  ([#3906](https://github.com/leonapivato/ai-assistant/issues/3906)).
- **Widening and vouching for a profile change**: a part takes its score from its change as
  logged (ADR-0419 §2:2), and ADR-0338 §3:3 logs no change where a field is set to the value it
  holds; a later decision settles what a profile widening changes and what record a profile vouch
  writes (§11's note).
- **Widening and vouching for a message held only as an episode's part**, a person's messages on
  the line (§11:2), parked: a later decision settles the type of the record a vouch for such a
  message writes, and whether a widening reaches such a part.
- **Asking someone else**: a widening ticket from a person other than the caller (ADR-0414
  §10:12).
- **The memory decision**: what a routine job reads and writes when it returns (ADR-0416 §11).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 19. For the owner

1. When you set something by a command, a profile field such as your name, who may see it? It is
   a parameter of every such command (§9:2), with no default until you give one. A pick, not a
   rule: you and the common providers, which cover your line chat as well as your default hub
   chats.
2. Which of your places become default chats at deploy, so a search there runs unasked: your line
   chat, and which hub chat conversations?
3. Which viewers should your connections carry, the search, forecast and email accounts, the
   schedule and the approvals? Each is yours by its record, and is shown to a model, and its
   tools offered, only where its viewers cover the place; left as built, at you alone, none of
   them is shown in a default chat, so a default chat cannot search, read the forecast, email, set
   a task or ask you for a yes until they are set (§10's note). A pick, not a rule: you and the
   common providers, for each.
4. A new hub chat conversation starts as a sensitive chat, and every search from it asks until it
   is set (§8:5, ADR-0372 §2:2). Should a new conversation start as a default chat instead? That
   would take an amending decision.
5. Which other providers get an entity at deploy, the email account's among them? Search,
   forecast and the carrier of your own line chat each need theirs by your rulings. A call through
   a connection with none, or into a place whose carrier has none, is short wherever the
   activation's privacy is not anyone, so it asks (§3:3, §3:5, §8:3). Adding a common provider
   later hides every earlier default-chat record from the default chats, a sensitive chat still
   reading them; removing one hides nothing (§8's note).
6. A part of your profile that holds outside text, a field set on your yes after a web page, is
   left out of every activation that does not already hold outside text (§9:5): this decision's
   own pick, not a rule. Its cost: the field stays out of ordinary activations, setting the same
   value again logs nothing and so cures nothing, and no profile vouch is built. Keep it, or show
   such a part everywhere its viewers cover the place, lowering the activations it is shown in?
7. Which entities do you mark trusted at deploy (§8:12, §14)? An entity not marked trusted by
   every requester is not skipped: its voice is read at its own sureness against the row of every
   call made after its output was read, as any known speaker's is (ADR-0415 §4:8, §8:4; ADR-0418
   §6:2), so such a call asks wherever the row read for that entity wants more than that sureness.
   Marked trusted by every requester, its voice at `normal` is skipped (ADR-0418 §6:3). A pick, not
   a rule, the coordinator's: the forecast provider.

### 20. Whose each point is

The owner's, verbatim: the build, "do the one build, no milestone needed, can you ratify when the
permissions is done and work overnight" (2026-12-06, to the coordinator); looking narrower,
"Leave it out" (2026-12-06, to "Build 'looking narrower' now: 'Yes, build it', or 'Leave it
out'?"), which §6:4 states; the common providers, "Search and forecast" (2026-12-06, to "Which
providers are the common providers: 'Search and forecast', or 'Ask me later'?"), and "Yes, add
Telegram" (2026-12-06, to "Is Telegram, the carrier of your own chat, a common provider too: 'Yes,
add Telegram', or 'No, keep it out'?"), which §8:9 states, its "and no other" being this
decision's reading; `remember`, "No, off too" (2026-12-06), on which nothing here builds; the
wipe, "Yes, record it" (2026-12-06), recorded as [#3998](https://github.com/leonapivato/ai-assistant/issues/3998),
on which nothing here drops a record; and the vouch, "For the vouch, in practice yes, but no need
to set that constraint at the momment i think" (2026-12-06), which §11:9 reads. Every rule
ADR-0412 to ADR-0418 state that this decision quotes or restates keeps those decisions' own
provenance, as their own whose-each-point sections record.

**The coordinator's rulings, written as this decision's own** (§21): §5:4 and §5:5 (ruling 1);
§5:1 (ruling 2); §3:5 and §5:6 (ruling 3); §3:6 (ruling 4); §4:2 (ruling 5); §9:4 to §9:6
(ruling 6); §6:4 and §6's note (ruling 7); §11:2 and §11's note (ruling 8); §8:9 (ruling 9);
§10:1 and §10:4's last limbs (ruling 10); §4:12 (ruling 11); §12:2 (ruling 12); §11:4's
`holder_ticket` and the lowered-row case in §11's note (ruling 13); §14's order (ruling 14); §8:8's
`command` (ruling 15); §6:12 (ruling 16); a place as a send target gated as any connection, §10's
note (ruling 17); §6:8's bounds by sender (ruling 18); §8:12 and §19's seventh question (ruling
19); §13's rows leaving this decision (ruling 20); and §11:9's reading of the owner's sentence on
the vouch.

**This decision's own, not an owner ruling:** every name and shape in §2 to §12; `viewers_cover`
and the resolution of groups before covering (§2:1, §2:2); every kind's stated audience starting
at no one and the provider and target added by look-up (§3:1 to §3:4); a connection with no
entity linked read as unresolved or unidentified (§3:3, §3:5, §8:3); gaining the whole audience
for ruling 1's "the target" (§5:6); the member that writes a kind's audience and its record
(§3:9, §3:10); `PrivacyCheck`, `RecordedCall.privacy`, a ticketed call recorded as answered, the
round's own message read as a reply, a card checked per surface and not written where no surface
covers it (§4); the records of what was sent (§5:4); the ceiling for Unknown and the hub (§6:1);
§6:5's reading of ADR-0412 §4:3 with stamps; a read leaving no trace (§6:6); the sight's bounds
(§6:7 to §6:10); the episode's copy shown by recall (§6:11); the privacy ground's terms (§7); the
place commands, a carrier added to a place's audience, the hub carrying no place, the refusals,
the provider commands, what `set_group_members` and `link_entity` leave unchecked (§8); the
maker's sureness `normal` and the viewers as a required parameter, readings beside ADR-0414 §2:6
(§9:1, §9:2); no stamp field on `ToolDefinition` and a connection stamped by its thing record
(§10:1, §10:2); the widening and vouching types, a profile change left out of both, `add_viewers`,
`vouched_from`, the voucher and the reads that leave an original out (§11); the lanes, their
order and §12:4's window; the deploy order's wording, its order being ruling 14 (§14); the members and fields §6:12 and
§8:8 need, and the schema changes they land in; §15 to §19; and every wording.

### 21. The coordinator's rulings this decision carries

1. **#3988's first point:** where a confirmed call passes on a stored CUB unchanged, the stored
   original is unchanged and the record of what was sent gains the target on the confirmer's own
   stamps, the issue's intended reading (§5:4, §5:5).
2. **#3988's second point:** as built, two calls and one card; a privacy shortfall closes the same
   way (§5:1).
3. **A target with no identity:** the call asks, and on the yes the sent record's stamps gain
   nothing; such a target is never written into a stamp as anyone, and no stamp names it (§3:5,
   §5:6).
4. **Carriers and providers in a place's audience do not make it the place of a person outside
   the household:** "no one outside the household" reads "no person outside" (§3:6).
5. **A call that names a stored record:** the privacy check reads the activation's score together
   with the named records' scores (§4:2).
6. **A profile's parts** (ADR-0419 §3:1): each part is read as a record under §6:3 on its own
   score; a part is shown at the start only where its stamp would change nothing, by §10:4's
   test; and "the profile's own stamp" of ADR-0414 §14:4 is read as each part's (§9:4 to §9:6).
7. **"Leave it out" declines a new step and retires nothing built:** understanding's ask stands as
   ADR-0412 §4:3 builds it, read with stamps; no new step, kind, row or tool is added (§6:4, §6's
   note).
8. **A line message neither widened nor vouched for:** widening and vouching name stored records
   and never an episode or a part of one; the rest is parked (§11:2, §11's note, §18). A profile
   change is left out of both, the fallback the coordinator ruled where widening it would change
   nothing shown (ADR-0419 §2:2), since the first choice, widening the change and its part
   together, would read against ADR-0419 §2:2's "as that change was logged (ADR-0417 §4:14)".
9. **The common providers' members are data the owner rules**, as the owner ruled them: search,
   forecast and the carrier of the owner's own line chat (§8:9).
10. **A tool acting through one person's account** carries that person's stamp with the account's
    starting viewers, and is offered exactly where the account is shown; "cannot be reached" is
    not offered, a call naming it answered as for no such tool (§10:1, §10:4).
11. **A call naming a record outside its sight** is answered as for no such record, none of its
    score read (§4:12).
12. **The order of lanes** as §12:2 has it, the independent read's proposal.
13. **A widening whose row is lowered still reaches its holders' tickets:** a third `FixedGround`
    member, `holder_ticket`, which the widening tool's code finds wherever the widening needs a
    ticket of a holder, the addressees being ADR-0418 §6:8's, a needed holder not among them
    leaving the call not done; no ground for vouching (§11:4, §11:9, §11's note).
14. **The deploy order:** with the hub stopped, the go-ahead, the backup and rehearsal, the costs
    and the observer's override files moved aside; then the first start; then the commands in
    order, the entities and their links, the group's members, the places and connections, and the
    profile name (§14).
15. **A link made by the owner's command stands:** a new `LinkActHow` member, `command`, standing
    until a command ends it, landing with PA in the identity store's own schema change with
    ADR-0326 §4:2's test (§8:8).
16. **The line chat's window:** the hub's own sent lines into a line place are shown from their
    `ActivationEffect` records, each read as a record of its own under §6:3 on its own score, not
    on its episode's, so that ADR-0414 §10a:4, the owner's ruling as ADR-0414 records it, reaches
    a line chat (§6:12, §5's note).
17. **A place as a send target is gated as any connection is:** a place whose starting viewers do
    not cover the activation's starting privacy is not shown and cannot be sent into from there, so
    from a wider place a model cannot send into a narrower one; a card is shown by §4:9's test, not
    by §10:4 (§10's note, Consequences).
18. **A work's sight keeps one bound per sender of every input, joined inputs included:** a person
    or entity bound for an identified sender, an `anyone` bound for an unidentified one, kept when
    the ask answers (§6:5, §6:8, §6's note).
19. **A command makes and withdraws a trust mark:** `AssistantEngine.mark_trusted` and
    `AssistantEngine.withdraw_trust`, the owner's commands, over the identity store's members, a
    mark being its person's own, landing with PA; which entities are marked at deploy is put to the
    owner, and who may make these writes beyond the owner stays open (§8:12, §14, §19,
    [#3801](https://github.com/leonapivato/ai-assistant/issues/3801)).
20. **The scenario rows leave this decision:** it carries no acceptance contract; the scenario
    tests are #4016's, and the rows derived while it was written are kept, non-normative, in a
    comment on its pull request (§13).

## Consequences

- One check on the way out: every call, its card and the round's own message, is checked on the
  activation's whole score, with any record it names, against its kind's stated audience, its
  provider and its target; a shortfall is one more fixed ground for the authority check, and one
  card closes both.
- After a confirmed send, the confirmer's own words are level with where they went; another
  holder's words, and anything sent to an address or to a person outside the household with no
  identity, stay narrower than where they went, so a reply to such a send is handled without it in
  view. A line chat's window shows the hub's own lines from their records of what was sent, each
  on its own score, so a text sent there on a yes after a narrower read is in that place's later
  window wherever its record, as the send left it, covers the later work; the record of what was
  sent now holds the words of a message, and the plan store gains a read by place (§6:12).
- A look-up, recall and the place's window return only what covers the present privacy: a default
  chat reads nothing a sensitive chat wrote, and nothing shown says that it exists. In this build
  the one way to read narrower is understanding's ask (ADR-0412 §4:3), which no new step joins.
  With one person admitted it never answers in the owner's own chats, the owner and entities, so a
  default chat reads nothing narrower, and a private note cannot be read there to be sent on; in a
  place whose starting viewers are anyone, or that names another person once one is admitted, it
  answers as built. A narrower record is reached only where understanding asks on its first run:
  a look-up that returns nothing is followed by no look narrower, at planning time or after.
- A work's sight keeps a bound for the sender of every input it holds, joined inputs among them, so
  a work reads only what each of its senders may see, and the ask lifts only the bound from the
  work's own privacy (§6:8).
- A message that arrived by a line is stored only as an episode part, so it can be neither
  widened nor vouched for in this build, and joining a line chat with history has nothing to
  widen; the owner's main chat is a line chat, so this is a real cost (§11's note).
- The carrier of the owner's own line chat is a common provider, so a default hub chat and the
  owner's line chat have the same starting viewers and read each other's records; what is said in
  any default chat is treated as visible to that carrier, which for the line chat it already is.
- A new hub chat conversation is a sensitive chat until set, and its searches ask.
- A strict effect: a place is a connection, so from a wider place a model cannot send into a
  narrower one. From a shared chat it cannot send into the owner's own chat or into one member's
  chat, which are not shown there; a card may still be shown in such a place, by §4:9's test
  (§10's note).
- Every connection is the owner's by its record (ADR-0381 §4:1) and starts at the owner alone, so
  until the deploy sets their starting viewers a default chat is shown no account, no schedule
  and no approvals: it cannot search, read the forecast, email, set a task or ask for a yes. A
  connection with no entity linked asks wherever it is used. The deploy owes the entities and the
  settings first (§14).
- Nothing is filtered by authority: every tool whose stamp changes nothing at the start is offered,
  a tool acting through a person's account exactly where that account is shown, and a call a tool
  shown cannot make falls short when made.
- A call naming a stored record its sight does not see is answered as for no such record, so no
  answer tells a narrower record exists. A call naming one its sight sees takes that record's
  stamps, read or not: a matter call naming a story whose score holds Unknown asks on authority
  even from a clean conversation (ADR-0418 §6:22), while a matter call's audience is no one, so it
  is never short on privacy (ADR-0414 §6:2).
- A profile part holding outside text, a field set on a yes after a web page, stays out of every
  ordinary activation (§9:5); setting the same value again logs nothing (ADR-0338 §3:3) and so
  cures nothing, and a profile change can be neither widened nor vouched for: a field set narrow
  or lowered stays so until it is set to a different value.
- Vouching reaches story notes, tasks and hub chat messages alone. A task an entity's or another
  person's work set and the owner vouches for then runs as the owner's, the owner its one
  requester.
- The owner marks an entity trusted, and withdraws the mark, by command (§8:12). An entity not
  marked trusted by every requester has its voice read against each later call's row, so a call
  made after its output was read asks wherever that row wants more than its sureness; which entities
  are marked at deploy is the owner's (§19).
- Adding a common provider later hides every earlier default-chat record from the default chats,
  their stamps fixed without it; a sensitive chat still reads them, and removing one hides
  nothing.
- A story header's score is the union of every write to it (ADR-0417 §6), so a story touched once
  from a sensitive chat is not read from a default chat, which starts a story of its own; it
  follows from ADR-0417 §6's row and §6:3.
- With one person, a widening takes one card, the owner's, and asks no one else.
- This decision carries no acceptance contract: the scenario tests are #4016's, each naming the
  clause it rests on, and the rows derived while it was written are kept outside it (§13).
- Harder: every read that puts a record in front of a model, the send check, the card check and
  the tool filter change, and six Protocols gain members.
- **Revisit** when a person outside the household or a second person is given an identity (§5:6,
  §6:5, §11:4), when looking narrower or looking for a tool is built, when the owner answers §19,
  and if the owner rules a point §20 lists as this decision's own otherwise.

## Alternatives considered

- **A target with no identity read as anyone for the stamp too.** One confirmed email would make
  the owner's words visible to anyone; ruled out (§5:6).
- **The privacy shortfall raised by the call that fell short, with no asking call.** A second path
  beside the built one; not taken (§5:1).
- **The stored original widened by a confirmed send.** It would widen a record the send only passed
  on, against ADR-0414 §10:10; not taken (§5:5).
- **A kind's audience holding its provider and target as stored values.** A provider is a
  connection's and a target a call's, so each is looked up per call; the stated audience holds
  only what no look-up gives (§3:1).
- **A stamp field on `ToolDefinition`.** A declaration's stamp is the hub's, or that of the person
  whose account the tool acts through, which the account's record and settings already hold; a
  field would hold a copy that could drift from them (§10:1).
- **Widening a profile change together with its part.** It would read against ADR-0419 §2:2's part
  "as that change was logged"; a profile change is left out of widening instead (§11's note).
- **Widening reaching the episode's copy of a message as well.** It would change what an
  activation is recorded as having seen, against ADR-0417 §4:14; recall shows the episode's copy
  and the place shows the conversation store's (§6:11).
- **Every place without a record a default chat.** ADR-0372 §2:2 gives such a place its audience;
  changing it is an amending decision (§19's fourth question).
- **The owner's line carrier kept out of the common providers.** The two chats would not read each
  other's records; the owner added it (§8's note).
