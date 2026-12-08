# Short-video review rule (one rule, every clip)

Applies to every storyboard under `content/`. `content/README.md` must link here and replace any older pass/fail wording (wiring is task `prop:ops:render-quality-r3-wire`).

## What you judge

Judge the **contact sheet**: `ci-results/render-shorts/<branch>/posters/<app>-<id>.contact.png`. It holds the frame at 0.3 s, the middle of every shot and the end card. Don't judge from computed positions, storyboard geometry or the poster alone. If the contact sheet is missing or you can't open it, the verdict is **FAIL (not reviewable)**, never PASS.

## The rule

A cell **FAILS** if any readable text other than our caption is visible: a store headline, a device frame label, UI labels, buttons, list items, a status bar clock, or fragments of any of these next to the caption. A cell also fails if any of the following is true:

1. **Hook cell (0.3 s):** anything is readable besides the hook caption. The cell should show the hook plus one visual and nothing else.
2. The caption is not large, bold, white with a dark outline or shadow, or runs to more than 2 lines.
3. The caption sits on a small box over UI. Captions go on a full-width solid band that hides what's under it, or over an area with no readable text.
4. The caption covers the thing it talks about (the cat, the streak, the prayer list).
5. The caption is not backed by the live store listing, or it says "free", or it invents a number or testimonial (truth rules in `content/README.md`).
6. Personal-looking data is visible (names, real notes, CleanStreak recovery entries). Only demo data is allowed.

**The clip PASSES only if every cell passes.** Write the verdict per cell (`hook`, `shot 1` … `end card`) with one line saying what you saw. "Looks fine" is not a verdict.

Store marketing screenshots are allowed only when cropped to the phone screen (`crop`). Their headline and device frame text must never appear. If a store headline is readable in any cell, the clip fails, even partly cropped.
