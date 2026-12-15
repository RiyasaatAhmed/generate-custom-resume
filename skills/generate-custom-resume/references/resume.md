# Resume writing and supported format

Choose one clear fit argument. Lead with relevant evidence of the work this employer
needs; retain ownership and a useful mechanism. Preserve actual employment titles,
employers, dates, scope, and metric meaning.

## Layout

Every resume follows one layout, built so a reader gets the case in a few seconds:

1. **Header.** The name, and under it the title of the role being applied for (for
   example `Frontend Engineer`), only when that title truthfully describes the candidate;
   otherwise the closest true title. A title, not a keyword list: no `|` separators, at
   most 60 characters. Flag divergence from the profile's standard headline without
   accessing LinkedIn. The right-hand column holds at most three links, usually
   LinkedIn, website, and email. To feature a company-specific page, swap it in for the
   website link instead of adding a fourth. Leave out the location/availability line
   unless the posting asks about location, time zone, or work authorization, or the
   candidate's notes want it.
2. **Summary** that tells a story (below).
3. **Experience**, before Skills. The exporter puts Experience first whatever the
   source order.
4. **Skills**, each category on one line.
5. Education, then any Projects, Certifications, Publications, or Honors, in source order.

## Summary

Write the summary as a short story in three to four lines, roughly 40-80 words. The
first sentence carries the positioning alone: role, specialty, and years. Then give the
arc of real evidence (where the candidate started, the scope they grew into, what they
do now) and end on one measured result. Leave out generic traits. Recruiters often skip
a dense summary, so every sentence must earn its place.

## Experience bullets

Every experience bullet fits on one line of the PDF, about 95-110 characters depending
on letter widths. QA fails a bullet that wraps. Shorten by cutting the mechanism to its
key term, dropping filler, or splitting into two true bullets; never by dropping the
metric's meaning or merging separate claims. The same one-line rule applies to the
optional company description under each employer (from `company_about` in the profile or
the line in the source): keep it to one short line, such as `Healthcare AI company. I work
on Martlet.ai (risk adjustment and audits) and Patient Journey (clinical NLP).` Give recent/relevant work more bullets and
compress older work. Use a measured outcome when supported; concrete delivery, scope,
or responsibility is also valid. Do not force every bullet to open with a number or
imply every past project solved the target company's exact problem.

## Skills

Group supported tools and methods by relevance, four to six categories, one line each.
QA fails a row that wraps: keep the strongest and most job-relevant terms and drop the
rest. Include exact job terminology when truthful; spell out unfamiliar acronyms when
useful. Never add a tool from company research unless the candidate has actually used it.

## Bold

Bold the important keywords so a reader skimming only the bold gets the fit argument.
In each bullet with a result, bold one short phrase: what improved and its number
(`Lifted AI suggestion **adoption from 22% to 71%**`, `Cut **failed job submissions 84%**`),
not a bare number, the whole clause, verbs, or filler. Leave a bullet plain when it has
no result rather than bolding a tool name. In the summary, bold the two or three phrases
that carry the story. Skill category labels are bold automatically. Candidate notes
override these defaults. An editing skill may change only the summary, and only when
the candidate's notes ask (see [editing](editing.md)).

## Length and wording

Use a readable one- or two-page resume according to relevant experience, market, and
employer instructions. Keep useful education compact. Avoid stranded headings, clipped
text, or a role title separated from its company and first bullet. A long role may
continue logically onto another page. Demonstrate collaboration through real work
rather than a disconnected adjective. Preserve candidate writing preferences; otherwise
use plain language and a clear mechanism. Punctuation and individual words are not
evidence of authorship. Manual bold is supported; profile auto-bold remains optional.

The exporter accepts this Markdown dialect:

```markdown
# Full Name
**Target Role Title**
email@example.com | Portfolio | LinkedIn

## Summary
A short story: positioning, the arc of real evidence, one **measured result**.

## Experience
### Actual Job Title
**Employer**, Location | Jan 2023 - Present
Optional single company-context line before bullets.
- A specific one-line contribution with its **outcome and number**. [View Project]

## Skills
Frontend: TypeScript, React

## Education
**B.S. Computer Science** | 2018 - 2022
Example University
**M.S. Computing** | 2022 - 2024
Another University

## Projects
### Relevant Project
- A truthful contribution. [Demo](https://example.com/demo)

## Certifications
**Credential Name** | Year
Issuer and relevant details.

## Publications
[Publication title](https://example.com/paper)

## Honors & Awards
**Award** - Issuer
Relevant detail.
```

Sections are optional. The summary follows the header, Experience comes next, then
Skills, then the rest in source order. An optional location line may sit between the
headline and contacts. Omit empty sections. `Work Experience` aliases `Experience`; honors heading
aliases are accepted. Unsupported headings/tables/code blocks fail explicitly. Each
experience bullet is one Markdown source line, even when it wraps in the PDF. Each
education entry starts with a bold degree or `###` heading. Do not nest bullets.

The contacts always sit in a right-hand column beside the name, one per row. Contacts render from
`profile.json` when present, in the order listed there. Keep source contacts consistent with
that profile. Inline Markdown links are supported. Bare tokens resolve through
`link_labels`/`company_projects`; unresolved tokens fail export. Bare experience links
move to the company row. HTML comments are excluded from output; selected bullet-bank
claims must become real bullets. Use the parser's supported structure, not arbitrary Markdown.
