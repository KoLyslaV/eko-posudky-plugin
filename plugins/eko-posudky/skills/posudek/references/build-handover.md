# Phases 5–6: build, check, review, hand over

`EKO` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py"`.

## 5. Build and check

    EKO build <case> <doc_id>      # content -> out/<doc_id>-s-rozpory.docx/.pdf (all marks), -bez-rozporu (no contradiction marks), -cisty-text (no marks), out/rozpory.docx/.pdf and out/overeni.docx/.pdf (the lists)
    EKO check <case> <doc_id>      # structure, placeholders, measures, declared distances, the three versions, both lists -> out/review-notes-<doc_id>.md

Fix every hard failure in the chapters or the data, then build and check again; layout problems are fixed in the content (shorter table cells, smaller figure keys), because a hand edit of the DOCX is lost at the next build.
Keep `outline` and `status` as they are (`checks` only grows). At most three build–check cycles; what still fails goes to the user verbatim.

**Look at the document.** `check` passes documents with a blank client field, a wrong caption or a broken table, so convert pages and open them:

    pdftoppm -r 60 -png out/<doc_id>-s-rozpory.pdf work/pages/<doc_id>

Open at least the first page of each list (`out/rozpory.pdf`, `out/overeni.pdf`: every entry readable, no cut-off text), the title page, a page with a wide table (columns must not break words), a page with a figure, the measures chapter and the last page. Without PDF or poppler, say that this check did not run.

**Read the plain version.** `check` proves that the plain version has no marks and differs from the clean one only where a chapter gives a plain wording; it cannot tell whether the sentences still read well and stay true.
Read `out/<doc_id>-cisty-text.pdf` once (or `pdftotext` it) and look for: a sentence left broken by a deleted mark (`…: .`), a value, verdict or legal citation that now reads as established although its mark said it was not, a limit that is stated twice or not at all.
Fix it in the chapter with `[[ marked ==> plain ]]` (see `chapter-markup.md`), rebuild, check.

**Independent review.** The session that wrote the chapters reads them with the same assumptions, so one more pass in this context does not count as a review. Start the `eko-posudky:posudek-reviewer` agent once per document, after `check` passes
and the pages are fixed. Its message contains only paths (absolute, `${CLAUDE_PLUGIN_ROOT}` expanded): the case folder, the document id, and the files `references/quality-bar.md`, `references/writing-rules.md` and `references/legal-basis.md`; add the path to the matching
`references/types/<type>.md`. Give it no summary of your own conclusions. It returns a status line and numbered findings. Handle each: fix the chapter or data, or record it in `contradictions`/`known_gaps`; rebuild and check once more;
carry unresolved findings into the hand-over. When the agent cannot be started or the user asked for a quick draft, say that the independent review did not run.

## 6. Hand over

Copy the three versions of each document, both lists and the review notes to where the user wants them (default `out/`) and send the hand-over message from `SKILL.md`. `references/quality-bar.md` lists what a reviewer expects to find.
Typical missing inputs that change a result most: spring and summer survey, PD for the permit, visualisations, blocked data hosts. A DOCX above 10 MB is too large for most e-mail: tell the user and point to the PDF.
