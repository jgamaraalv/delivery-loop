<!-- Name this file per side: tasks.backend.md or tasks.frontend.md — always suffixed, even for
     single-side features, so every consumer parses one format. A cross-repo feature gets one
     tasks file per side; each side's delivery loop checks off only its own file.

     Split mixed acceptance criteria: a machine-checkable gate and a human-only verification
     never share one checkbox — seed siblings instead, the human one marked explicitly:

       - [ ] 5.2a Run the automated gates (tsc, lint, unit, E2E)
       - [ ] 5.2b Staging QA rehearsal (HUMAN: blocked until backend MR deploys)

     The loop closes every non-(HUMAN) checkbox its gates can verify; (HUMAN) boxes are ticked
     by the human and reported with their owner while open. When an architect seeds this file,
     ids here and in the design's build plan / task manifest are the same X.Y. -->

## 1. <!-- Task Group Name -->

- [ ] 1.1 <!-- Task description -->
- [ ] 1.2 <!-- Task description -->

## 2. <!-- Task Group Name -->

- [ ] 2.1 <!-- Task description -->
- [ ] 2.2 <!-- Task description -->

<!-- Review rounds and cross-side ripple are appended by the delivery loops as numbered
     R-sections — keep the same checkbox shape so tracking and the archive gate parse them:

## R1. Review round — MR #42

- [ ] R1.1 <triaged review point>

## R2. Ripple: <amendment summary> (triage pending)

- [ ] R2.1 Triage the amendment's impact on this side
-->
