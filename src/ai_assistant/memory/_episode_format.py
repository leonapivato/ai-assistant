"""Fresh-state memory format boundary for ADR-0275 §12.

Advanced by ADRs 0276, 0280, 0281, 0283, 0284, 0286, 0307, 0308 and 0315; since then,
each store's own label by ADRs 0328, 0332, 0338, 0345, 0349, 0350, 0352, 0351, 0353,
0356, 0358, 0368, 0374, 0378, 0383 and 0393, and by ADR-0379's record of the check.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path
from typing import Final

from ai_assistant.core.errors import IncompatibleStateError, MemoryStoreError

#: The episode-record format this build writes and the only one it serves. ADR-0275
#: §12 minted the marker at 1 for the M36 record; ADR-0276 §7 advances it to 2 for the
#: schema_version-2 record, so a store written before that tree is refused before
#: mutation exactly as a pre-M36 store is, its files neither erased nor upgraded; ADR-0280
#: §7 advances it to 3 for the schema_version-3 record, and ADR-0281 §6 to 4 for the
#: schema_version-4 record, on the same terms. ADR-0283 §12 advances it to 5 for the
#: numbered, channel-indexed memory store and ``ActivationLinks.parks``, in the memory
#: store and the conversation store alike, again with no migration or version-4 read.
#: ADR-0284 §9 advances it to 6 for the schema_version-5 record, which loses
#: ``response_kind``, ``model_eligible``, the trigger's ``conversation`` and the episode's
#: ``disposition``, and requires ``origin`` and a resume's stages — with no migration or
#: earlier read path, so the hub moves to a fresh data directory. ADR-0286 §13 advances it
#: to 7 for the schema_version-6 record, which may be open, and for the memory store's
#: indexed open column, on the same terms. ADR-0307 §10 advances the record to
#: schema_version 7 for planning's rounds and labels, which a version-6 record does not
#: validate as, so the marker advances to 8 on the same terms: the phases start on the
#: cutover's fresh data directory (ADR-0309 §6:1). ADR-0308 §7 advances the record to
#: schema_version 8 for the digests, which a version-7 record does not validate as, so
#: the marker advances to 9 on the same terms (ADR-0308 §7:3). ADR-0308 §7 advances the
#: record to schema_version 9 for recall's second run, which a version-8 record does not
#: validate as, so the marker advances to 10 on the same terms. ADR-0315 §5 advances the
#: record to schema_version 10, whose rounds lose the mark asking for another round, which
#: a version-9 record does not validate as, so the marker advances to 11 on the same terms.
#: ADR-0318 §7:1 advances the record to schema_version 11, which loses the old path's
#: links, resume trigger, compose-stage degradation and stage verdicts, and the memory
#: store loses the parks index over ``links.parks``; a version-10 record does not
#: validate as it, so the marker advances to 12, again with no migration or reader for
#: an older store (ADR-0309 §6:4).
EPISODE_RECORD_FORMAT: Final[int] = 12

#: The memory store's label for ADR-0328's memory record, written into the same
#: ``episode_record_format`` table of ``memory.db`` alone (ADR-0328 §16:8). ADR-0328
#: advances it from :data:`EPISODE_RECORD_FORMAT`, which the conversation store kept
#: until :data:`CONVERSATION_RECORD_FORMAT`, to 13: a file at 12 is **upgraded** in
#: place when the store opens, never refused (ADR-0326 §4:7), and an older build, which
#: serves exactly 12, refuses a file at 13 rather than misreading it (ADR-0326 §5:3).
MEMORIES_RECORD_FORMAT: Final[int] = 13

#: The memory store's label for ADR-0332 §7:8's record. It advances to 14 for the
#: episode record's ``joined``, its understandings' ``continues`` and the takeover's stage
#: and rule: a file at 13 is upgraded in place by the label alone, since a record
#: written at 13 validates unchanged, and an older build, which serves 12 and 13, refuses
#: a file at 14, whose records it would misread (ADR-0326 §5:3).
JOINED_RECORD_FORMAT: Final[int] = 14

#: The memory store's label for ADR-0338 §4:4's record. It advances to 15 for the pin's
#: support: ``SupportOrigin`` gains ``pinned`` and ``SupportPart`` the part ``pin``,
#: members of closed enumerations a stored memory names (ADR-0326 §2:3). A file at 14 is
#: upgraded in place by the label alone, since a record written at 14 validates
#: unchanged, and an older build, which serves 12 to 14, refuses a file at 15, whose
#: pinned supports it would not read (ADR-0326 §5:3).
PINNED_RECORD_FORMAT: Final[int] = 15

#: The memory store's label for ADR-0345 §13:3's memory record. It advances to 16:
#: every support records its holder, and a memory carries labels, marks, ``subjects``
#: and ``involved`` in place of ``about_person`` and ``topics``. A file at 15 is upgraded
#: in place (§13:1), every memory rewritten by
#: :func:`~ai_assistant.memory._placed_upgrade.placed_memory`, and an older build, which
#: serves 12 to 15, refuses a file at 16, whose memories it would not read (ADR-0326
#: §5:3).
PLACED_RECORD_FORMAT: Final[int] = 16

#: The memory store's label for ADR-0350's episode record. It advances to 17:
#: ``PlanningRound`` gains ``place`` (§12:8) and ``InputOrigin`` the member
#: ``assistant`` (§12:7), a field of a ``core`` model the store serialises in every
#: episode and a member of a closed enumeration a stored episode names (ADR-0326 §2:3). A
#: file at 16 is upgraded in place by the label alone, since a record written at 16
#: validates unchanged, and an older build, which serves 12 to 16, refuses a file at 17,
#: whose episodes it would not read (ADR-0326 §5:3, #3429).
SCHEDULED_RECORD_FORMAT: Final[int] = 17

#: The memory store's label for ADR-0349 §10:6's episode record. It advances to 18:
#: each understanding's ``continues`` becomes a sequence of the activations it continues
#: (§10:2), the shape of a value the store serialises in every episode (ADR-0326 §2:3).
#: A file at 17 is upgraded in place: each episode whose understandings record
#: ``continues`` is rewritten, one naming an activation as a one-element sequence and
#: one naming none as an empty one, and an older build, which serves 12 to 17, refuses a
#: file at 18, whose episodes it would not read (ADR-0326 §5:3).
CONTINUING_RECORD_FORMAT: Final[int] = 18

#: The memory store's label for ADR-0352 §6:5's episode record. It advances to 19:
#: ``EpisodeProcessingRecord`` gains ``taken_over_by``, a field of a ``core`` model the
#: store serialises in every episode (ADR-0326 §2:3). A file at 18 is upgraded in place
#: by the label alone, since a record written at 18 validates unchanged, and an older
#: build, which serves 12 to 18, refuses a file at 19, whose episodes it would not read
#: (ADR-0326 §5:3).
TAKEN_OVER_RECORD_FORMAT: Final[int] = 19

#: The memory store's label for ADR-0351 §9's episode record. It advances to 20:
#: ``RecordedChannelTrigger`` loses ``origin`` and gains ``parties``, and each
#: ``RecordedInputMessage`` gains ``party``, the shape of a value the store serialises
#: in every episode (ADR-0326 §2:3). A file at 19 is upgraded in
#: place: each episode with a processing record is rewritten by
#: :func:`~ai_assistant.memory._parties_upgrade.parties_episode`, its parties those its
#: kind declares, or ``None`` where the rule does not cover it (§9:2, §9:3), and an older
#: build, which serves 12 to 19, refuses a file at 20, whose episodes it would not read
#: (ADR-0326 §5:3).
PARTIES_RECORD_FORMAT: Final[int] = 20

#: The memory store's label for ADR-0353 §9's episode record. It advances to 21 (§15:3):
#: each ``ActivationUnderstanding`` loses its ground, references, relationships,
#: unresolved matters and answer pointers and gains ``unclear``,
#: ``UnderstandingReferent.kind`` gains ``running``, and ``RecallCue``
#: gains ``understood_gap``, the shape of values and members of closed enumerations
#: the store serialises in every episode (ADR-0326 §2:3). A file at 20 is upgraded in
#: place: each episode whose versions hold a retired field is rewritten by
#: :func:`~ai_assistant.memory._understanding_upgrade.understood_episode`, the
#: referents of its references and relationships carried into its
#: ``meaning_referents`` and the rest dropped by the owner's ruling (§9:6, ADR-0326
#: §4:4), and an older build, which serves 12 to 20, refuses a file at 21, whose
#: episodes it would not read (ADR-0326 §5:3).
UNDERSTOOD_RECORD_FORMAT: Final[int] = 21

#: The memory store's label for ADR-0356 §13's episode record. It advances to 22
#: (§13:5): ``EpisodeProcessingRecord`` gains
#: ``call_records`` and its ``schema_version`` advances to 12, and ``SupportPart`` gains
#: the part ``message_call``: a field and a version of a ``core`` model the store
#: serialises in every episode, and a member of a closed enumeration a stored memory
#: names (ADR-0326 §2:3). A file at 21 is upgraded in place: each episode with a
#: processing record is rewritten by
#: :func:`~ai_assistant.memory._calls_upgrade.called_episode`, carried whole at the new
#: version with ``call_records`` empty (§13:5), and an older build, which serves 12 to
#: 21, refuses a file at 22, whose episodes it would not read (ADR-0326 §5:3).
CALLED_RECORD_FORMAT: Final[int] = 22

#: The memory store's label for ADR-0358 §11's episode record. It advances to 23 for
#: ADR-0358 §11's episode record (§11:8): each ``RecordedCall`` gains ``showed``, what a
#: done call's result showed planning, held by reference as ``CallShowed`` with its
#: ``ShownText`` and ``ShownRecord`` parts and the closed ``ShownRecordKind``, a field of
#: a ``core`` model the store serialises in every episode and the members of a closed
#: enumeration a stored episode names (ADR-0326 §2:3). A file at 22 is upgraded in place
#: by the label alone, since a record written at 22 validates unchanged, every entry with
#: ``showed`` empty (§11:6), and an older build, which serves 12 to 22, refuses a file at
#: 23, whose episodes it would not read (ADR-0326 §5:3).
SHOWED_RECORD_FORMAT: Final[int] = 23

#: The memory store's label for ADR-0368 §2's episode record. It advances to 24 for
#: ADR-0368 §2's episode record: each ``RecordedChannelTrigger`` gains ``senders`` and each
#: ``RecordedInputMessage`` its ``sender``, who sent it and at what level (§2:6), and the
#: processing record and each ``JoinedInput`` gain ``facts``, the work's three facts
#: (§2:1 to §2:4), carrying the closed ``Sureness``, ``WorkForKind`` and ``AuthorityKind``:
#: fields of ``core`` models the store serialises in every episode and members of closed
#: enumerations a stored episode names (ADR-0326 §2:3). A file at 23 is upgraded in place:
#: each episode with a processing record is rewritten by
#: :func:`~ai_assistant.memory._facts_upgrade.facts_episode`, carrying what the channel-type
#: rule of its day said of it, and an older build, which serves 12 to 23, refuses a file at
#: 24, whose episodes it would not read (ADR-0326 §5:3).
FACTS_RECORD_FORMAT: Final[int] = 24

#: The memory store's label for ADR-0374 §5:1's record. It advances to 25 for
#: ADR-0374 §5:1's record: each ``InputSender``, on a trigger's ``senders`` and on each
#: message's ``sender``, a joined input's included, gains ``links_unread``, whether it
#: was set because the links could not be read, a field of a ``core`` model the store
#: serialises in every episode with a processing record (ADR-0326 §2:3). Label 24 was
#: never deployed, but it is a release's (ADR-0326 §2:4), so it is upgraded from and not
#: reused (§4:5, §5:1). A file at 24 is upgraded in place by the label alone, since a
#: sender written at 24 validates unchanged as one whose links were read (ADR-0374 §7),
#: and an older build, which serves 12 to 24, refuses a file at 25, whose episodes it
#: would not read (ADR-0326 §5:3).
UNREAD_RECORD_FORMAT: Final[int] = 25

#: The memory store's label for ADR-0379 §3:2's record. It advances to 26 for
#: ADR-0379 §3:2's record: each ``RecordedCall`` gains ``check``, what the check made of
#: the call beside what was decided, a ``CallCheck`` holding a ``CheckRun`` for each one
#: it ran for, with its ``CheckedFor`` and ``CheckOutcome`` and the closed
#: ``CallCheckKind``, ``CheckedForKind`` and ``CheckOutcomeKind``: a field of a ``core``
#: model the store serialises in every episode with a processing record, and members of
#: closed enumerations a stored episode names (ADR-0326 §2:3). A file at 25 is upgraded in
#: place by the label alone, since an entry written at 25 validates unchanged as one the
#: check never reached, and an older build, which serves 12 to 25, refuses a file at 26,
#: whose episodes it would not read (ADR-0326 §5:3).
CHECKED_RECORD_FORMAT: Final[int] = 26

#: The memory store's label for ADR-0378 §7:1's record. It advances to 27 for
#: ADR-0378 §7:1's record: each ``RecordedInputMessage``, a trigger's and a joined
#: input's, gains ``device_id`` and ``came_through``, a hub chat message's device it is
#: written from and device it came through, and each ``RecordedChannelTrigger`` gains
#: ``message_devices``, the two for each message of an input whose trigger records no
#: messages, as a ``RecordedMessageDevices``: fields of ``core`` models the store
#: serialises in every episode with a processing record (ADR-0326 §2:3). A file at 26 is
#: upgraded in place by the label alone, since a record written at 26 validates
#: unchanged with neither, which reads as each message having come through the device it
#: is written from (ADR-0378 §8:2), and an older build, which serves 12 to 26, refuses a
#: file at 27, whose episodes it would not read (ADR-0326 §5:3).
CAME_THROUGH_RECORD_FORMAT: Final[int] = 27

#: The memory store's label for ADR-0383 §5:1's record. It advances to 28 for the home:
#: ``EpisodicMemory`` and ``Memory`` gain ``home``, a required ``RecordHome`` carrying the
#: closed ``RecordHomeKind``, the domain the record landed in (§2:2, §5:4): a field of a
#: ``core`` model the store serialises in every record, and members of a closed
#: enumeration a stored record names (ADR-0326 §2:3). A file at 27 is upgraded in place:
#: every record it holds is rewritten carrying the owner's domain, whatever an episode's
#: facts say of whom its work was for (ADR-0383 §5:1), and an older build, which serves
#: 12 to 27, refuses a file at 28, whose records it would not read (ADR-0326 §5:3).
HOME_RECORD_FORMAT: Final[int] = 28

#: The memory store's label for the home's columns. It advances to 29 for the
#: ``home_kind`` and ``home_id`` columns of its ``records`` table: each row's home, as
#: the record stored in the row carries it, written by the statement that writes the
#: row, so a bound store's statements compare columns and decode no row to apply a
#: sight (ADR-0383 §7:2, §7:3; #3732). The home stays in the record too. A file at 28 is
#: upgraded in place: the columns are added and filled from each row's record as the
#: store's decoder reads it, and a row the decoder cannot read, or whose home it cannot
#: read, is left with none, which withholds it from every sight (ADR-0383 §5:3). An
#: older build, which serves 12 to 28, refuses a file at 29, whose rows it would write
#: without the columns (ADR-0326 §5:3).
HOME_COLUMNS_RECORD_FORMAT: Final[int] = 29

#: The memory store's label for ADR-0393 §8:1's one step for the memory store. It
#: advances to 30 for ADR-0393 §4 and §5's record: each
#: ``Placement``'s ``reach``, on ``EpisodicMemory`` and ``Memory``, is a ``PeopleSet``
#: carrying the closed ``PeopleSetKind``, and the score is required (§4:1, §4:2); each
#: ``RecordedChannelTrigger`` and each ``JoinedInput`` gains ``labels``, its messages'
#: audience labels (§5:2); and the processing record gains ``floor`` and ``mark`` (§5:3):
#: fields of ``core`` models the store serialises in every record, and members of a
#: closed enumeration a stored record names (ADR-0326 §2:3). A file at 29 is upgraded in
#: place: every record takes its home's people as its score, with the setter and
#: instant it had where its reach was ``owner`` and set by derivation with no instant
#: otherwise, so none is anyone's (§4:6); every episode's inputs take the home's people
#: as their label and its processing record as its floor, and no mark is written
#: (:func:`~ai_assistant.memory._scores_upgrade.scored_record`). An older build, which
#: serves 12 to 29, refuses a file at 30, whose records it would not read (§5:3).
SCORED_RECORD_FORMAT: Final[int] = 30

#: The memory store's label for ADR-0394's record. It advances to 31 for
#: ADR-0394 §3:2's and §4:6's record, in a step of its own (§9): ``ActivationUnderstanding``,
#: ``PlanningRound`` and ``ActivationDigest`` each gain ``shown``, a ``PeopleSet``, and the
#: processing record gains ``rerun``, an ``ActivationRerun``: fields of ``core`` models
#: the store serialises in every episode with a processing record (ADR-0326 §2:3). A file
#: at 30 is upgraded in place by the label alone, since a record written at 30 validates
#: unchanged with every new field unset, which is what each holds until a build writes it
#: (ADR-0394 §3:3, §4:6), and an older build, which serves 12 to 30, refuses a file at 31,
#: whose episodes it would not read (ADR-0326 §5:3).
SHOWN_RECORD_FORMAT: Final[int] = 31

#: The memory store's label for ADR-0395 §4's record. It advances to 32 for
#: ADR-0395 §4's record, in a step of its own (§4:5): ``EpisodicMemory`` and ``Memory``,
#: and in an episode its ``RecordedChannelTrigger``, each ``JoinedInput`` and each
#: ``RecordedInputMessage``, gain ``say``, a ``Say`` or adds no one, and ``level``, a
#: ``Sureness`` or lowers nothing, each required (§4:1, §4:2): fields of ``core`` models
#: the store serialises in every record (ADR-0326 §2:3), in the two names ADR-0393 §8:1
#: reserved beside each score and label, whose reservation this step ends for this
#: store. A file at 31 is upgraded in place: every record and every input it holds takes
#: §3's last row, its home's people's say, never a stranger's, and weak where it is
#: marked as resting on outside content, is an outside episode or, for an input, is
#: outside by its parties, lowers nothing otherwise
#: (:mod:`~ai_assistant.memory._says_upgrade`). An older build, which serves 12 to 31,
#: refuses a file at 32, whose records it would not read (ADR-0326 §5:3).
SAID_RECORD_FORMAT: Final[int] = 32

#: The memory store's label for ADR-0401's step. It advanced to 33 for
#: ADR-0401's step (§3:1) under ADR-0407 §11's rule as ADR-0409 §5 replaces it, at the same
#: label (ADR-0409 §6:1), which changes no shape: every record a file at 32 holds is given
#: its home's people's say at normal, an episode's taken together with its own inputs',
#: each message naming a person given that person at normal and one whose words no person
#: was established for anyone's at none, and each input that records messages folded again
#: from them by ADR-0407 §5:2 (:mod:`~ai_assistant.memory._voices_upgrade`). No text naming
#: a person is left below normal. The label moves so the step runs once and
#: an older build, which serves 12 to 32 and folds inputs the old way, refuses a file at
#: 33 (ADR-0326 §5:3, ADR-0401 §3's note).
VOICES_RECORD_FORMAT: Final[int] = 33

#: The memory store's label for ADR-0418 §10:2's own schema change, the last before
#: ADR-0417's format step. It advanced to 34 for ``CheckOutcome.bar`` admitting
#: ``confirmed`` and ``CheckOutcome.line`` naming a row's identifier in the table store, with
#: no stored value changed. Its step left the tree with the store's older steps (ADR-0431
#: §5:2), and a file at 34 is a file at an earlier label the format step drops whole (§5:1).
BAR_RECORD_FORMAT: Final[int] = 34

#: The memory store's label for ADR-0417's format step. It advanced to 35 for
#: ADR-0417's format step (§8:2; ADR-0431 §5:1): an episode and a memory each store one
#: score in place of their home, score, say and level, and in an episode each recorded
#: input and message one score in place of its say, level and labels, and each
#: understanding version, round and digest one in place of its shown, and each text and
#: record a recorded call's result showed (``ShownText``, ``ShownRecord``) one beside it
#: (§6:2), the processing
#: record holding neither floor nor mark (§6's rows, §9:1), the score in the ``score``
#: column of a ``records`` row beside the record, where its home columns were. A file at
#: any earlier label, 12 to 34, loses every record and is left as a store first created,
#: with no earlier step run (§8:3, ADR-0428 §4:1), under the owner's ruling recorded on
#: issue #3998; the older steps left the tree (ADR-0428 §2:3, §3; ADR-0431 §5:2). An older
#: build, which serves 12 to 34, refuses a file at 35 (ADR-0326 §5:3).
FORMATTED_RECORD_FORMAT: Final[int] = 35

#: The memory store's label for ADR-0418 §5's requesters. It advanced to 36 for ADR-0418
#: §5's requesters (§5:4, §5:6, §5:9): an episode's processing record stores its
#: ``requesters`` in place of its ``facts``, a joined input stores no facts, and each
#: stored ``InputSender`` holds its ``speaker`` in place of its person and level. A file at
#: 35 is upgraded in place, every record carried whole (ADR-0326 §4:4,
#: :mod:`~ai_assistant.memory._requesters_upgrade`); a file at any earlier label, 12 to 34,
#: is dropped by the format step as before. An older build, which serves 12 to 35, refuses
#: a file at 36 (ADR-0326 §5:3).
REQUESTERS_RECORD_FORMAT: Final[int] = 36

#: The memory store's label for ADR-0418 §6:16's record. It advanced to 37 for ADR-0418
#: §6:16's record, in a schema change of its own (ADR-0417 §8:9): each ``RecordedCall``
#: gains ``authority``, what ADR-0418 §6's check decided of the call, an ``AuthorityCheck``
#: holding a ``VoiceCheck`` for each voice, with the closed ``CheckVerdict``,
#: ``VoiceOutcome``, ``FixedGround`` and ``RefusalGround``: a field of a ``core`` model the
#: store serialises in every episode with a processing record, and members of closed
#: enumerations a stored episode names (ADR-0326 §2:3), as ``check`` was added at
#: :data:`CHECKED_RECORD_FORMAT`. A file at 36 is upgraded in place by the label alone,
#: since an entry written at 36 validates unchanged as one carrying no such record; a file
#: at 35 takes the requesters' step and then this one; a file at any earlier label, 12 to
#: 34, is dropped by the format step as before. An older build, which serves 12 to 36,
#: refuses a file at 37, whose episodes it would not read (ADR-0326 §5:3).
AUTHORITY_RECORD_FORMAT: Final[int] = 37

#: The memory store's label for ADR-0418 §8:2's record. It advanced to 38 for ADR-0418
#: §8:2's record, in a schema change of its own (ADR-0417 §8:9): each stored
#: ``ActivationUnderstanding`` gains ``unsure_of_requester``, understanding's doubt of its
#: sender, a member of the closed ``RequesterDoubt`` (ADR-0326 §2:3), defaulting to
#: ``none``. A file at 37 is upgraded in place by the label alone, since a version written
#: at 37 validates unchanged as one doubting nothing; a file at 35 or 36 takes its steps and
#: then this one; a file at any earlier label, 12 to 34, is dropped by the format step as
#: before. An older build, which serves 12 to 37, refuses a file at 38, whose episodes it
#: would not read (ADR-0326 §5:3).
LOWERING_RECORD_FORMAT: Final[int] = 38

#: The memory store's label for ADR-0417 §6:2's record of a channel item's score. It
#: advanced to 39 for ADR-0417
#: §6:2's record of a channel item's score, a stored shape changed again by a later lane of
#: the build (ADR-0417 §8:9, ADR-0428 §5:2): an ``UnderstandingReferent`` of kind
#: ``channel_item`` holding a text, a non-empty excerpt, requires its ``score``, that text's
#: (issue #4081). A file at 38 is upgraded in place, every record carried whole (ADR-0326
#: §4:4, :mod:`~ai_assistant.memory._channel_item_scores_upgrade`): each such referent
#: stored with none takes what ADR-0446 §2 gives it, its trigger's stored score where it
#: names an item the trigger supplied, and otherwise its version's score taken together with
#: the episode's own; no stored score moves (§4:2); a file at 35 to 37 takes its steps and
#: then this one; a file at any earlier label, 12 to 34, is dropped by the format step as
#: before. An older build, which serves 12 to 38, refuses a file at 39 (ADR-0326 §5:3).
CHANNEL_ITEM_SCORES_RECORD_FORMAT: Final[int] = 39

#: The memory store's label for ADR-0420 §4:7's record. It advanced to 40 for ADR-0420
#: §4:7's record, in a schema change of its own (ADR-0417 §8:9, ADR-0444 §12:3): each
#: ``RecordedCall`` gains ``privacy``, what ADR-0420 §4's privacy check decided of the call,
#: a ``PrivacyCheck`` holding the call's ``CallAudience`` and the closed ``PrivacyVerdict``:
#: a field of a ``core`` model the store serialises in every episode with a processing
#: record, and members of a closed enumeration a stored episode names (ADR-0326 §2:3), as
#: ``authority`` was added at :data:`AUTHORITY_RECORD_FORMAT`. Nothing writes it before
#: PO-d (ADR-0444 §2:4). A file at 39 is upgraded in place by the label alone, since an
#: entry written at 39 validates unchanged as one carrying no such record; a file at 35 to
#: 38 takes its steps and then this one; a file at any earlier label, 12 to 34, is dropped
#: by the format step as before. An older build, which serves 12 to 39, refuses a file at
#: 40, whose episodes it would not read (ADR-0326 §5:3).
PRIVACY_RECORD_FORMAT: Final[int] = 40

#: The memory store's own label, the one this build writes. It advances to 41 for ADR-0458
#: §7:7's record, in PW-a0's schema change (ADR-0458 §2:2): ``FixedGround`` gains
#: ``holder_ticket``, which a stored ``RecordedCall.authority`` may name among its fixed
#: grounds, and ``LabelKind`` gains ``hub_chat_message``, which a stored processing
#: record's ``PlanningLabel`` may name: members of closed enumerations a stored episode
#: names (ADR-0326 §2:3). Nothing writes either before PW-c1 (ADR-0458 §2:5). A file at 40
#: is upgraded in place by the label alone, since an episode written at 40 validates
#: unchanged, naming neither; a file at 35 to 39 takes its steps and then this one; a file
#: at any earlier label, 12 to 34, is dropped by the format step as before. An older build,
#: which serves 12 to 40, refuses a file at 41, whose episodes it would not read (ADR-0326
#: §5:3).
MEMORY_RECORD_FORMAT: Final[int] = 41

#: The two names ADR-0393 §8:1 reserved beside each score and each input's label, the
#: **say** and the **level**. ADR-0395 §4 fills them in every store its table names: the
#: memory store's records from :data:`SAID_RECORD_FORMAT` on, the story store's notes and
#: versions from its ninth layout, the conversation store's messages from
#: :data:`SAID_CONVERSATION_RECORD_FORMAT`, and the plan store's, the person model's and the
#: notification store's records, and the outbox's queued candidates, each from its own
#: step. The reservation has ended everywhere, and no store writes under either name
#: anything but a say or a level. The name stays for the tests of the scores' steps, which
#: read it to show those steps wrote neither (ADR-0326 §4:2).
SCORE_RESERVED_NAMES: Final[tuple[str, str]] = ("say", "level")

#: The memory store's labels a build opens: its own, and each earlier one, whose file
#: the format step drops whole (ADR-0326 §4:5, §5:1; ADR-0428 §4:1).
MEMORY_RECORD_FORMATS: Final[frozenset[int]] = frozenset(
    {
        EPISODE_RECORD_FORMAT,
        MEMORIES_RECORD_FORMAT,
        JOINED_RECORD_FORMAT,
        PINNED_RECORD_FORMAT,
        PLACED_RECORD_FORMAT,
        SCHEDULED_RECORD_FORMAT,
        CONTINUING_RECORD_FORMAT,
        TAKEN_OVER_RECORD_FORMAT,
        PARTIES_RECORD_FORMAT,
        UNDERSTOOD_RECORD_FORMAT,
        CALLED_RECORD_FORMAT,
        SHOWED_RECORD_FORMAT,
        FACTS_RECORD_FORMAT,
        UNREAD_RECORD_FORMAT,
        CHECKED_RECORD_FORMAT,
        CAME_THROUGH_RECORD_FORMAT,
        HOME_RECORD_FORMAT,
        HOME_COLUMNS_RECORD_FORMAT,
        SCORED_RECORD_FORMAT,
        SHOWN_RECORD_FORMAT,
        SAID_RECORD_FORMAT,
        VOICES_RECORD_FORMAT,
        BAR_RECORD_FORMAT,
        FORMATTED_RECORD_FORMAT,
        REQUESTERS_RECORD_FORMAT,
        AUTHORITY_RECORD_FORMAT,
        LOWERING_RECORD_FORMAT,
        CHANNEL_ITEM_SCORES_RECORD_FORMAT,
        PRIVACY_RECORD_FORMAT,
        MEMORY_RECORD_FORMAT,
    }
)

#: The conversation store's label for ADR-0350 §12:9's record, in the
#: ``episode_record_format`` table of ``conversations.db`` alone. It held
#: :data:`EPISODE_RECORD_FORMAT` until ADR-0350 §12:9 advanced it to 13 for the
#: ``effect_id`` column of its ``messages`` table, the effect record an assistant's
#: message was claimed under (ADR-0326 §2:3). A file at 12 is upgraded in place by
#: adding the column, every message it holds carried with no effect id (§4:1, §4:4), and
#: an older build, which serves 12 alone, refuses a file at 13 (ADR-0326 §5:3).
CLAIMED_CONVERSATION_RECORD_FORMAT: Final[int] = 13

#: The conversation store's label for ADR-0378 §8:2's record. It advances to 14 for
#: ADR-0378 §8:2's ``came_through`` column of its ``messages`` table, the device a user's
#: message came through (ADR-0326 §2:3). A file at 13 is upgraded in place by adding the
#: column and setting it, on each standing user's message, to the device it is written
#: from, so a message from before reads as having come through that device (ADR-0378
#: §8:2, ADR-0326 §4:4); an older build, which serves 12 and 13, refuses a file at 14
#: (ADR-0326 §5:3).
CAME_THROUGH_CONVERSATION_RECORD_FORMAT: Final[int] = 14

#: The conversation store's label for ADR-0383 §5:1's record. It advances to 15 for
#: ADR-0383 §5:1's record: each conversation and each message gains its home
#: (ADR-0386 §4:1, §4:2), as the ``home_kind`` and ``home_id`` columns of its
#: ``conversations`` and ``messages`` tables, holding a ``RecordHome`` and the closed
#: ``RecordHomeKind`` (ADR-0326 §2:3). A file at 14 is upgraded in place by adding the
#: columns and writing the owner's domain into every conversation and every message it
#: holds, a deleted message's marker included, whatever the works that wrote them were
#: for (ADR-0383 §5:1); an older build, which serves 12 to 14, refuses a file at 15
#: (ADR-0326 §5:3).
HOMED_CONVERSATION_RECORD_FORMAT: Final[int] = 15

#: The conversation store's label for ADR-0389 §3:1's record. It advances to 16 for
#: ADR-0389 §3:1's record: a conversation's deletion in the change stream carries its
#: conversation's home, as the ``home_kind`` and ``home_id`` columns of its
#: ``chat_changes`` table, set on a ``conversation_deleted`` row alone (ADR-0326 §2:3).
#: A file at 15 is upgraded in place by adding the columns and writing into every
#: deletion it holds its conversation row's home where that row stands, and the owner's
#: domain where it does not (ADR-0389 §3:3); an older build, which serves 12 to 15,
#: refuses a file at 16 (ADR-0326 §5:3).
DELETION_HOMES_CONVERSATION_RECORD_FORMAT: Final[int] = 16

#: The conversation store's label for ADR-0393 §4's record: ADR-0393 §8:1's one step for
#: the conversation store (§8:2). It advances to 17 for ADR-0393 §4's record:
#: each conversation and each message gains its score, a ``Placement`` whose ``reach`` is
#: a ``PeopleSet`` carrying the closed ``PeopleSetKind`` and whose setter is the closed
#: ``PlacementSetter``, as the ``placement`` column of its ``conversations`` and
#: ``messages`` rows, required on ``Conversation``, ``TranscriptMessage`` and
#: ``NewMessage`` (§4:2; ADR-0326 §2:3). A file at 16 is upgraded in place by adding the
#: column and writing into every conversation and every message it holds, a deleted
#: message's marker included, its home's people set by derivation with no instant, so
#: none is anyone's (§4:6). Beside the score that build wrote nothing under the say or
#: the level (:data:`SCORE_RESERVED_NAMES`). An older build, which serves 12 to 16,
#: refuses a file at 17 (ADR-0326 §5:3).
SCORED_CONVERSATION_RECORD_FORMAT: Final[int] = 17

#: The conversation store's label for ADR-0395 §4's record. It advances to 18 for
#: ADR-0395 §4's record, in a step of its own (§4:5): each message gains ``say``, a
#: ``Say`` or adds no one, and ``level``, a ``Sureness`` or lowers nothing, as the ``say``
#: and ``level`` columns of its ``messages`` row, each its JSON text, required on
#: ``TranscriptMessage`` and ``NewMessage`` (§4:1; ADR-0326 §2:3), in the two names
#: ADR-0393 §8:1 reserved beside the score, whose reservation this step ends for this
#: store. A conversation carries neither. A file at 17 is upgraded in place by adding the
#: columns and writing into every message it holds, a deleted message's marker included,
#: §3's last row: its home's people's say, never a stranger's, and, since no message
#: carries a mark of resting on outside content or the parties it is outside by, a level
#: that lowers nothing (ADR-0395 §3's last row). An older build, which serves 12 to 17,
#: refuses a file at 18 (ADR-0326 §5:3).
SAID_CONVERSATION_RECORD_FORMAT: Final[int] = 18

#: The conversation store's label for ADR-0401's step, the last before ADR-0417's format
#: step. It advanced to 19 for
#: ADR-0401's step (§3:1) under ADR-0407 §11's rule as ADR-0409 §5 replaces it, at the same
#: label (ADR-0409 §6:1), which changes no shape: every message the assistant sent that a
#: file at 18 holds is given its home's people's say at normal (ADR-0407 §11:1), and every
#: user's message the people its say names at normal, or anyone's at none where it was
#: recorded at none or names no person (ADR-0409 §5:2); a deleted message's marker, whose
#: say and level no read gives back, is left as it is. The label moves so the step runs
#: once and an older build, which serves 12 to 18, refuses a file at 19 (ADR-0326 §5:3).
VOICED_CONVERSATION_RECORD_FORMAT: Final[int] = 19

#: The conversation store's label for ADR-0417's format step. It advanced to 20 for
#: ADR-0417's format step (§8:2): each message carries one score in place of its home,
#: score, say and level (§6's row, §9:1), as the ``score`` column of its ``messages`` row,
#: while a conversation keeps its built home and placement (§9:7). A file at any earlier
#: label, 12 to 19, loses every record and is left as a store first created, with no
#: earlier step run (§8:3, ADR-0428 §4:1), under the owner's ruling recorded on issue
#: #3998; the older steps left the tree (ADR-0428 §2:3, §3). An older build, which serves
#: 12 to 19, refuses a file at 20 (ADR-0326 §5:3).
FORMATTED_CONVERSATION_RECORD_FORMAT: Final[int] = 20

#: The conversation store's own label, the one this build writes. It advances to 21 for
#: ADR-0458 §7:7's record, in PW-a1's schema change (ADR-0458 §2:3): a message's vouch, kept
#: beside its transcript in a ``message_vouches`` table, one row per vouched message keyed by
#: its original's conversation and position, holding the vouch's copied fields and its own
#: score (§6:2, §7:1). A file at 20 is upgraded in place by adding the empty table and moving
#: the label, every row it holds kept as it is, since a file at 20 holds no vouch and reads
#: correctly as it stands (ADR-0326 §4's note); a file at any earlier label, 12 to 19, is
#: dropped by the format step as before and given this label. An older build, which serves
#: 12 to 20, refuses a file at 21, whose vouches it would not keep with their originals
#: (ADR-0326 §5:3).
CONVERSATION_RECORD_FORMAT: Final[int] = 21

#: The conversation store's labels a build opens: its own, and each earlier one, whose
#: file the format step drops whole (ADR-0326 §4:5, §5:1; ADR-0428 §4:1).
CONVERSATION_RECORD_FORMATS: Final[frozenset[int]] = frozenset(
    {
        EPISODE_RECORD_FORMAT,
        CLAIMED_CONVERSATION_RECORD_FORMAT,
        CAME_THROUGH_CONVERSATION_RECORD_FORMAT,
        HOMED_CONVERSATION_RECORD_FORMAT,
        DELETION_HOMES_CONVERSATION_RECORD_FORMAT,
        SCORED_CONVERSATION_RECORD_FORMAT,
        SAID_CONVERSATION_RECORD_FORMAT,
        VOICED_CONVERSATION_RECORD_FORMAT,
        FORMATTED_CONVERSATION_RECORD_FORMAT,
        CONVERSATION_RECORD_FORMAT,
    }
)


def stored_format(
    conn: sqlite3.Connection,
    *,
    allow_empty: bool = False,
    accepted: frozenset[int] = frozenset({EPISODE_RECORD_FORMAT}),
) -> int | None:
    """The format marker a store holds, refusing one this build does not open.

    Args:
        conn: An open connection to the store.
        allow_empty: Whether a store holding no table at all is admitted, as a fresh
            one about to be created.
        accepted: The markers this build opens.

    Returns:
        The marker, or ``None`` for an admitted empty store.

    Raises:
        MemoryStoreError: If the marker cannot be read.
        IncompatibleStateError: If the store holds no marker, or one not accepted.
    """
    try:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if not tables and allow_empty:
            return None
        if "episode_record_format" in tables:
            rows = conn.execute("SELECT version FROM episode_record_format").fetchall()
            if len(rows) == 1 and rows[0][0] in accepted:
                return int(rows[0][0])
    except sqlite3.Error as exc:
        msg = "cannot read episode record format"
        raise MemoryStoreError(msg) from exc
    raise IncompatibleStateError(
        "memory store requires a fresh M39 data directory",
        expected=f"episode record format in {sorted(accepted)}",
        found="missing or unsupported episode record format",
        operator_action=("Stop the old hub and configure a new empty development data directory."),
    )


def check_memory_format(conn: sqlite3.Connection, *, allow_empty: bool = False) -> bool:
    """Refuse a memory store at any marker but this build's own (ADR-0328 §16:8).

    For a reader of ``memory.db`` that does not upgrade it — the re-embedding
    migration, which copies what the store holds and has no upgrade of its own. The
    store itself opens a file at any of :data:`MEMORY_RECORD_FORMATS`.

    Returns:
        Whether the current marker exists; ``False`` only for an admitted empty store.
    """
    found = stored_format(conn, allow_empty=allow_empty, accepted=frozenset({MEMORY_RECORD_FORMAT}))
    return found is not None


def inspect_existing(
    path: str, *, accepted: frozenset[int] = frozenset({EPISODE_RECORD_FORMAT})
) -> None:
    """Check existing files without allowing SQLite recovery to modify them.

    A read-only connection suffices for a clean rollback-mode database. Pending
    journals and WAL state are recovered only in an owner-only temporary copy;
    SQLite must not touch the rejected original or its shared-memory sidecar.
    The normal writable opener rechecks the marker inside its initialization
    transaction after this probe has admitted the recovered format.

    The marker is the whole test, for the conversation store as for the memory
    store: the conversation store's turn table and its column check are retired
    (ADR-0283 §6, §12), so there is no second shape to probe.

    ``accepted`` is the opener's own set of markers, so a file the opener would then
    refuse is refused here, before a writable open could recover its journal: the
    conversation store opens :data:`CONVERSATION_RECORD_FORMATS`, the memory store
    :data:`MEMORY_RECORD_FORMATS` (ADR-0328 §16:8, ADR-0350 §12:9, ADR-0326 §5).

    Args:
        path: The store's file, or ``":memory:"``.
        accepted: The markers the calling opener opens.
    """
    if path == ":memory:":
        return
    try:
        source = Path(path)
        if not source.exists():
            return
        source = source.resolve()
        sidecars = tuple(Path(f"{source}{suffix}") for suffix in ("-journal", "-wal", "-shm"))
        if _wal_header(source) or any(file.exists() or file.is_symlink() for file in sidecars):
            _inspect_copy(source, sidecars, accepted)
        else:
            with contextlib.closing(
                sqlite3.connect(
                    f"{source.resolve().as_uri()}?mode=ro", uri=True, isolation_level=None
                )
            ) as conn:
                _inspect_connection(conn, accepted)
    except (OSError, sqlite3.Error, ValueError) as exc:
        raise MemoryStoreError("cannot inspect existing episode record format") from exc


def _wal_header(path: Path) -> bool:
    # A closed WAL database can have no sidecars. Even mode=ro may create them
    # on its next read, so route that header through the private copy as well.
    with path.open("rb") as stream:
        header = stream.read(20)
    return header.startswith(b"SQLite format 3\0") and b"\x02" in header[18:20]


def _inspect_connection(conn: sqlite3.Connection, accepted: frozenset[int]) -> None:
    # The calling opener's own markers, which it rechecks inside its initialization
    # transaction.
    stored_format(conn, allow_empty=True, accepted=accepted)


def _file_state(path: Path) -> tuple[int, int, int, int, int] | None:
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _inspect_copy(source: Path, sidecars: tuple[Path, ...], accepted: frozenset[int]) -> None:
    files = (source, *sidecars)
    before = tuple(_file_state(file) for file in files)
    with tempfile.TemporaryDirectory(prefix="assistant-format-") as directory:
        copied = Path(directory) / source.name
        for file, state in zip(files, before, strict=True):
            if state is None or (file.is_symlink() and file != source):
                continue
            target = Path(directory) / file.name
            target.touch(mode=0o600, exist_ok=False)
            with file.open("rb") as reader, target.open("wb") as writer:
                shutil.copyfileobj(reader, writer)
        if before != tuple(_file_state(file) for file in files):
            raise MemoryStoreError("store changed during format inspection; retry opening it")
        journal = Path(f"{copied}-journal")
        if journal.exists():
            _refuse_super_journal(journal)
        with contextlib.closing(sqlite3.connect(copied, isolation_level=None)) as conn:
            _inspect_connection(conn, accepted)


def _refuse_super_journal(journal: Path) -> None:
    # A multi-database transaction can name a super-journal outside the copied
    # directory. Never let recovery of a probe follow and delete that original.
    # These stores do not use ATTACH; leave such external recovery to its owner.
    with journal.open("rb") as stream:
        trailer_size = 16
        if stream.seek(0, os.SEEK_END) < trailer_size:
            return
        stream.seek(-trailer_size, os.SEEK_END)
        trailer = stream.read(trailer_size)
    if trailer[-8:] == bytes.fromhex("d9d505f920a163d7") and int.from_bytes(trailer[:4], "big"):
        raise MemoryStoreError("format inspection requires recovery of a multi-database journal")
