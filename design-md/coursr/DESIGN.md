Design direction: Editorial Stationery × Minimalist Study Planner
Reference: User-provided assignment tracker / study planner
image.
Purpose: Translate the visual language and information
architecture of the reference into an implementable design system for
an existing assignment-tracking application. This is an interpretation
of the reference, not a pixel-for-pixel recreation.

1. Design analysis
The reference combines the feeling of a carefully arranged paper planner
with the convenience of a digital task manager. Its character comes from
the contrast between expressive editorial typography, restrained
notebook-like surfaces, dark ink outlines, and cheerful pastel subject
colors.

The design should feel:
- Calm and organized, not sterile.
- Academic and stationery-inspired, not corporate.
- Playful through color and small details, not through excessive
  decoration.
- Highly readable and practical when the user is checking deadlines
  quickly.
- Consistent across the overview, calendar, assignments, subjects, and
  notes.
Core design principle
Make digital tasks feel like neatly arranged pieces of stationery.

Do not turn every component into a generic modern SaaS card. Use
paper-like surfaces, fine grid details, intentional borders, and a clear
typographic hierarchy to create the identity.
2. Visual identity
2.1 Color palette
Use a warm, low-contrast foundation. Pastels should identify subjects
and task categories, while dark ink provides structure and legibility.

  Token                     Suggested value Usage
  --color-sage                  #E5ECD8 Main app background
--color-paper                 #F8F6EC Main paper surfaces
--color-paper-white           #FFFDF6 Elevated paper surfaces
--color-ink                   #20251F Primary text and outlines
--color-muted-ink             #68705E Secondary text
--color-grid                  #D9DECF Subtle notebook grid
--color-yellow                #F7DF58 Highlight / priority
--color-pink                  #EF9BC0 Subject accent
--color-mint                  #9ADFC7 Subject accent
--color-orange                #F5A66B Subject accent
--color-blue                  #8CB9EF Subject accent
--color-lavender              #B9A8E5 Optional subject accent
--color-danger                #C95D4D Overdue and destructive states

Guidelines: - Keep the sage background as the recognizable environment
of the app. - Use ivory or warm-white paper for content areas. - Use
pastel colors as identifiers, not as large decorative backgrounds
everywhere. - Maintain dark text on pastel surfaces for contrast. -
Never rely on color alone to communicate status. Add text labels or
icons. - Avoid gradients, neon colors, and glossy effects.
2.2 Typography
Typography is one of the strongest parts of the reference. Pair a
distinctive serif display face with a neutral sans-serif interface face.

Display / editorial serif - Use an elegant high-contrast serif with
italic styles for page titles, large dates, and selected decorative
headings. - Suggested options: Cormorant Garamond, Playfair Display,
or DM Serif Display. - Use italic sparingly for expressive emphasis. -
Do not use the display face for dense task descriptions or small
controls.

Interface sans-serif - Use DM Sans, Inter, or a similar highly
readable sans-serif. - Use for buttons, labels, subject chips, task
titles, navigation, metadata, and form controls.

Typography hierarchy - Page title: 40--56 px desktop; 30--40 px
mobile, serif/italic where appropriate. - Large clock or date: 52--76 px
desktop; responsive on mobile. - Section heading: 18--24 px, sans-serif
semibold or serif depending on context. - Task title: 14--16 px,
sans-serif semibold. - Metadata: 11--13 px, sans-serif regular. -
Eyebrow label: 9--11 px, uppercase, letter spacing around 0.12em.

Use line-height that feels open and editorial. Avoid excessive font
weights and too many typefaces.
2.3 Borders, corners, and shadows
The reference uses strong dark outlines to make the interface feel
printed, cut out, or drawn on paper.
- Main cards: 2--3 px solid ink border.
- Small chips: 1.5--2 px solid ink border.
- Task cards: 2 px solid ink border.
- Corners: mostly 8--14 px; use slightly varied corner radii only when
  intentional.
- Buttons: clear outlined shape with a tactile appearance.
- Shadows: short, subtle offset shadows in a muted gray-green or ink
  tone.
- Avoid large blurred shadows, glassmorphism, and floating translucent
  panels.
The result should feel tactile, but never rough enough to reduce
readability.
2.4 Paper and grid texture
Use a very subtle square grid on selected paper surfaces, inspired by
graph notebooks.

Implementation: - Create the grid with CSS linear gradients or a
lightweight background asset. - Suggested grid spacing: 16--22 px. -
Keep grid lines extremely faint. - Apply the grid to selected panels,
calendar areas, or empty states---not every surface. - Ensure text and
controls remain visually dominant.

Do not use a heavy texture image that slows the application or makes the
interface noisy.
3. Layout and information architecture
The reference presents a phone-first planner with a compact daily
overview, task stack, subject selector, and bottom navigation. Adapt
this structure to the existing application's routing and features rather
than replacing working functionality.
3.1 Main application shell
Desktop - Use a centered content area with a comfortable maximum
width. - Keep a clear page header and consistent content alignment. -
Use a two-column layout when useful: - Primary column: today's overview
and assignment list. - Secondary column: calendar context, subject
filters, upcoming deadlines, or quick details. - Do not force every page
into two columns. Use the layout that best serves the content.

