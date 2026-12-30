# YouTube Upload Kit Template

Use this template after exporting chapters with `scripts/export_chapters.py`.

## Title Formulas (choose 1)
- `<Product> Complete App Overview & <Demo Feature> Live Demo (<Language>)`
- `<Product> Full Training Guide | All Features + Live Demo (<Language>)`
- `<Product> Walkthrough: Setup, Features & Workflow (<Language>)`

## Description Template
```text
<1-2 sentence overview naming the app, key workflow, and target audience.>

📌 Topics Covered:
• <Feature 1>
• <Feature 2>
• <Feature 3>
• Live <Workflow> Demo

⏱️ Chapters:
<Paste validated output from scripts/export_chapters.py — must start at 00:00,
contain at least 3 chapters, ascending order, each >= 10 seconds.>

ℹ️ Note: <Call out any separate follow-up tutorials, prerequisites, or links.>

#<Product> #<Category> #<UseCase> #<LanguageTutorial>
```

## Tags (keep total under 500 characters)
`<Product>,<Product> tutorial,<Product> overview,<workflow>,<category>,<audience>,<language> tutorial`

## Thumbnail Direction
- **Layout:** Clean split frame — desktop dashboard on left, framed mobile
  screen on right.
- **Text (3–4 words max):** Bold short title + small top pill (`FULL GUIDE`) +
  language badge if non-English.

## YouTube Studio Checklist
- **Visibility:** `Unlisted` for internal onboarding/team training, or `Public`
  for discovery.
- **Audience:** `No, it's not made for kids` (for business/software tutorials).
- **Video Language:** Match the spoken voiceover language.
- **Category:** `Science & Technology` or `Howto & Style`.
- **Altered or Synthetic Content:** Usually `No` for simple TTS narration over
  real software recordings (disclose `Yes` only if mimicking a real person or
  depicting realistic altered events).
- **Cards & End Screen:** Link follow-up videos at verbal callouts and on the
  closing card.
- **Subtitles:** Optionally upload the original transcript as captions.

## Mandatory Privacy Check Before Going Public
Scan rendered frames (especially forms, branding tabs, downloads lists, and
mobile keyboards) for:
- Phone numbers / WhatsApp numbers
- Email addresses or keyboard autofill bars
- API keys, tokens, secret filenames, or order IDs
- Private customer names or documents

If any appear and the user wants a **Public** upload, blur those exact regions
before final export.
