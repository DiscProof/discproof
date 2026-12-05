# 1. Secure Ripping

DiscProof doesn't trust a single read of a CD. This chapter explains why, how it checks what the drive returns, and
what each result means. The rest of the manual assumes it.

## Why a drive misreads without saying so

An audio CD carries error-correction codes, but less than a data CD does, because a player can always guess a
missing sample from its neighbours and keep playing. Drives do the same when they copy. A scratch or a speck of dust
that the codes can't correct makes the drive fill the gap with a guess, and in most cases nothing tells the program
that asked for the audio.

A guess is often inaudible. Sometimes it's a click, a short dropout or a burst of noise. Either way the file is no
longer a copy of the disc, and you can't tell by looking at it.

So DiscProof doesn't take the drive's word for it. It reads the disc so that a misread shows up, and then checks the
result against copies other people have made.

## Two reads that agree

The first check is to read each part of the disc twice and compare. A misread caused by a flaw on the disc rarely
comes out the same way twice, so two reads that agree are very likely right. DiscProof accepts the parts that match
and keeps working on the rest.

Reading twice only helps if the drive really goes back to the disc. Many drives keep the audio they just read in a
cache and answer the second request from it, so the two reads always agree, mistakes included. DiscProof makes the
drive read the disc again, usually by reading somewhere else in between, far enough away to push the old audio out
of the cache. The drive test in Chapter 2 finds out whether your drive caches audio and how to empty its cache.

## When reads disagree

Where two reads differ, DiscProof reads that spot again in rounds of 16 reads. If at least 8 reads in a round agree,
that version is accepted. If no round settles it, DiscProof keeps the version it read most often and marks the spot
as **suspicious**: the track may have a flaw there, and the log says where.

The **Error recovery quality** setting sets how many rounds it tries: 1, 3 or 5 (Low, Medium or High; High is the
default). After the first round fails, DiscProof also slows the drive down, since a slower read often gets through a
scratch that a fast one doesn't.

While a track is being read again, its status shows **Re-reading**. A track that needed re-reads but was settled in
the end is fine: the re-reads did their job.

## Drives that report their own errors

Some drives can say which samples they couldn't read, by returning error flags (called C2 error pointers) with the
audio. If those flags can be trusted, there's no need to read everything twice: DiscProof reads once and reads again
only where the drive flagged an error. That's much faster.

Not every drive that offers the flags reports errors reliably, and a drive that misses errors would let them through.
So DiscProof only trusts the flags after a test with a scratched disc has shown that they catch real errors, and only
on a drive that also doesn't cache audio and reads consistently. Until then it reads twice.

## The read offset

Drives don't all start reading at exactly the right place. Most return the audio shifted by anywhere from a few
samples to over a thousand, always by the same amount for a given drive model. That amount is the drive's **read
offset**.

Even a shift of a thousand samples is a few hundredths of a second, too short to notice. It matters because it
changes every sample's position in the file, so a copy made on one drive wouldn't be identical to a copy made on
another, and couldn't be checked against other people's copies.

DiscProof corrects for the offset, so every copy comes out as if read by a drive with none. It gets the offset in one
of two ways:

- **From the AccurateRip drive list**, a published list of offsets for many drive models.
- **From your own discs.** The drive test compares a disc that's in AccurateRip with other people's copies and works
  out how far your drive is shifted. An offset found this way is adopted once a second, different disc agrees.

Shifting the audio means a few samples at the very start or end of the disc have to come from outside the audio
area. Some drives can read there; for the rest, those samples are written as silence. They are almost always silent
on the disc anyway, and AccurateRip leaves the first and last few thousand samples of a disc out of its checksums.

## AccurateRip: checking against other people's copies

Reading carefully makes a misread much less likely. AccurateRip shows whether one happened.

AccurateRip is a database of checksums: short numbers computed from the audio of each track, sent in by people who
ripped the same CD. If your track's checksum is in the database, your copy is identical to theirs, sample for sample.
Different people's drives rarely make the same mistake in the same place, so a match is strong evidence that the copy
is right.

Each match comes with a **confidence**: how many submitted copies had that checksum. A confidence of 1 means one
other person got the same result; 50 means fifty did.

When a track finishes, its status shows what AccurateRip said:

| Status | Meaning |
|---|---|
| **AR ✓** *n* | The checksum matched, with confidence *n*. The track is an exact copy. |
| **AR ✗** | The database knows this track, but no copy in it matches yours. Usually a misread; Chapter 4 covers what to do. |
| **OK** | Read without a problem, but AccurateRip couldn't check it: the disc isn't in the database, or it couldn't be reached. |
| **Suspicious** | At least one spot couldn't be settled by re-reading, or a Paranoid rip's two passes differed. The track may have a flaw. |

A disc that isn't in AccurateRip can still be ripped well: the reading checks still apply. You just have one check
instead of two. Chapter 4 covers how to judge such a rip.

## Three ways to rip

The **Rip** button has three modes. They differ in how much reading they do before AccurateRip has its say.

- **Secure** (the default) reads as this chapter describes: twice, or once on a drive with trusted error flags, and
  again wherever reads disagree.
- **Paranoid** does a full Secure rip, plus a complete test pass before it. Each track gets a checksum from both
  passes, and the two must match; if they don't, the track is marked **Suspicious**. It takes about twice as long,
  and it's for a disc you're worried about.
- **Burst** reads everything once, with no re-reads, and relies on AccurateRip alone to say whether the copy is
  right. It's the fastest, and it's only worth using on a clean disc that's in AccurateRip. On a disc that isn't,
  nothing checks the result.

Whatever the mode, the log records how each track was read and what AccurateRip said.

## What the checks can't tell you

Two reads that agree are very likely right, not certainly. A flaw that a drive misreads the same way every time
would pass the reading check, which is why AccurateRip matters: it compares your copy with copies from other drives.
A track that matches AccurateRip is as close to certain as a copy gets. A track that only passed the reading checks
is probably right, and the log tells you how hard it was to read.
