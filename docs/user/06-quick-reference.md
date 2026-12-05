# Appendix: Quick Reference

## Keyboard shortcuts

| Keys | Action |
|---|---|
| F1 | Open this guide |
| Ctrl+, | Open Settings |
| F5 | Read the disc again |
| Ctrl+V | Use a copied image as the cover |
| Enter | Keep an edited track title or album detail |
| Escape | Close a dialog |

## Rip modes

Chosen with the arrow on the **Rip** button; the choice is remembered.

| Mode | How it reads | Use it for |
|---|---|---|
| **Secure** (default) | Twice, compared, and again wherever reads differ. Once, with re-reads of flagged spots, on a drive whose C2 error flags are trusted. | Almost everything |
| **Paranoid** | A full test pass, then a Secure rip; each track's two CRCs must match | A disc you're worried about |
| **Burst** | Once, no re-reads; AccurateRip is the only check | A clean disc that's in AccurateRip |

## Track statuses

| Status | Meaning |
|---|---|
| **Pending** | Waiting to be ripped |
| **Skipped** | Not ticked, so not ripped |
| **Reading** | Being read |
| **Testing** | Being read in a Paranoid rip's test pass |
| **Re-reading** | Reads differed; reading the spot again |
| **Encoding** | Read; being compressed to FLAC |
| **AR ✓** *n* | Matched AccurateRip, with confidence *n* |
| **AR ✗** | AccurateRip has the track, but no copy matches. See Chapter 4 |
| **OK** | Read cleanly; AccurateRip couldn't check it |
| **Suspicious** | A spot couldn't be settled, or a Paranoid rip's two passes differed |
| **Error** | The track couldn't be read or saved |

The strip under each row shows how its sectors read: green, first time; amber, settled by re-reading; red,
suspicious.

## Results headings

| Heading | Meaning |
|---|---|
| **All *n* tracks accurately ripped** | Every track matched AccurateRip |
| ***x* of *n* tracks accurately ripped** | Some tracks didn't match |
| **Ripped — disc not in AccurateRip** | No checksums to compare with |
| **Ripped — AccurateRip not checked** | AccurateRip couldn't be reached |
| **Finished with errors** | A suspicious track, or one that couldn't be read or saved |
| **Rip cancelled** | Stopped with Cancel; finished tracks are kept |

## Settings

Open with the gear icon or Ctrl+,. Changes are saved at once.

| Setting | Default | What it does |
|---|---|---|
| **Library** | `Music` in your home folder | Where album folders go |
| **File names** | `{albumartist}/{album} ({year})/{disc_prefix}{tracknumber:02} - {title}` | The folder and file name template (Chapter 5) |
| **Put each disc of a multi-disc set in its own folder** | On | `Disc 1`, `Disc 2` subfolders; off puts the disc number in the file names |
| **Error recovery quality** | High | Rounds of 16 re-reads per unsettled spot: Low 1, Medium 3, High 5 |
| **Hidden track before track 1** | Discard | **Rip as track 00** saves audio hidden before track 1 |
| **Detect pre-gaps before ripping** | On | Measures the gaps between tracks for the CUE sheet and log |
| **When the album folder exists** | Ask | **New folder**, **Overwrite** or **Skip** without asking |
| **Eject the disc when done** | On | Ejects the CD after a rip |
| **Notify when a rip finishes** | On | A desktop notification with the result |
| **FLAC compression level** | 8 | 0–8; all lossless, 8 makes the smallest files |
| **Add ReplayGain (album and track)** | On | Loudness tags for even playback volume |
| **Look up the album when a disc is inserted** | On | Off: no lookup; type the details yourself |
| **Rip automatically when the match is unambiguous** | Off | Rips a CD with one online match as soon as it's looked up |
| **Use MusicBrainz and the Cover Art Archive** | On | The first place to look up an album and its cover |
| **Use Discogs as a fallback** | On | Looks on Discogs when MusicBrainz doesn't know the disc |
| **Discogs personal token** | Not set | Raises Discogs' limit on lookups |

## Drive setup results

Shown by **Set up drive** in the banner, or the gauge icon in the top bar (Chapter 2).

| Result | Best | Notes |
|---|---|---|
| **Caches audio** | No | Yes is fine if the cache can be emptied |
| **Accurate stream** | Yes | Without it, reads are aligned in software |
| **C2 error pointers** | Supported, trusted | Trusted only after a test with a scratched CD |
| **Overread lead-in/out** | Yes | No is common: edge samples become silence |
| **Read offset** | Confirmed by two discs, or matches the drive list | Wrong offset: every track fails AccurateRip |

## Commands

| Command | What it does |
|---|---|
| `discproof` | Start DiscProof |
| `discproof --demo` | Start with a simulated drive and a made-up album; no CD or network needed, nothing saved |
| `discproof --install-desktop` | Add DiscProof to the application menu (for a `pipx` install) |
| `discproof --uninstall-desktop` | Remove it from the menu again |
| `discproof --version` | Show the version |
| `discproof-drivecheck` | Run the drive test from a terminal and print the results. Add `--save` to store them, `--no-features` to only check the offset, a device such as `/dev/sr1` for another drive |
| `discproof-probe` | List drives and show what one reports: its features, the disc's table of contents, CD-Text and codes. Add `--read-test` to also read some audio |

## Files and folders

| Location | What's in it |
|---|---|
| `~/.config/discproof/settings.toml` | Your settings |
| `~/.config/discproof/drives.toml` | Each drive's test results and read offset |
| `~/.local/share/discproof/metadata.sqlite` | Saved answers from MusicBrainz and Discogs, so a disc read again is looked up quickly |
| `~/.local/share/discproof/driveoffsets.htm` | A copy of the AccurateRip drive list |
| `~/.cache/discproof/accuraterip/` | Saved AccurateRip answers |

Album folders go into your library (**Settings › Library**), never into these folders. Deleting the cache and saved
answers is safe; DiscProof fetches them again when needed. Deleting `drives.toml` means setting up your drives again.
