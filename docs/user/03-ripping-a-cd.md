# 3. Ripping a CD

This chapter follows a CD from the drive to the album folder: DiscProof works out which album it is, you check the
details, choose how carefully to read it, and rip. Most CDs need nothing from you but the first and last steps.

## Rip a CD

1. Insert the CD. DiscProof reads it and looks the album up online, which takes a few seconds.
2. Check the album details on the left and the track titles. Fix anything that's wrong (see
   [Edit the album details](#c3-edit-the-album-details)).
3. Click **Rip**.

The tracks are read one after another, and each one's status changes as it goes. When the rip is done, a results card
appears above the track list, and the disc is ejected. Chapter 4 covers what the results mean.

> [!NOTE]
> On Plasma, inserting an audio CD also opens the Disks & Devices pop-up, which offers **Rip with DiscProof**. That
> starts DiscProof with the disc. (This comes with the RPM package; see Chapter 2.)

## Read the main window

![The DiscProof window with a disc identified: the cover and album details on the left, the track list with eight pending tracks on the right, and the Rip button at the bottom right](images/main-window.png "The main window with the demo disc read and identified.")

- **The top bar** shows what DiscProof is doing, the drive it's using (pick another if you have more than one), and
  buttons to eject the disc, read it again [F5], set up the drive, open this guide [F1], report a bug and open
  Settings [Ctrl+,]. **Report a bug** starts an email to bugs@ericstager.com with your DiscProof version and system
  already filled in.
- **The album pane** on the left has the cover, where the details came from, and the album's details: album artist,
  album, date, disc number and genre.
- **The track list** has a row per track, with its title, artist and length. **Gap** is the silence before the track
  (its pre-gap), filled in at the start of a rip. **Status** and **CRC** fill in as each track is ripped.
- **The rip bar** at the bottom has the **Rip** button, and progress while a rip runs.
- **The bottom line** names the drive, its read offset and whether it caches audio.

## How DiscProof identifies an album

When a CD goes in, DiscProof looks it up in this order:

1. **MusicBrainz**, an open music database, by the disc's exact track layout. A disc found this way shows a
   **MusicBrainz** badge and **Exact disc match**. The cover comes from the Cover Art Archive.
2. **Discogs**, another music database, if MusicBrainz doesn't know the disc.
3. **CD-Text**, the album and track names some CDs carry themselves.

If none of them knows the disc, the badge says **Manual** and the pane says **Not found — edit below**: type the
details in yourself.

> [!NOTE]
> Discogs limits how often a program can ask it. If you rip many CDs that MusicBrainz doesn't know, get a personal
> token from your Discogs account and paste it into **Settings › Metadata › Discogs personal token**.

## Choose between releases

The same album is often pressed more than once: in different countries, years or editions, with the same tracks.
When more than one release matches your disc, DiscProof asks which one you have, so the date, label and catalog
number in your tags are right.

1. The **Choose the release** dialog opens on its own. (To open it again later, click the **matches** button in the
   album pane, for example **2 matches**.)
2. Compare the barcode and catalog number on each line with the ones printed on your CD's case.
3. Click the matching release, then **Use this release**.

![The Choose the release dialog with two releases of the same album, from the UK and the US, each with a date, label, catalog number and barcode](images/release-dialog.png "Two pressings of the same album. The catalog number and barcode at the end of each line tell them apart.")

## Edit the album details

Everything in the album pane and the track titles can be changed before a rip. What you type goes into the file
names and the tags.

- **Album details:** click a field (**Album artist**, **Album**, **Date**, **Genre**) and type. The date can be a
  year or a full date (`YYYY-MM-DD`).
- **A track title:** click it in the track list and type; press Enter to keep it.
- **Disc number:** for a set of several CDs, see [Rip a set of several CDs](#c3-rip-a-set-of-several-cds).

## Add or change the cover

The cover is saved as `cover.jpg` in the album folder and embedded in each file. Below the cover is its size in
pixels.

- **Use an image file:** drag it from your file manager onto the cover.
- **Use an image you copied** (from a web page, for example): press Ctrl+V, or click the image icon on the cover,
  **Paste image**.
- **Rip without a cover:** click **Remove cover** (the × on the cover).

DiscProof scales a large cover down: `cover.jpg` to at most 1500 pixels a side, the copy inside each file to 1000.

## Rip only some tracks

Each track has a checkbox, and a rip only reads the ticked ones. The checkbox at the top of the column ticks or
clears them all.

1. Clear the checkboxes of the tracks you don't want.
2. Click **Rip**.

## Choose a rip mode

The arrow on the right of the **Rip** button opens the three modes Chapter 1 describes. The one you pick is
remembered for later rips, and the button shows it: **Rip · Secure**.

![The rip mode menu open above the Rip button, with Secure ticked, Paranoid and Burst](images/rip-modes.png "The rip modes. Secure is the default.")

- **Secure** for almost everything.
- **Paranoid** for a disc you're worried about. It reads everything twice over, so it takes about twice as long.
- **Burst** for a clean disc you know is in AccurateRip, when speed matters.

## Watch a rip

![The track list during a rip: tracks 1 and 2 done with AR ✓ 24, track 3 re-reading, the others pending, and the progress bar at 28%](images/ripping.png "A rip in progress. Track 3 is being re-read; the coloured strip under each row shows how its sectors read.")

Before reading any audio, DiscProof measures each track's pre-gap (**Detecting gaps…**). Then each track's status
goes from **Reading** to **Encoding** to its result. **Re-reading**, in amber, means DiscProof found a spot where two
reads differ and is reading it again (Chapter 1).

The strip under each row fills in as the track is read: green where reads agreed at once, amber where re-reads were
needed and settled it, red where they didn't. The rip bar shows the track being read, the read speed, the time left
and the progress.

- **Pause** stops reading; **Resume** carries on where it stopped. Pausing is useful when the drive is noisy
  or you need the computer for something else.
- **Cancel** stops the rip. Tracks that were finished stay in the album folder, with a log that says the rip was
  cancelled.

## When the album folder already exists

If you rip a CD a second time, its album folder is already there. DiscProof asks what to do:

![The album folder already exists dialog, with the folder's path and the buttons Skip, Overwrite and New folder](images/conflict-dialog.png "Ripping a CD whose album folder is already there.")

- **New folder** rips into a folder next to it, with ` (2)` added to its name. Nothing is lost.
- **Overwrite** rips into the existing folder and replaces the files with the same names.
- **Skip** cancels this rip.

> [!WARNING]
> **Overwrite** replaces the files from the earlier rip. If that rip was verified and this one isn't, you lose the
> good copy. Choose **New folder** if you aren't sure, and compare the two logs.

To stop being asked, set **Settings › Ripping › When the album folder exists** to always do one of the three.

## Rip a set of several CDs

For a double album or a box set, each CD gets its disc number, so the files sort in order and your music player
keeps the set together.

1. Insert the first CD. If MusicBrainz knows the set, **Disc** and **Of** are already filled in (for example, 1 of 2).
   If not, type them.
2. Rip it.
3. When the rip is done, insert the next CD. The rip bar says **Insert the next CD to continue**.
4. Check **Disc** and **Of**, and rip it. Repeat for each CD.

All the CDs go into the same album folder. By default each one gets its own subfolder, `Disc 1`, `Disc 2` and so on.
To keep every track in the album folder instead, turn off **Settings › File names › Put each disc of a multi-disc set
in its own folder**; the file names then start with the disc number (`1-01 - Title.flac`).

## Rip the hidden track before track 1

A few CDs hide a song before track 1: it plays only if you rewind from the start of track 1. DiscProof ignores it
unless you ask for it.

1. Open **Settings** [Ctrl+,].
2. Under **Ripping**, set **Hidden track before track 1** to **Rip as track 00**.
3. Rip the CD.

The hidden audio is saved as track 00. AccurateRip has no checksums for it, so it can only be checked by re-reading.

## Rip as soon as a CD goes in

If you're ripping a stack of CDs, DiscProof can start each rip by itself.

1. Open **Settings** [Ctrl+,].
2. Under **Metadata**, turn on **Rip automatically when the match is unambiguous**.

From then on, a CD found on MusicBrainz or Discogs with only one matching release is ripped as soon as it's looked
up. A CD with several possible releases, or none, waits for you, and so does one whose details you've started to
edit. Together with **Eject the disc when done** and **Notify when
a rip finishes** (both on by default), you can feed in CDs and check the results later.
