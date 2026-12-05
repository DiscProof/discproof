# 5. Your Library and Media Servers

Every rip ends up as an album folder in your library: the tracks as FLAC files, tagged, with the cover, a CUE sheet
and the log. This chapter covers what's in the folder, how to change the names DiscProof gives it, and how to use
your library with Plex or another media server.

## What's in an album folder

A rip of the demo disc, with the default settings, gives this:

```text
Music/
  The Lantern Society/
    Estuary Sessions (2019)/
      01 - Lanterns.flac
      02 - Northbound.flac
      …
      08 - Last Light Over the Estuary.flac
      cover.jpg
      Estuary Sessions.cue
      Estuary Sessions.log
```

- **The tracks** are FLAC files: compressed, but lossless, so they hold exactly the audio that was on the disc.
  Each one carries its tags and a copy of the cover.
- **cover.jpg** is the front cover, at up to 1500 pixels a side. Most music players and media servers look for it.
- **The CUE sheet** (`.cue`) describes the disc's layout: where each track starts and the gaps between them. With it,
  the files can be burned back to a CD that matches the original, or played as one continuous album.
- **The log** (`.log`) records how the disc was read and checked (Chapter 4).

A set of several CDs gets one album folder with a subfolder per disc, `Disc 1` and `Disc 2`. Each disc's folder has
its own tracks, CUE sheet and log (`Estuary Sessions (Disc 1).log`), and `cover.jpg` is in both the disc folder and
the album folder.

## Change the file names

DiscProof names folders and files from a template, in **Settings › File names**. The default is:

```text
{albumartist}/{album} ({year})/{disc_prefix}{tracknumber:02} - {title}
```

Each `{field}` is replaced by the album's details, and each `/` starts a new folder. The last part is the file name;
`.flac` is added to it. The line under the template shows where a track would go with the current template.

1. Open **Settings** [Ctrl+,].
2. Under **File names**, edit the template.
3. Check the example line under it, then click **Done**.

The new names apply to the next rip. Albums you've already ripped keep their names.

| Field | Replaced by |
|---|---|
| `{albumartist}` | The album artist |
| `{album}` | The album title |
| `{year}` | The year of the release date (`2019`) |
| `{date}` | The full release date (`2019-04-12`) |
| `{title}` | The track title |
| `{artist}` | The track artist (on a compilation, each track's own) |
| `{tracknumber}` | The track number. `{tracknumber:02}` pads it to two digits: `01`, `02`… |
| `{tracktotal}` | The number of tracks on the disc |
| `{discnumber}`, `{disctotal}` | The disc number, and the number of discs in the set |
| `{disc_prefix}` | On a set of several CDs kept in one folder, the disc number and a dash (`1-`); otherwise nothing |
| `{genre}` | The genre |
| `{label}` | The record label |
| `{catalognumber}` | The catalog number |

Some examples:

- `{albumartist}/{year} - {album}/{tracknumber:02} {title}` gives `The Lantern Society/2019 - Estuary
  Sessions/01 Lanterns.flac`, which sorts each artist's albums by year.
- `{albumartist} - {album}/{tracknumber:02} - {artist} - {title}` keeps every album one level down, with the track
  artist in each file name: handy for compilations.

DiscProof keeps names safe for any disk, including network drives shared with Windows computers. A character that
isn't allowed in file names (such as `/`, `:`, `?` or `"`) becomes `_`. Brackets left empty by a missing field, such
as `()` when there's no year, are dropped.

## Tags

Each file is tagged with the album's details, so music players and media servers can sort and show it without
looking anything up:

- **Album and track:** album, album artist, track title and artist, track and disc numbers and totals, date,
  original date, genre.
- **Release:** label, catalog number, barcode and media.
- **Identifiers:** the MusicBrainz IDs of the release, recording and artists, the Discogs release ID when the details
  came from Discogs, and each track's ISRC when the disc carries one.
- **ReplayGain:** loudness values for each track and for the album, so a player can even out volume between
  albums without changing the audio. Turn them off in **Settings › Output › Add ReplayGain (album and track)**.

**Settings › Output › FLAC compression level** sets how hard the encoder works to make files small. Every level is
lossless; 8, the default, gives the smallest files and takes slightly longer to encode.

## Use your library with Plex

Plex, Jellyfin and most other media servers read the tags in FLAC files and the `cover.jpg` in each folder. With
Plex:

1. In Plex, add a library of type **Music**.
2. Add your DiscProof library folder to it. If Plex runs on another computer, such as a NAS, copy or sync your
   library there and add that folder.
3. In the library's **Advanced** settings, turn on **Prefer local metadata**, so Plex uses the details in your files
   instead of its own guesses.

New albums appear after Plex next scans the folder. Because the tags carry MusicBrainz IDs, Plex and other servers
match albums and artists reliably, even ones with common names.

> [!NOTE]
> If you copy your library to a NAS, copy the logs and CUE sheets too. They're small, and the log is the only record
> of how each album was checked.
