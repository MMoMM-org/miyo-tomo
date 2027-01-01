# WHY: lib/note_resume.py

> Rationale for decisions in `tomo/scripts/lib/note_resume.py` (spec 052 T3.4).
> The module says what became of the instruction set of a `/note` draft since an earlier delivery run.

## WHY a Set That Is Gone Is Judged by the Note

A recorded set that is no longer in the inbox was applied and cleaned up, or the user deleted it. The first must not be
delivered again, the second must. The set's one move decides it: while the note still lies in the inbox, the set was not
applied. When the note left the inbox and one is at its destination, the move has happened; Hashi reads the same two
facts as "already moved". `deliver` found the destination free before its first write, so a note there came later.

Hashi strips the `tomo:` block when it files a note, so the run id cannot serve as proof.

With the note in neither place nothing is known (`unknown`), and the caller stops.

Known limit: when only the source mark had failed, the user dropped every action and Hashi's optional clean-up removed
the set, the note still lies in the inbox, so the resume writes the set again.

## WHY an Older Set Is Recognised Only for a Draft Without a Hash

A draft with a hash builds its deletion with it, so a set without one at its path is not its own and stays a taken name.
`generated` and the source path tie the set to the draft; the rest is not compared, because no difference would make the
set usable. That is enough to finish the draft too: the set's file name holds the draft's stem, and title and destination
are frozen before a set can land.

Its marks decide what follows. With an action left to apply the user is asked (`outdated`), because today's Hashi refuses
the set. With every action applied or dropped nothing is left to do with it (`finished`): asking would offer a second
delivery of a note that is already filed. For this the set is compared with itself, because the one built today has no
deletion and would always be another one.

## WHY It Only Reads

The states are facts about the vault. Which of them stops a run, and with which words, belongs to
`note-instructions.py`, whose output the skill reads. A `KadoError` passes through: a state guessed from a failed read
would write a second set or report a delivery that did not happen.
