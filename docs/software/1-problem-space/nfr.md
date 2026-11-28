# Non-Functional Requirements

> **Location:** `docs/software/1-problem-space/nfr.md` · **Status:** Draft v0.1 · **Date:** 28 November 2026
>
> Measurable targets for the use cases in [use-cases.md](use-cases.md). Targets marked **Roadmap** come from the Stage 3 table of the roadmap. Targets marked **Proposed** are first suggestions and need a decision. A target can be changed through an ADR when there is a good reason.

## 1. Targets

### UC-01 Autonomous flight

| ID | Requirement | Target | Source | Status | Verified by |
|----|-------------|--------|--------|--------|-------------|
| NFR-01 | Mission success rate in simulation | At least 90% | Roadmap Stage 3 | Roadmap | Simulation runs in many random worlds |
| NFR-02 | Collisions | Fewer than 1 per 100 meters flown | Roadmap Stage 3 | Roadmap | Simulation runs |
| NFR-03 | Model speed on the target computer | At least 20 decisions per second (50 ms or less per decision) | Roadmap Stage 3 | Roadmap | Speed measurement on the companion computer |
| NFR-04 | Distance from the planned path | Under 1 meter on average | Roadmap Stage 3 | Roadmap | Simulation runs |
| NFR-05 | Model size | Small enough to run on the companion computer without overheating (number to be set) | Roadmap Stage 3 | Roadmap, needs a number | Measurement on the target computer |

### UC-02 Scan crops and fertilize

| ID | Requirement | Target | Source | Status | Verified by |
|----|-------------|--------|--------|--------|-------------|
| NFR-06 | Dose accuracy per plant | Within ±10% of the target dose | Use case proposal | Proposed | Pump calibration and spray tests |
| NFR-07 | Field coverage during a scan | At least 95% of the planned field area | Use case proposal | Proposed | Flight test with image logs |
| NFR-08 | Pump safety | The pump never runs outside a stable hover (100%) | Roadmap Step 6.4 rule | Roadmap, needs a number for "stable" | Simulation and flight tests |

### UC-03 Manual backup

| ID | Requirement | Target | Source | Status | Verified by |
|----|-------------|--------|--------|--------|-------------|
| NFR-09 | Time for the manual override to take effect | Under 1 second | Use case proposal | Proposed | Bench test and flight test |
| NFR-10 | Override check | Tested at the start of every flight test | Roadmap safety rules 2 and 8 | Roadmap | Pre-flight checklist |
| NFR-11 | Failsafe reliability | 100% of simulated link-loss and low-battery tests end in the specified failsafe | Roadmap Step 3.2 safety test | Proposed | Stage 3 safety test |

## 2. Hardware Limits That Affect the Software

These belong in `docs/hardware/1-requirements/nfr.md`. They are listed here because they limit the use cases.

| ID | Limit | Source |
|----|-------|--------|
| HW-NFR-A | Total motor thrust at least about twice the total weight of the drone, including the liquid tank | Roadmap Step 5.1, see [payload-and-thrust-check.md](../notes/payload-and-thrust-check.md) |

## 3. Next Steps

1. Give NFR-05 and the "stable hover" in NFR-08 a measurable number.
2. Confirm or change the proposed targets (NFR-06, NFR-07, NFR-09, NFR-11).
3. Link every target to a test in [rtm.md](../cross-cutting/traceability/rtm.md).