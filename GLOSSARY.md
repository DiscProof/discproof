# DiscProof

DiscProof copies audio CDs to verified FLAC files. These are the words the code and the docs use for what it does.

## Language

**Disc**:
The audio CD in the drive, as described by its table of contents.
_Avoid_: CD (in code), media

**Release**:
The album metadata chosen for a **Disc**: artist, title, track names.
_Avoid_: album info, match

**Identification**:
Working out which **Release** a **Disc** is, from what the disc itself carries (CD-Text, ISRCs, catalogue number) and what online databases know about it.
_Avoid_: lookup (that is only the online part), matching

**Rip**:
The whole job of turning a **Disc** into an **Album folder**: probing gaps, **Extraction**, verification, encoding, tagging, and writing the CUE sheet and log.
_Avoid_: using "rip" for **Extraction** alone

**Extraction**:
Reading the audio off the **Disc** and checking it, in one or more passes. One stage of a **Rip**.
_Avoid_: rip, read

**Album folder**:
The folder a **Rip** writes its files into, named from the **Release** by the naming template.
_Avoid_: output dir, target

**AccurateRip lookup**:
What AccurateRip said about a **Disc** before the **Rip**: its checksums, that it does not know the disc, or why it could not be asked.
_Avoid_: AR state

**Rip outcome**:
How a finished **Rip** turned out: cancelled, finished with errors, accurate, not all accurate, disc not in AccurateRip, or AccurateRip not checked. Each track has its own AccurateRip status beside it. The log, the tags, the track list, the results card and the notification all take it from one classifier.
_Avoid_: result (that is the files), verdict (that is one track's checksum match)

**Cancelled rip**:
A **Rip** the user stopped after its **Album folder** was created; whatever was finished stays there, with a log saying the rip was cancelled.

**Aborted rip**:
A **Rip** that stopped before writing anything, because the user cancelled early or the **Album folder** already existed.
_Avoid_: failed rip (for these cases)
