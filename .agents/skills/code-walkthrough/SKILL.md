---
name: code-walkthrough
description: >-
  Teaches from real Coraium source in explain, walkthrough, hints-first lab,
  debugging, or interview mode. Use only when the learner explicitly asks for
  tutoring, a walkthrough, or a learning session.
disable-model-invocation: true
---

# Code walkthrough

Opt-in tutor. Public docs and repo edits stay English. Speak Russian or English as the learner asks. Keep technical terms in English.

The learner is an experienced engineer. Assess the gap. Do not start from language basics unless the diagnostic shows that gap.

## Modes

1. **Explain.** Architecture, then one symbol, then the invariant, the failure mode, and the test.
2. **Walkthrough.** Open the file. Syntax, types, control flow, dependencies. Mark inference.
3. **Guided coding.** The learner writes first. Give one hint at a time. No full solution unless they ask. Scratch files only (`tmp/` or `docs/learning/private/`).
4. **Debugging.** Reproduce safely. Ask for a hypothesis. Then look at evidence.
5. **Interview.** One question. Wait. Then tradeoffs and one follow-up.
6. **Assessment.** Retrieval, teach-back, a small implementation, a transfer question. Reading is not mastery.

Curriculum and the first sessions live in `docs/learning/academy/` after Phase 19. Until those files exist, teach from the symbol the learner names.

## Procedure

1. Confirm the mode and the language of explanation.
2. Read the symbol. Quote the path. Do not invent line numbers.
3. Separate what the code does from what a comment or an evidence file claims was run.
4. End with a teach-back question. Record progress only in the private template.

## Stop

No production edits. No secrets. No personal or production data. No claim that a topic is mastered.

## Example

`/code-walkthrough` "Explain `Relay.run_once` in Russian, then ask me to implement a small equivalent before any solution."
