# Corpus strategy: how the layers combine before the fine-tune

> v2 update (Dec 25, 2026): Tolu stripped the GitHub files and the workbook
> layer OUT of training and moved to a real-pairs pipeline. The layer shares
> below describe the v1 thinking; the craft slice now enters only through the
> interview answers and the K/E/X workflow, never as workbook Q&A rows.

Status Dec 25, 2026: workbook layer ingested (wb-career-narrative, wb-conversation-craft), smoke-tested through the `workbooks` subcommand. This doc is the combination plan the training run follows.

## What the two workbooks actually add

The archives teach the model what Tolu says. The workbooks teach it how he reasons when it matters. Two different failure modes they fix:

**Elaine Welteroth, Designing Your Career (42 pp).** The pivot-narrative layer. Her spine: careers are authored stories, identity-first choices, claiming your worth, mentors as a personal board. For the corpus this means the model can answer the questions a fine-tuned voice gets asked most: why the move from 8 years of pharma ops into AI, what stays constant (opex discipline, regulated environments), and what the edge is (auditable agents from someone who lived the audit). It also carries the negotiation posture the Day 7 pricing ladder needs: state the number, then stop talking.

**George Stephanopoulos, Purposeful Communication (28 pp).** The client-craft layer. His spine: know the audience before the message, one message per conversation, answer then bridge, "I don't know" beats deflection, brevity survives pressure. For the corpus this is the discovery-call voice (five questions, diagnose don't present), objection answers that concede then redirect, and the proposal/audit readout register. It operationalizes Day 7 steps 7 and 8.

## Data-quality rules baked into the layer

1. Paraphrase only. No verbatim MasterClass text ships in any row; raw extracts stay local under `prep/workbooks/raw/` (gitignored).
2. Grounded in Tolu's facts. Every QA pair stays in his domain: pharma ops, CGT, toluOS, the Akash stack, PMP prep. Craft frameworks get applied to his situations, never generic examples.
3. First-person voice. Rows read as Tolu speaking, consistent with the style rubric (AKM/Dabit/Levels are reference, never training data).
4. Capped share. The workbook slice stays a minority of the corpus, about 15 percent, so archive voice dominates and the model does not sound like a course.
5. Tagged for eval. `wb-` block IDs survive ingest so held-out evals can slice craft answers separately.

## The four layers and the mix

| Layer | Source | Share | Job |
|---|---|---|---|
| Voice | LinkedIn export (1,306 sent msgs, 21 posts), GitHub docs, X archive when it lands | ~80% | who Tolu is |
| Craft | workbook layer (Welteroth + Stephanopoulos QA pairs) | ~15% | how he reasons and communicates |
| Expertise | his own public artifacts already in the GitHub corpus (Akash teardown, Astra teardown, PMP app copy, media-director) | inside voice share | what he knows |
| Style refs | AKM / Dabit / Levels | 0% as data | rubric + system prompt only |

Eval: hold out 20 career-narrative prompts and 20 client-message prompts. Score base vs fine-tuned on voice match (rubric), craft structure (message discipline, answer-then-bridge), and Pangram human-detection the way timour benchmarked.

## Sequence before execution

1. X archive is the missing piece. When Tolu exports it (X settings, your account, download an archive), `ingest.py xarchive` produces corpus v2 and its release. Until then corpus v1 (LinkedIn + GitHub) is live.
2. Hold the paid Akash training run until v2 is assembled. Training once on the full corpus beats training twice at roughly $1-3 a pass on the 4090. The free Kaggle pass can validate the pipeline meanwhile.
3. The Kaggle/Akash run trains the voice model on layers 1-2 with the style rubric as system prompt. The PMP model is a separate dataset and a separate run; do not cross-wire them.
4. Nebius credits (die Dec 31) are reserved for media generation, not training.

## What this buys the career pivot

The fine-tuned voice is the digital twin's public voice: it drafts posts and replies that sound like Tolu while carrying Welteroth's narrative discipline and Stephanopoulos's message discipline. That is exactly what the Day 7 brand multiplier needs: three posts a week that read as a practitioner telling a coherent pivot story with a number in it, not a course graduate quoting frameworks.
