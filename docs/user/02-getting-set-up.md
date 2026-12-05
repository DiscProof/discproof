# 2. Getting Set Up

Before your first rip you need three things: DiscProof installed, your drive tested, and a folder for your music.
This chapter covers all three. Setting up a drive takes a minute or two and is done once per drive.

## Install DiscProof

DiscProof runs on Linux and is tested on Fedora with the KDE Plasma desktop. There are no prebuilt packages yet, so
you build it from its source code. Get a copy of the source from `https://github.com/DiscProof/discproof`, then
choose one of the two ways below.

### On Fedora: as an RPM package

The package installs DiscProof for every user on the computer, with its menu entry, its icon and the Plasma action
that offers to rip a CD when you insert one.

1. Open a terminal in the folder with the source code.
2. Install the build tools:

   ```bash
   sudo dnf install rpm-build pyproject-rpm-macros python3-devel
   ```

3. Build the package:

   ```bash
   scripts/build-rpm.sh
   ```

4. Install it:

   ```bash
   sudo dnf install dist/rpm/RPMS/noarch/discproof-*.noarch.rpm
   ```

DiscProof is now in your application menu, under Multimedia.

> [!NOTE]
> On a fresh system the build usually stops once or twice with "Missing build dependencies" and prints a
> `sudo dnf builddep …` command. Run that command, then `scripts/build-rpm.sh` again.

### On any distribution: for your user only

This installs DiscProof in your home folder with `pipx`, using your distribution's Qt and FLAC packages.

1. Install Qt for Python, the `flac` encoder and `pipx` with your package manager. On Fedora:

   ```bash
   sudo dnf install python3-pyside6 flac pipx
   ```

2. Install DiscProof from the source folder, and add it to your application menu:

   ```bash
   pipx install --system-site-packages /path/to/discproof
   discproof --install-desktop
   ```

To take it off the menu again, run `discproof --uninstall-desktop`.

## Check that DiscProof can use your drive

DiscProof talks to the drive directly. On a Plasma desktop you already have permission to do that, and there's
nothing to set up.

If you run DiscProof over SSH or on a computer without a desktop, add yourself to the `cdrom` group, then log out and
back in:

```bash
sudo usermod -aG cdrom $USER
```

Start DiscProof. With no drive connected it shows **No CD drive found**; a drive you plug in later is picked up on
its own. With a drive and no disc it shows **Insert an audio CD**.

## Set up your drive

The drive test finds out the things Chapter 1 explains: whether your drive caches audio, whether its reads line up,
whether its error flags can be trusted, and its read offset. Until a drive is tested, DiscProof rips with safe
settings: it assumes the drive caches audio, which is slower, and takes the read offset from the AccurateRip drive
list if the drive is in it.

Use a commercial CD for the test. Most are in AccurateRip, and a disc that is lets DiscProof confirm the offset.

1. Insert an audio CD and wait for DiscProof to read it. A new drive gets an amber banner across the top of the
   window.
2. Click **Set up drive** in the banner. (For a drive that's already set up, click the gauge icon, **Drive setup**,
   in the top bar.)
3. Click **Start**. The test takes a minute or two; each step is listed as it runs.
4. Read the results, and check the **Read offset** (see below).
5. Click **Save**.

The banner goes away, and the line at the bottom of the window shows the drive's offset and whether it caches audio.

![The amber banner across the top of the window: the drive hasn't been set up, its read offset comes from the AccurateRip drive list, and a Set up drive button](images/drive-banner.png "A drive that hasn't been set up yet. Until you set it up, DiscProof uses safe settings.")

![The Set up this drive dialog after the test: caches audio No, accurate stream Yes, C2 error pointers supported but not trusted, overread No, the AccurateRip drive list and this disc both giving +6, and a read offset field with 6 and a Matches this disc badge](images/drive-setup-result.png "The test's results for the demo drive. The drive list and the disc agree on the offset, so the field shows Matches this disc.")

### What the results mean

| Result | What it tells you |
|---|---|
| **Caches audio** | **No** is best. **Yes** is common and fine as long as the cache can be emptied: the hint says how DiscProof does it. If it says the cache **could not be emptied**, secure ripping on this drive may be unreliable. |
| **Accurate stream** | **Yes** means two reads of the same spot line up exactly. Nearly every modern drive has it. Without it, DiscProof lines reads up itself, which is slower. |
| **C2 error pointers** | Whether the drive reports its own read errors. **Supported** isn't enough: they're **not trusted until tested with a scratched CD** (see below). |
| **Overread lead-in/out** | Whether the drive can read the few samples just outside the audio area. **No** is common; those samples are written as silence. |
| **AccurateRip drive list** | The offset the published list gives for this drive model, and how many people submitted it. A dash means the model isn't in the list. |
| **This disc** | The offset worked out from the CD in the drive, by comparing it with AccurateRip. |
| **Read offset** | The offset DiscProof will use, filled in from the two lines above. |

### Check the read offset

DiscProof fills in the offset it trusts most:

- When the drive list and the disc agree, the field shows **Matches this disc**. Save it.
- When the drive isn't in the list, it uses the offset from this disc. Run the test again with a second, different CD
  (**Test again**). Once two discs agree, the offset is confirmed.
- When the disc isn't in AccurateRip, the disc can't confirm anything. Use the drive list's offset if there is one,
  or test with another CD.

You can type a different offset, but there's rarely a reason to: a wrong offset makes every track fail AccurateRip.

### Test with a scratched disc, to trust the error flags

If your drive supports C2 error pointers, a test with a lightly scratched CD shows whether they catch real errors.
If they do, DiscProof trusts them, and Secure rips get much faster (Chapter 1 explains why).

1. Insert a CD with a few light scratches.
2. Click the gauge icon, **Drive setup**, in the top bar.
3. Click **Test again**, then **Save**.

If the CD reads without errors, the test can't tell, and the flags stay untrusted; try a disc in worse shape. Untrusted
flags cost speed, not accuracy.

## Choose where your music goes

DiscProof puts each CD in an album folder inside your **library**. It starts as the `Music` folder in your home folder.

1. Click the gear icon, **Settings**, in the top bar [Ctrl+,].
2. Under **Library**, click **Choose…** and pick a folder.
3. Click **Done**.

Settings are saved as soon as you change them.

![The top of the Settings dialog: the library folder with a Choose button, and the file names template with an example path under it](images/settings-library.png "Library and file names. The line under the template shows where a track would go.")

Under **File names** is the template that turns album details into folder and file names. The default puts each album
in `Album artist/Album (Year)/` with files named `01 - Title.flac`. Chapter 5 covers the template and the album
folder.

## Try it without a CD

DiscProof has a built-in demo: a simulated drive with a made-up album, which runs without a CD or an internet
connection. Its library is a temporary folder that's deleted when you close it, and it doesn't touch your settings.

```bash
discproof --demo
```

The demo disc has a few hard-to-read spots in track 3, which DiscProof re-reads and recovers, and one bad spot in
track 5, which it can't. It's a quick way to see every part of Chapter 3 and Chapter 4 before you rip a real CD.
