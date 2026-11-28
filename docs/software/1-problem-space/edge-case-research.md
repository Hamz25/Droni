# Edge Case Research

> **Location:** `docs/software/1-problem-space/edge-case-research.md` · **Status:** Draft v0.1 · **Date:** 28 November 2026
>
> Collects the situations where things go wrong, for each use case in [use-cases.md](use-cases.md). The expected reactions are proposals until they are confirmed in the safety and failsafe ADR (software ADR 0006) and tested in the Stage 3 safety test.

## 1. Cases Already Defined in the Use Cases

### UC-01 Autonomous flight

| ID | Situation | Expected reaction (proposed) | Source |
|----|-----------|------------------------------|--------|
| EC-01 | Command is outside the geofence or the battery is too low | The drone stays on the ground and the operator is told the reason | UC-01 A1 |
| EC-02 | A new command arrives during flight | The safety layer validates it again and the drone follows it | UC-01 A2 |
| EC-03 | No free route to the target | The drone hovers, looks for another route for a limited time, then returns home | UC-01 A3 |
| EC-04 | A sensor fails or the model output is invalid | The safety layer rejects the output, the drone hovers and triggers a failsafe | UC-01 E2 |
| EC-05 | The command link is lost | The drone returns to launch | UC-01 E3 |
| EC-06 | The battery is low | The drone returns or lands | UC-01 E4 |

### UC-02 Scan crops and fertilize

| ID | Situation | Expected reaction (proposed) | Source |
|----|-----------|------------------------------|--------|
| EC-07 | Tank or battery low in the middle of the mission | The drone returns; after a refill or battery swap the mission resumes from the last completed zone | UC-02 A1 |
| EC-08 | A plant is not found at the expected position | The drone searches a short pattern, then skips the plant and logs it | UC-02 A2 |
| EC-09 | The hover is unstable (wind gust, shifting payload) | The pump stays off or turns off at once, and the drone holds or aborts | UC-02 E1 |
| EC-10 | A leak or no flow is detected | The pump turns off and the drone returns home | UC-02 E2 |
| EC-11 | The link is lost or danger is detected while spraying | Failsafe and the pump turns off | UC-02 E3 |

### UC-03 Manual backup

| ID | Situation | Expected reaction (proposed) | Source |
|----|-----------|------------------------------|--------|
| EC-12 | The system asks for a takeover and nobody responds | The drone hovers, then returns to launch after a set time | UC-03 A1 |
| EC-13 | The RC link is lost | The flight controller starts return to launch | UC-03 E1 |
| EC-14 | The RC link and the GPS are lost | The drone lands in place | UC-03 E2 |
| EC-15 | The battery is critical in any mode | The drone lands | UC-03 E3 |

## 2. Cases That Still Need Research

These come from the suggestions for improving the use cases. For each one, the research should find out how likely it is, how it is detected, and what the drone does.

| ID | Situation | Use case | Question to research | Expected reaction |
|----|-----------|----------|----------------------|-------------------|
| EC-16 | GPS loss | UC-01, UC-02, UC-03 | How is it detected, and can the drone still hover and land? | To be defined |
| EC-17 | Sun glare on the camera | UC-01, UC-02 | Does the model still see obstacles, and what does the distance sensor add? | To be defined |
| EC-18 | Dust or fog | UC-01, UC-02 | Which sensors keep working? | To be defined |
| EC-19 | Moving obstacles: people, animals, birds | UC-01 | How fast can the drone stop, and what is the minimum safe distance? | To be defined |
| EC-20 | Thin obstacles: wires, branches | UC-01, UC-02 | Which sensor can see them? | To be defined |
| EC-21 | A sensor stops sending data | UC-01 | Which sensors are critical, and which failures allow a safe landing? | To be defined |
| EC-22 | The camera is blocked | UC-01 | How does the safety layer detect unusual inputs? | To be defined |
| EC-23 | Greenhouse without GPS | UC-02 | Is visual navigation needed, and is it in scope? | To be defined |

## 3. Related Documents

- [use-cases.md](use-cases.md) for the use cases these cases belong to.
- [nfr.md](nfr.md) for the targets that the reactions must meet.
- Software ADR 0006 (safety and failsafe strategy), to be written in `docs/software/2-architecture/adr/`.