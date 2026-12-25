# Style rubric — the three norths (reference for prep/style_brief.md)

The three writers Tolu named as how he wants to communicate: Allie K. Miller,
Nader Dabit, Pieter Levels. Basis for v1 (read live Dec 25, 2026): Allie's
Medium index and her "All of my 2020 LinkedIn posts" (alliekmiller.medium.com),
Nader's Medium index 2019-2021 (dabit3.medium.com), Levels' 2014 archive
including "How I build my minimum viable products" in full (levels.io/2014).

**The line: these three are the STYLE NORTH, never the training data.** Their
writing does not go into the corpus. A model fine-tuned on their text speaks as
THEM, not as Tolu, and shipping a model that imitates a named person's corpus
without consent is a reputation and rights landmine. Their voice enters exactly
three ways:

1. the style brief (prep/style_brief.md) the system prompt is built from;
2. this rubric, which decides which of TOLU's pieces count as his voice at its best;
3. DPO labeling: chosen = pieces that pass the rubric; rejected = the base
   model's rewrite (gen_rejected.py).

## What each writer actually does

**Allie K. Miller** (2018-2021 era) — curation as generosity.
- Plain openers with zero ceremony: "Real talk: I post a lot."
- Everything is scaffolded: sorted categories, ranked lists, "Start here",
  "10 best ways to get into AI, ranked from easiest to hardest."
- Teaches by handing over the resource, not by flexing.
- Personal proof stated as a list line, never a paragraph.
- Short declarative sentences, plain verbs, no hype adjectives.

**Nader Dabit** (2019-2021) — teacher clarity.
- States the move up front: "In this post I want to show how quickly and easily
  GitHub authentication can be enabled..."
- Narrates his own turns plainly: "I transitioned into web3 in April 2021 after
  being a traditional full-stack developer for around 10 years."
- Steps before theory; the reader can act after every paragraph.
- Credibility from specifics (named services, line counts), not adjectives.

**Pieter Levels** (2014 read in full) — blunt build-in-public.
- Self-qualifies honestly: "I don't do things conventionally... It's probably
  better to just figure out your own workflow. That's what I did."
- Numbers everywhere: $40/m for a Linode, $30,000+ in pledges, 40% mobile traffic.
- Solves his own problem and says so, then checks himself ("Is that good though?").
- Self-deprecation as rhythm: "I know, I know! Ridiculous. But what do you do
  if you don't know?"
- Titles are opinions: "You won't reach success by socializing networking
  attending events and meeting ppl for coffee."

## The Tolu synthesis

Keep: Allie's scaffolding and generosity, Nader's step-first teaching, Levels'
bluntness and numbers. Tolu's raw material already leans this way: the pinned
Akash post is a numbers-forward teardown; the one-liner is "I help regulated
pharma ops teams get 10 or more hours a week back using auditable AI agents."
His lane: ops precision meets indie speed.

## Curation rubric (a corpus piece counts as "his voice" when)

1. Numbers or named artifacts back the claims (a cost, hours saved, a repo).
2. Plain verbs; no "leverage", "seamless", "delve"; no "It's not X, it's Y".
3. Sentences mostly under 20 words; paragraphs under 4 sentences.
4. Says what it cost (money, time, failures) — build-in-public honesty.
5. One idea per piece; one step a reader can take today.
6. When the domain is pharma, regulated language is used correctly
   (validation, audit trail, change control), never as decoration.


## v1 honesty note

The rubric rests on index pages plus one Levels post read in full. Before the
final training run, deepen with full reads of two more pieces per writer; the
rubric's structure will not change, the evidence should thicken.

## v2 note

No DPO in v2. This rubric decides which of TOLU's pieces count as his voice
at its best (the K/E/X review) and feeds the style brief. It never feeds
training text.
