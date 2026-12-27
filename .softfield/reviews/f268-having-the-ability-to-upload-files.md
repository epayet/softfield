# Review: F268, Add pictures to a plant or a thread message

- **Status:** reviewed on 2026-12-27 (round 1), waiting for the owner's sign-off.

## Sign-off sheet

### In short
You can add up to 6 files of any kind to a plant or a thread message, and the lead gets them exactly as you picked them.
It matches the plan and the mock-up. No real file has been sent yet.

### 1. What changed
- The Plant box and a thread's reply box have "Add a file"; on a wide screen you can also paste or drop one. Each file shows before you send, with a ✕ to take it out. A seventh file, or one over 25 MB, is refused at once.
- Your files show on the waiting plant or message with the dashed orange edge, and stay on the message afterwards. A picture opens full size; anything else downloads.
- When the runner takes them, each file goes to this machine's `.softfield/var/files/` and to your Dropbox backup folder, a planted card's notes list it, and the lead is told to open each one.
- Matches the mock-up. Two small differences: the ✕ is square, and in the Plant box "Add a file" sits beside Fast lane. The pictures show empty boxes only, as no file has been sent yet.

### 2. How to test it yourself
1. On your phone, open Planning, write a few words in the Plant box, tap Add a file, and pick a photo and a PDF. Take one out with its ✕, add it again, and press Plant and ask the lead.
2. Straight away, find the plant under Coming seeds: both files have a dashed orange edge. Tap the photo (it opens full size) and the PDF (it downloads).
3. When the lead has answered, open the card's thread: your first message shows both files, and the reply names each one or says it couldn't open it.
4. On the computer, open any card's thread, paste a screenshot into the reply box and send it with a few words.
5. In your Dropbox backup folder, open `files/softfield/`: the same photo and PDF are there, at their original size.

### 3. Done when, as of now
- **Met:** both boxes take files from the picker, a paste or a drop, up to 6 of 25 MB each, shown before sending with a remove ✕ (browser tests, at phone and wide sizes).
- **Your check:** on your own phone, Add a file offers your photos, camera and files.
- **Met:** the waiting plant and message show their files with the dashed orange edge; a picture opens, any other file downloads (tests).
- **Met:** after the runner's pick each file is in `.softfield/var/files/` and the backup folder, byte for byte, and a planted card's notes list it (tests).
- **Your check:** the lead's reply to a message with files names each one, or says it couldn't open it. The tests only show that it is told to.

### 5. Decisions made along the way
- **Cancelling a waiting plant or message deletes its files from the database, and so does dismissing a refused one.** Nothing would ever have taken them out. You still have the originals. *The review.*
- **Files need a few words with them.** The box asks "what should the lead look at?" and keeps the files; a comment on a point counts as words. The runner refuses a message without any. *The lead, on f268-03.*
- **A send with files gets longer before it counts as failed,** 2 seconds more per MB, because the usual 30 seconds is too short for large files over Wi-Fi. *The lead, on f268-03.*
- **Planting the same words again with files keeps the files with the existing card,** and the result says where they are; the card's notes aren't changed. *The lead, on f268-02.*

### 6. What next
- **Factory:**
  - A gap left by this work:
    > Under Didn't go through, show the files of a refused plant or message, and let Try again bring them back into the box: today only the words come back and nothing says the files are gone (`_refused` in `factory_dashboard/coming.py`).
  - An idea that follows from it:
    > Show a card's files on its own page, not only on the thread message they came with, so I can find a screenshot again months later.
  - Older code in the files it touched:
    > Simpler: `_edited` and `_taken_plant` in `factory_dashboard/coming.py`, and `_dismiss` and `_change` in `runner/requests.py`, each check a request's id and look it up in its project with the same lines; make it one function in `runner/requests.py`, about 12 lines less.

### 7. Left for later
- The lead can't open some files (a zip, a Word file, an iPhone HEIC photo). It is told to say so in its reply, as ADR 49 accepts.

### 8. How the work went
- Three tickets by Opus passed at the first attempt ($9.13 in all). The page ticket failed twice on the local model, then Sonnet finished it for $0.74.
- The review fixed three faults, all about where a file goes after the send: the daily backups still held files already taken out of the database, cancelled ones never left it, and a planted card's first message didn't show its own.

### 9. What clogged the factory line
- The page ticket's two failed local attempts took 56 minutes; Sonnet then did it in 9.

<!-- runner report -->
<!-- /runner report -->
