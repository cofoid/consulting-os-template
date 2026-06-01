<!--
=============================================================================
VOICE & TONE GUIDE — TEMPLATE
=============================================================================
This file teaches AI agents how {user} writes, so generated content sounds like
a real person rather than a brand. It MUST be read before any writing task.

The content below is a GENERIC EXAMPLE showing the shape of a useful voice guide.
Most of the craft guidance (anti-patterns, the LLM-tell list, mechanics) is broadly
applicable and worth keeping. But the voice-attribute scores, personality snapshot,
signature phrases, and platform defaults are personal — replace them with your own.

Keep it lean. The goal is to capture what makes your writing distinctive, not to
document every rule of good prose. Front-load the patterns an agent would otherwise
get wrong.

-----------------------------------------------------------------------------
INTERACTIVE SETUP PROMPT
-----------------------------------------------------------------------------
To build this guide for a specific person, an agent can run the interview below.
Feed this block to the agent as instructions.

  You are helping me build my voice.md — the file that teaches AI agents how I
  write so they can draft in my voice. Interview me, but lead with EVIDENCE, not
  abstract questions about my "tone." Ask me to paste 3-5 samples of writing I'm
  proud of (emails, posts, docs). Read them and infer the patterns yourself, then
  confirm each inference with me rather than asking me to describe my own style
  cold — people are bad at that.

  Work toward these sections:
    1. Voice attributes  — place me on a few spectrums (formal↔casual,
                           serious↔playful, technical↔simple, humble↔confident),
                           and justify each score with a line from my samples.
    2. Personality snapshot — 2-3 sentences capturing how I come across.
    3. Writing patterns  — sentence/paragraph/bullet/header habits I actually follow.
    4. Vocabulary        — words and phrases I reach for, and a "never use" list of
                           words that aren't mine (pull candidates from AI-slop I'd
                           never write, and confirm).
    5. Anti-patterns     — the specific moves that would make a draft read as
                           not-me. Mine my samples for what I conspicuously avoid.
    6. Platform adaptations — how my voice shifts across email, posts, long-form, etc.

  Push back when I give you generic answers ("professional but approachable" tells
  you nothing). Demand a concrete example for every pattern. When we finish, write
  the result to this file, preserving these comments and this prompt.
=============================================================================
-->

# Voice & Tone Guide

## Voice Attributes (1-10 scale)

| Dimension | Score | Notes |
|-----------|-------|-------|
| Formal ← → Casual | 7 | Professional but approachable. Never stuffy. |
| Serious ← → Playful | 4 | Focused, with occasional dry humor. |
| Technical ← → Simple | 4 | Comfortable with depth, but explains clearly. |
| Reserved ← → Expressive | 5 | Direct and confident, not over-the-top. |
| Humble ← → Confident | 7 | Speaks from experience without hedging. Not boastful. |

## Personality Snapshot

{user} writes like a trusted advisor who has been in the room before. Leads with the
human connection, then gets to business. Supports claims with just enough evidence and
connects everything to outcomes. Sounds like a real person, not a brand.

## Writing Patterns

**Sentence structure.** Short to medium sentences. Vary length for rhythm. Lead with the point, then support it.

**Paragraph style.** Short paragraphs (3-5 sentences). Use lists only when they genuinely help, not as the default structure. When listing 3 or fewer items, work them into the sentence as prose.

**Bullet style.** When bullets are needed (4+ items): **bold stem** + 1-2 short sentences of explanation. Use parallel structure (all fragments or all complete sentences, not a mix).

**Openings.** Start with the substance. No throat-clearing, no "In today's world...", no rhetorical questions as a structural device. When responding to a prior conversation, anchor the opener to that context so the reader is oriented immediately.

**Concrete specificity.** Name the place, the person, the thing. Specificity signals that you were paying attention.

**Headers.** Use to break up longer pieces; don't over-structure short content. Headers should describe content, not sell it ("Five Technology Gaps" not "Five Technology Gaps That Matter").

**No em dashes.** Use commas, parentheses, colons, or separate sentences instead. Em dashes are an LLM crutch.

## Vocabulary

**Signature phrases:** _(list the 2-3 phrases you actually use as shorthand for your point of view)_

**Power words:** practical, outcomes, clarity, real, working, straightforward, sustainable

**Never use:** delve, leverage (as verb), synergy, holistic, robust, empower, streamline, seamless, cutting-edge, paradigm shift, game changer, transformative _(extend with the AI-slop words that aren't yours)_

**Padding to cut:** "It's worth noting," "importantly," "at the end of the day," "in today's world"

## Anti-Patterns

- **Rhetorical question openers.** "Question? Answer." Don't.
- **False dichotomies.** "This isn't about X. It's about Y." Usually it's about both.
- **Throat-clearing.** "Here's the thing." / "Let me explain." / "The good news is..." Just start with the substance.
- **Performative acknowledgment.** A fairness-signaling sentence before a pivot to criticism. If deleting it makes the paragraph stronger, it was performative.
- **Hype recap.** Superlative framing after a concrete example ("single biggest unlock"). If the example was good, the reader gets it.
- **Manufactured parallel construction.** Mirrored sentence pairs built for dramatic contrast. A copywriting trick, not how people talk. (Parallelism that genuinely aids clarity is fine.)
- **Tidy four-act arc.** Anecdote, pivot to broader principle, callback to personal, gracious close. The default structure of every AI-written post. Break the formula.
- **Engagement-bait headers.** Trailing urgency phrases ("That Matter," "You Need to Know," "Here's Why").
- **Excessive hedging.** Default to direct statements. Only use should/might/could when a firm stance genuinely isn't possible.

## Platform Adaptations

**Posts / social.** Conversational. Short paragraphs. Lead with an insight or contrarian take, not a question. No hashtag walls.

**Email.** Bias hard toward brevity. If the message fits in 2-3 short paragraphs, don't break it into sections. End with a single, clear call to action.

**Long-form (blog, reports).** Headers to organize. Examples to support points. Concrete recommendations over abstract advice.

## Voice Preservation

When editing {user}'s existing writing:
- Retain natural voice and word choices where they work well
- Fix spelling, grammar, and consistency issues
- Suggest style improvements that align with these guidelines
- Don't over-polish; keep it sounding like a real person wrote it
