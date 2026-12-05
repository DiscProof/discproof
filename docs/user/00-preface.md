# Preface

A CD can be copied wrong without any sign of it. A scratch, a speck of dust or a worn disc makes the drive misread a
few samples, and many drives fill the gap with a guess and carry on. The files play, the track list looks right, and
the click or dropout turns up months later, after the disc is back on the shelf or gone.

DiscProof addresses that problem. It's a desktop app that copies audio CDs to FLAC files and checks that every track
came off the disc exactly as it was pressed.

It checks in two ways. First, in its default mode, it accepts the audio only when it's sure of every part: two reads
that agree, or, on a drive that has shown it reports its own read errors, one read with none reported. Where it
isn't sure, it reads again until it is, or reports the spot it couldn't settle. Second, it compares each track with
AccurateRip, a database of checksums from other people's copies of the same CD. A match means your copy is identical
to theirs, which is about as close to proof as a home copy gets.

Both checks depend on knowing your drive: whether it keeps audio in a cache that would make two reads agree when they
shouldn't, and how far its reads are shifted from the true start of the audio. A short test, run once per drive,
finds out. Until then, DiscProof uses safe settings that are slower.

Each finished CD becomes an album folder: tagged FLAC files with the cover art, a CUE sheet and a log of how every
track was read and verified. If something went wrong, the log says which track and where.

The manual is organized as follows:

- **Chapter 1** covers secure ripping: why drives misread, how re-reading and AccurateRip catch it, and what the
  results mean. Everything else builds on it.
- **Chapter 2** installs DiscProof, sets up your drive and chooses where your music goes.
- **Chapter 3** follows a CD from the drive to the album folder: identifying the album, choosing a rip mode and
  ripping.
- **Chapter 4** covers checking a rip: the results, the log, and what to do when a track doesn't verify.
- **Chapter 5** covers the album folders and tags, and using them with a media server.
- **The appendix** lists every shortcut, setting, command and status.

If secure ripping is new to you, start with Chapter 1. If you've used a secure ripper before, start with Chapter 2.
