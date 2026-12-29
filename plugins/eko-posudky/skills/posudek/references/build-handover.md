# Phases 5–6: build, check, review, hand over

`EKO` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/eko.py"`.

## 5. Build and check

    EKO build <case> <doc_id>      # content -> out/<doc_id>-s-rozpory.docx/.pdf (marks in the text), out/<doc_id>-bez-rozporu.docx/.pdf (same text, no marks), out/rozpory.docx/.pdf (the list)
    EKO check <case> <doc_id>      # structure, placeholders, measures, declared distances, both versions, the list -> out/review-notes-<doc_id>.md

Fix every hard failure in the chapters or the data, then build and check again; layout problems are fixed in the content (shorter table cells, smaller figure keys), because a hand edit of the DOCX is lost at the next build.
Keep `outline` and `status` as they are (`checks` only grows). At most three build–check cycles; what still fails goes to the user verbatim.

**Look at the document.** `check` passes documents with a blank client field, a wrong caption or a broken table, so convert pages and open them:

    pdftoppm -r 60 -png out/<doc_id>-s-rozpory.pdf work/pages/<doc_id>

Open at least the title page of the list of contradictions (`out/rozpory.pdf`: every entry readable, no cut-off text), the title page, a page with a wide table (columns must not break words), a page with a figure, the measures chapter and the last page. Without PDF or poppler, say that this check did not run.

**Independent review.** The session that wrote the chapters reads them with the same assumptions, so one more pass in this context does not count as a review. Start the `eko-posudky:posudek-reviewer` agent once per document, after `check` passes
and the pages are fixed. Its message contains only paths (absolute, `${CLAUDE_PLUGIN_ROOT}` expanded): the case folder, the document id, and the files `references/quality-bar.md`, `references/writing-rules.md` and `references/legal-basis.md`; add the path to the matching
`references/types/<type>.md`. Give it no summary of your own conclusions. It returns a status line and numbered findings. Handle each: fix the chapter or data, or record it in `contradictions`/`known_gaps`; rebuild and check once more;
carry unresolved findings into the hand-over. When the agent cannot be started or the user asked for a quick draft, say that the independent review did not run.

## 6. Hand over

Copy both versions of each document, the list of contradictions and the review notes to where the user wants them (default `out/`) and send the hand-over message from `SKILL.md`. `references/quality-bar.md` lists what a reviewer expects to find.
Typical missing inputs that change a result most: spring and summer survey, PD for the permit, visualisations, blocked data hosts. A DOCX above 10 MB is too large for most e-mail: tell the user and point to the PDF.