Tablet - Reduce the gap between columns. - Allow secondary panels to
move below the main content when space is limited. - Preserve readable
task-card widths.

Mobile - Prioritize the daily overview and assignment list. - Use a
single-column layout. - Keep primary actions reachable. - Use a bottom
navigation bar if consistent with the existing application. - Avoid
horizontal scrolling except for intentionally scrollable subject chips
or date strips.
3.2 Page header
Include: - Small uppercase context label, such as
ASSIGNMENT TRACKER · STUDY PLANNER. - Clear page title, such as
Today, My assignments, or Study planner. - Optional short
supporting line. - Date or current-day context when relevant.

Use the editorial serif for the main page title, but keep the rest of
the header simple.
3.3 Daily overview
The overview is the most important screen and should communicate the
user's current workload immediately.

Recommended order: 1. Greeting or page title and current date. 2. Large
clock/date treatment if it fits the product's purpose. 3. Compact weekly
date strip. 4. Priority or next-deadline highlight. 5. Assignment list
grouped by urgency or due date. 6. Secondary widgets such as subjects,
study progress, or upcoming classes.

Do not make the clock so large that it pushes useful assignments below
the fold. Treat it as a visual anchor, not the main function.
3.4 Weekly date strip
- Display abbreviated weekday and date.
- Highlight the selected day with a dark ink-filled tile and light
  text.
- Use muted text for inactive days.
- Make the selected state unmistakable.
- Allow horizontal scrolling on narrow screens.
- Provide accessible labels for each date.
3.5 Priority / next deadline panel
Use a distinctive yellow paper-like panel for the most relevant upcoming
assignment.

Show: - Subject code or subject name. - Assignment title. - Due date and
time. - Short urgency indicator. - A clear action to open the
assignment.

Only show one or a small number of priority items. Do not make every
task look urgent.
3.6 Assignment list
Task cards are the core visual component.

Each card should support: - Completion checkbox or circular status
control. - Subject chip. - Assignment title. - Due date/time or relative
due label. - Optional status such as OVERDUE, DUE TODAY, or
UPCOMING. - Optional secondary details when needed.

Visual treatment: - Use a pastel fill associated with the subject or
category. - Use a dark outline. - Keep text dark and readable. - Use
compact metadata and clear spacing. - Give overdue tasks a distinct
label; do not rely only on red. - Completed tasks should appear calmer,
with a clear completed state, but remain readable.

Avoid making cards excessively tall. The list should remain scannable.
3.7 Subject selector / subject management
The reference uses colorful subject chips as a visual index.
- Use compact rectangular chips with a dark outline.
- Each subject may have a consistent pastel color.
- Show the subject code or short name clearly.
- Provide a neutral All subjects option.
- Selected chips should have a distinct border, fill, or small
  indicator.
- Preserve subject colors consistently in filters, task cards,
  calendars, and legends.
- Include text labels so the subject is never identified by color
  alone.
3.8 Date and time controls
Use paper-like input surfaces with: - Small uppercase field labels. -
Large readable selected values. - Clear calendar or clock icon. -
Visible focus and error states. - Native date/time behavior where
possible.

Do not imitate a date picker visually at the expense of accessibility or
usability.
3.9 Bottom navigation
The reference includes five destinations: - Today - Week - Notes -
Subjects - Wallpaper

Treat these as reference destinations, not mandatory routes. Keep the
existing application's actual navigation and features. Map the visual
treatment to the routes that already exist.

Navigation behavior: - Use simple line icons and short labels. -
Highlight the active destination with a restrained pastel marker or
filled area. - Keep the navigation surface warm ivory with a subtle top
border. - Ensure labels remain readable on mobile. - Provide keyboard
focus and accessible names.
3.10 Quick-add action
- Use a circular dark-ink button with a plus icon.
- Position it where it does not cover task content or navigation.
- Provide a visible hover, focus, pressed, and disabled state.
- On mobile, account for safe-area insets.
- The action should open the existing create-assignment flow rather
  than introducing a new disconnected form.
4. Component design specifications
Assignment card
Structure 1. Completion control. 2. Subject chip. 3. Assignment
title. 4. Due information. 5. Optional status badge.

States - Default: pastel surface and ink outline. - Hover: slight
lift or subtle offset shadow. - Focus: visible high-contrast focus
ring. - Completed: checked control and muted visual treatment. -
Overdue: explicit overdue label and supporting accent. - Selected:
stronger outline or selected indicator.
Subject chip
- Compact rectangular shape.
- Pastel background.
- Dark border.
- Short uppercase code or concise subject label.
- Consistent color per subject across the app.
Status label
Use short, readable labels: - OVERDUE - DUE TODAY - DUE TOMORROW -
UPCOMING - COMPLETED

