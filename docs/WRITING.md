# Writing for Judge Grudge

Everything he says off the cuff is in plain text files. Add to one and restart the show.

- `episodes/docket/petty.txt` Petty Claims, made up
- `episodes/docket/confess.txt` Am I Guilty?, made up
- `episodes/docket/real.txt` You Be the Jury, real cases only
- `episodes/lounge/laws.txt`, `briefs.txt` real laws and plain-English explainers
- `episodes/lounge/stories.txt`, `letters.txt` made up

## A case

    = The Last Slice | petty
    caption: Two Roommates v. One Pizza Box
    exhibit: Exhibit A | One pizza box | One slice. One bite out of it. | pizza
    guilty: He owes her a pizza
    innocent: A bite is not a theft
    verdict: guilty
    sentence: One whole pizza, her toppings. He watches.
    [plain] Two roommates. One pizza.
    * exhibit
    [disbelief] Not gone. Bitten. And put back!
    --- verdict
    [stern] If you steal a slice, you're a thief.
    [grand gavel] Guilty.

Inside the square brackets: how he says it, where he looks, what he does.

- How: `plain dry stern grand disbelief whisper tender laugh`
- Where: `cam screen gavel notes left right up away`
- What: `gavel lean point papers glance shake nod shrug laugh sigh`

The last word on an `exhibit` line is its picture. The names are in `tools/icons.py`.

## The rules

1. A kind marked real (`real`, `law`, `brief`) has to have a `source:` line with a web address. The show refuses it without one. Check the fact at the source before you write it.
2. Everything else is labelled as fiction on the screen. The label comes from the kind, so it can't be forgotten.
3. Say it out loud. Short sentences. No semicolons, no dashes.
4. He teases what people do, never who they are.

Then run `npm test`.
