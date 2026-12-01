> Implementation note (2026-12-01): this document includes planned product behavior. Current scope and evidence are in docs/engineering/STATUS.md and TEST_REPORT.md; see ADRs 0002–0004 for the PPO baseline.

# Lifecycles

> **Location:** `docs/software/4-detailed-design/lifecycles.md` · **Status:** Draft v0.1 · **Date:** 28 November 2026
>
> The states the drone can be in and the events that move it between them, taken from UC-03 in [use-cases.md](../1-problem-space/use-cases.md). The mission lifecycle of Stage 6 (idle, take off, navigate, approach, hover, dispense, return home, land) is in the roadmap and should be added here when the detailed design starts.

## 1. Operating Modes (UC-03)

Any flying mode can end in a failsafe, and a human can always take over. The manual path never depends on the companion computer.

```mermaid
stateDiagram-v2
    [*] --> Autonomous : arm and start mission

    Autonomous --> TakeoverRequested : system asks for takeover
    TakeoverRequested --> Manual : operator takes over
    TakeoverRequested --> Failsafe : no response in time

    Autonomous --> Manual : operator flips mode switch, UC-03.1
    Manual --> Autonomous : resume after checks, UC-03.3
    Manual --> AssistedManual : mode switch
    AssistedManual --> Manual : mode switch

    Autonomous --> Failsafe : link lost or battery low
    Manual --> Failsafe : RC link lost or battery critical
    AssistedManual --> Failsafe : RC link lost or battery critical
    Failsafe --> [*] : landed

    note right of Autonomous
        Supervised autonomy is the same mode
        with the operator's hand on the
        override switch (first real flights)
    end note
    note right of Failsafe
        Return to launch, or land in place
        if returning is not safe
    end note
```

## 2. Transition Table

| From | Event | To | Source |
|------|-------|----|--------|
| Start | Arm and start mission | Autonomous | UC-01 |
| Autonomous | System asks for takeover (low model confidence, sensor fault, geofence close) | TakeoverRequested | UC-03 A1 |
| TakeoverRequested | Operator takes over | Manual | UC-03 A1 |
| TakeoverRequested | No response within the set time | Failsafe (return to launch) | UC-03 A1 |
| Autonomous | Operator flips the mode switch | Manual | UC-03.1 |
| Manual | Operator resumes after the sensor, link and battery checks | Autonomous | UC-03.3 |
| Manual | Operator selects assist | AssistedManual | UC-03 modes |
| AssistedManual | Operator selects manual | Manual | UC-03 modes |
| Autonomous | Link lost or battery low | Failsafe | UC-01 E3 and E4 |
| Manual, AssistedManual | RC link lost or battery critical | Failsafe | UC-03 E1 and E3 |
| Failsafe | Landed | End | UC-03.2 |

## 3. Rules

- The failsafe state is reached from every flying mode, so no mode can end without a defined reaction.
- Leaving the failsafe state is only possible by landing. Resuming autonomy from a failsafe is not allowed in this version.
- When the RC link and the GPS are both lost, the drone lands in place instead of returning (EC-14 in [edge-case-research.md](../1-problem-space/edge-case-research.md)).
- The reaction times are targets in [nfr.md](../1-problem-space/nfr.md) (NFR-09 and NFR-11).

## 4. Still to Decide

- Whether a failsafe can return to a manual mode when the link comes back. This decision belongs in software ADR 0006 (safety and failsafe strategy).
- How long the system waits for the operator in TakeoverRequested before it starts the return to launch.