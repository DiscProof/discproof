# 4. Checking a Rip

A finished rip tells you how much to trust it. Most CDs come out with every track accurately ripped, and there's
nothing more to do. This chapter covers reading the results and the log, and what to do with a track that didn't
verify.

## Read the results

When a rip finishes, a results card appears above the track list. Its heading sums up the rip; the three panels under
it give the numbers.

![The results card over the track list: Finished with errors, AccurateRip 7 of 8 with best confidence 24, 1 suspicious, time 0:08, and the track list with seven tracks AR ✓ 24 and track 5 Suspicious](images/results.png "A rip of the demo disc. Seven tracks verified; track 5 has a spot that couldn't be read reliably.")

| Heading | What it means |
|---|---|
| **All *n* tracks accurately ripped** | Every track matched AccurateRip. The copy is exact. |
| ***x* of *n* tracks accurately ripped** | Some tracks matched and some didn't. Check the others (see below). |
| **Ripped — disc not in AccurateRip** | Nothing to compare with. Judge the rip by how it read (see below). |
| **Ripped — AccurateRip not checked** | AccurateRip couldn't be reached, usually because you were offline. |
| **Finished with errors** | At least one track has a suspicious spot, or a track couldn't be read or saved. |
| **Rip cancelled** | You cancelled. Finished tracks are in the folder. |

The panels:

- **AccurateRip** counts the tracks that matched, and the best confidence among them.
- **Suspicious** counts the tracks with spots that re-reading couldn't settle. Red when it's not zero.
- **Time** is how long the rip took.

Under them is the album folder. **Open folder** opens it in your file manager; **View log** shows the rip log.

The track list keeps each track's final status (Chapter 1 lists them) and its CRC, a checksum of the track's audio.
Two rips of a track with the same CRC are identical.

## Read the rip log

Every rip writes a log into the album folder, named after the album (`Estuary Sessions.log`). It's a plain text
file that records how the drive was set up, how each track was read, and what AccurateRip said. It's the record to
go back to if you ever doubt a file. Click **View log** to read it in DiscProof.

![The Rip log dialog showing the start of a log: the drive, read mode, cache and C2 settings, read offset, gap handling, output format and the disc's IDs](images/rip-log.png "The start of a log: the drive, the settings the rip used, and the disc's IDs.")

The log has three parts:

1. **The settings**: the drive, the read mode, whether the cache was defeated and C2 flags used, the read offset,
   and the output format.
2. **One section per track**, with:
   - **Re-read sectors**: how many sectors needed re-reads before they were settled. Zero is normal on a clean disc.
   - **Suspicious position**: a time in the track (minutes, seconds and frames) that couldn't be settled. Listen
     there.
   - **Test CRC** and **Copy CRC**: in a Paranoid rip, the checksums of both passes. **Test and Copy CRCs differ**
     means the two passes read the track differently.
   - **Samples filled with silence (offset)**: the few samples at the edge of the disc the drive couldn't reach
     (Chapter 1).
   - The **AccurateRip** line: **Accurately ripped** with its confidence, **Cannot be verified as accurate**, or
     **Track not present in AccurateRip database**.
   - **Copy OK**, or **Copy finished with errors**.
3. **The summary**: each track's AccurateRip result, and **No errors occurred** or **There were errors**.

The last line is a checksum of the log itself, so a log that's been edited since can be told from the original.

## When a track is suspicious

A suspicious track has at least one spot where repeated reads kept disagreeing. The copy has DiscProof's best guess
there, which may be right, a click, or a short dropout.

1. Look up the **Suspicious position** in the log, and listen to that spot in the file.
2. Take the CD out and clean it: wipe it gently from the centre outwards with a soft, lint-free cloth.
3. Rip the track again on its own, into a new folder (see
   [Rip one track again](#c4-rip-one-track-again)).
4. If it's still suspicious, try it in **Paranoid** mode, or in another drive. Drives differ in how well they read
   damaged discs.

If a later rip reads the track cleanly and it matches AccurateRip, that copy is good: use it.

## When a track doesn't match AccurateRip

**AR ✗** means AccurateRip has the track, but no copy in it matches yours. There are two common reasons.

**Your CD is a different pressing.** Some albums were pressed several times with the audio shifted slightly. Your
copy can be perfect and still not match the checksums of another pressing. DiscProof checks for this: if a track
matches at a shifted position, the log's summary says so:

```text
Track(s) 4 match a different pressing (offset +12 samples)
```

That track is fine. It's an exact copy of your pressing.

**A misread.** If the log names no other pressing, treat the track like a suspicious one: clean the disc and rip it
again. Look at the AccurateRip line's **database confidence**: when it's high, many people have the same disc and
got a different result from yours, so your copy is very likely wrong.

> [!NOTE]
> If every track fails AccurateRip on several different CDs, the drive's read offset is probably wrong. Run the
> drive test again (Chapter 2) with a CD that's in AccurateRip.

## When the disc isn't in AccurateRip

Plenty of CDs, especially less common or very new ones, aren't in AccurateRip. You then only have the reading checks,
and they're usually enough:

- **No suspicious tracks and no re-read sectors** in the log: the drive read every part of the disc the same way
  twice. The copy is very likely exact.
- **Re-read sectors, but no suspicious tracks**: the disc has flaws, and re-reading settled them. Very likely
  exact.
- **Suspicious tracks**: see [When a track is suspicious](#c4-when-a-track-is-suspicious).

For a disc that matters to you, rip it in **Paranoid** mode. If the **Test CRC** and **Copy CRC** of every track
match, two complete passes read the same audio.

## Rip one track again

To re-rip a track without disturbing the rest of the album:

1. Insert the CD and wait for it to be identified.
2. Clear every track's checkbox except the one to rip again. (The checkbox at the top of the column clears them
   all.)
3. Click **Rip**.
4. When DiscProof says the album folder already exists, click **New folder**.

The track goes into a new folder next to the album, with its own log. Compare its CRC and AccurateRip result with the
first rip. If the new one is better, move its file into the album folder in place of the old one.

> [!WARNING]
> Don't choose **Overwrite** here. It replaces the album's CUE sheet and log with ones that describe only this one
> track, and the record of the full rip is lost.