Status labels should be small but legible. Do not use tiny text that
becomes unreadable on mobile.
Buttons
Primary - Dark ink fill. - Warm-white text. - Strong outline or
tactile offset shadow. - Used for the main action.

Secondary - Paper or transparent fill. - Dark ink border and text.

Accent - Pastel yellow or another subject accent. - Use sparingly
for a high-priority action.

All buttons need hover, focus-visible, active, disabled, and loading
states.
Empty states
Keep empty states warm and encouraging: - Short heading. - One sentence
explaining what is empty. - One clear action. - Optional small
stationery-inspired illustration.

Do not fill empty states with excessive decorative objects.
5. Interaction and motion
Motion should feel subtle and tactile, like placing a paper card on a
desk.
- Hover: small elevation or 1--2 px movement.
- Press: slight compression.
- Checkbox: short, clear completion animation.
- Navigation: restrained color/fill transition.
- Dialogs and menus: quick fade/slide, without exaggerated bounce.
- Date selection: immediate visual feedback.
Guidelines: - Prefer 120--220 ms for small interface transitions. -
Respect prefers-reduced-motion. - Never make essential content depend
on animation. - Avoid parallax, excessive spring effects, and decorative
motion loops.
6. Responsive behavior
Desktop
- Use generous outer spacing.
- Keep the primary task list visually dominant.
- Use supporting panels only when they add useful context.
- Maintain a readable line length and consistent grid.
Tablet
- Allow cards and panels to wrap naturally.
- Keep subject filters scrollable if necessary.
- Reduce oversized typography before reducing text readability.
Mobile
- Single-column content.
- Compact date strip.
- Full-width task cards.
- Bottom navigation with safe-area padding.
- Quick-add action must not overlap the last task or navigation.
- Use touch targets around 44 × 44 px or larger.
- Keep key due information visible without opening each task.
7. Accessibility and usability
- Maintain sufficient contrast between text and pastel backgrounds.
- Do not use color as the only indicator of subject, urgency, or
  completion.
- Use semantic buttons, inputs, headings, and navigation landmarks.
- Ensure all controls work with keyboard navigation.
- Provide visible focus indicators.
- Add accessible names to icon-only buttons.
- Use clear labels for date/time inputs.
- Support reduced motion.
- Keep body text comfortably readable, especially on mobile.
- Make task completion and status understandable to screen-reader
  users.
8. Design tokens and implementation guidance
Suggested CSS token foundation:
:root {
  --color-sage: #E5ECD8;
  --color-paper: #F8F6EC;
  --color-paper-white: #FFFDF6;
  --color-ink: #20251F;
  --color-muted-ink: #68705E;
  --color-grid: #D9DECF;

  --color-yellow: #F7DF58;
  --color-pink: #EF9BC0;
  --color-mint: #9ADFC7;
  --color-orange: #F5A66B;
  --color-blue: #8CB9EF;
  --color-lavender: #B9A8E5;

  --border-strong: 2px solid var(--color-ink);
  --radius-card: 12px;
  --radius-control: 8px;

  --shadow-paper: 2px 3px 0 rgb(32 37 31 / 18%);

  --font-display: "Cormorant Garamond", Georgia, serif;
  --font-interface: "DM Sans", Inter, sans-serif;
}
Implementation requirements: - First inspect the existing codebase,
routing, components, and data models. - Reuse existing functionality and
business logic. - Do not remove working features just to match the
reference. - Build reusable components for task cards, subject chips,
status labels, date strips, and paper panels. - Keep subject colors in
one shared mapping so they remain consistent. - Keep design tokens
centralized. - Use CSS-generated grid textures instead of large
background images where practical. - Avoid adding dependencies unless
there is a clear need. - Do not hardcode sample assignments into
production views. - Ensure loading, empty, error, and populated states
are all designed.
9. What to avoid
Do not: - Turn the interface into a generic enterprise dashboard. - Use
glassmorphism, blur-heavy panels, neon gradients, or glossy effects. -
Make every card a different radius or random color. - Use pastel text on
pastel backgrounds with insufficient contrast. - Overuse decorative
stationery illustrations inside functional screens. - Use oversized
headings that hide the actual task list. - Replace existing application
features or navigation without checking the current implementation. -
Copy the reference's exact branding or logo. Create an original identity
using the same broad stationery-inspired design language.
10. Final design objective
The finished application should look like a thoughtfully designed
digital study planner: sage-green surroundings, warm paper surfaces,
subtle graph-paper details, expressive serif headings, clean sans-serif
utility text, dark ink outlines, and a controlled system of pastel
subject colors.

The overview must remain practical first. At a glance, users should
understand: 1. What day it is. 2. What they need to finish next. 3.
Which assignments are overdue or due soon. 4. Which subject each task
belongs to. 5. Where to go to manage their week, notes, and subjects.

Design keyword summary: Sage · Paper · Editorial · Graph Grid ·
Pastel Subjects · Ink Outlines · Tactile · Calm · Academic · Organized
