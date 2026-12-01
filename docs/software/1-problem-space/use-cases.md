> Implementation note (2026-12-01): this document includes planned product behavior. Current scope and evidence are in docs/engineering/STATUS.md and TEST_REPORT.md; see ADRs 0002–0004 for the PPO baseline.

# Use Cases

> **Location:** `docs/software/1-problem-space/use-cases.md` · **Status:** Draft v0.1 · **Date:** 28 November 2026
>
> The diagrams are written in Mermaid. They render on GitHub, GitLab, VS Code (with a Mermaid preview extension) and Obsidian.

## Table of Contents

1. [Purpose and Scope](#1-purpose-and-scope)
2. [Use Case Overview](#2-use-case-overview)
3. [Actors](#3-actors)
4. [Use Case Diagram](#4-use-case-diagram)
5. [Use Case Specifications](#5-use-case-specifications)
6. [Prioritization](#6-prioritization)
7. [Open Questions](#7-open-questions)
8. [Related Documents](#8-related-documents)

---

## 1. Purpose and Scope

This document describes what the autonomous drone must do from the point of view of the people and systems that interact with it. It turns the three initial ideas into structured use cases that feed the requirements, the traceability matrix and the test plans.

**In scope:** autonomous flight driven by an AI model with obstacle avoidance; agricultural crop scanning and fertilizing; human-operated backup control.

**Out of scope for now** (roadmap, Stage 2): strong wind or rain, flying in a group with other drones, night flying, and anything that needs a perfect map.

**Design basis.** The roadmap uses Option B: the neural network decides where to go by producing velocity commands, and the flight controller (PX4 or ArduPilot) keeps the drone stable. Every use case below assumes this split.

---

## 2. Use Case Overview

The three primary use cases come from the initial list. Each one is split into supporting use cases that can be specified, built and tested on their own. `«include»` marks a step that is always part of the parent use case, and `«extend»` marks an optional or conditional addition.

### Primary use cases

| ID | Use case | Primary actor | Goal | Priority | Roadmap stage |
|----|----------|---------------|------|----------|---------------|
| UC-01 | Fly autonomously to a commanded target with obstacle avoidance | Operator | Reach a target and land safely without manual control | Must have | Stages 2 to 5 |
| UC-02 | Scan crops and fertilize | Farmer | Know the condition of the crops and treat only where needed | Should have | Stage 6 |
| UC-03 | Operate manually as a backup | Remote pilot | Keep the drone safe when autonomy fails or is not trusted | Must have | Stages 3 to 5, built in from the start |

### Supporting use cases

| ID | Use case | Relation | Actor |
|----|----------|----------|-------|
| UC-01.1 | Train and deploy the navigation model | Prerequisite of UC-01 | ML engineer |
| UC-01.2 | Send a command or mission | «include» in UC-01 | Operator |
| UC-01.3 | Avoid obstacles | «include» in UC-01 | Companion computer |
| UC-01.4 | Return home and land | «include» in UC-01 | Flight controller |
| UC-02.1 | Scan the field | «include» in UC-02 | Drone |
| UC-02.2 | Analyse crop health | «include» in UC-02 | Farmer, companion computer |
| UC-02.3 | Apply fertilizer | «extend» UC-02 (scan only is allowed) | Drone |
| UC-03.1 | Take over manually | «include» in UC-03 | Remote pilot |
| UC-03.2 | Trigger a failsafe | «extend» UC-01, UC-02 and UC-03 | Flight controller |
| UC-03.3 | Resume autonomy after a takeover | «extend» UC-03 | Remote pilot |

---

## 3. Actors

| Actor | Type | Role |
|-------|------|------|
| Operator (remote pilot) | Human, primary | Sends commands, supervises the flight and keeps the RC transmitter with the override and kill switch in hand |
| Farmer or agronomist | Human, primary | Defines fields and no-spray zones, reviews crop maps, approves treatment plans |
| ML engineer (developer) | Human | Builds, trains, validates and deploys the navigation and plant-detection models |
| Companion computer | System | Runs preprocessing, the neural network and the safety layer |
| Flight controller | System | Keeps the drone stable, executes setpoints, runs the failsafes |
| Sensors and payload | System | Camera, distance sensor, IMU, GPS, barometer, pump, flow sensor, tank level sensor |
| Aviation and spraying authority | External stakeholder | Sets the rules for flying and for spraying in the country of operation |

---

## 4. Use Case Diagram

Mermaid has no native use case diagram, so this one is drawn with a flowchart. Solid lines connect actors to use cases. Dashed arrows are `«include»` (the arrow points to the included use case) or `«extend»` (the arrow points to the base use case).

```mermaid
flowchart LR
    ML(["ML engineer"])
    OP(["Operator"])
    FA(["Farmer"])

    subgraph SYS["Autonomous drone system"]
        UC011(["UC-01.1 Train and deploy model"])
        UC01(["UC-01 Fly autonomously<br/>to a commanded target"])
        UC012(["UC-01.2 Send command or mission"])
        UC013(["UC-01.3 Avoid obstacles"])
        UC014(["UC-01.4 Return home and land"])

        UC03(["UC-03 Operate manually<br/>as a backup"])
        UC031(["UC-03.1 Take over manually"])
        UC032(["UC-03.2 Trigger a failsafe"])
        UC033(["UC-03.3 Resume autonomy"])

        UC02(["UC-02 Scan crops<br/>and fertilize"])
        UC021(["UC-02.1 Scan the field"])
        UC022(["UC-02.2 Analyse crop health"])
        UC023(["UC-02.3 Apply fertilizer"])
    end

    ML --- UC011
    OP --- UC01
    OP --- UC03
    FA --- UC02

    UC011 -.->|"prerequisite"| UC01
    UC01 -.->|"«include»"| UC012
    UC01 -.->|"«include»"| UC013
    UC01 -.->|"«include»"| UC014

    UC03 -.->|"«include»"| UC031
    UC032 -.->|"«extend»"| UC03
    UC033 -.->|"«extend»"| UC03
    UC032 -.->|"«extend»"| UC01
    UC032 -.->|"«extend»"| UC02

    UC02 -.->|"«include»"| UC021
    UC02 -.->|"«include»"| UC022
    UC023 -.->|"«extend»"| UC02
    UC02 -.->|"«include» (flies using UC-01)"| UC01

    classDef primary fill:#dbeafe,stroke:#2563eb,color:#111
    classDef actor fill:#fef9c3,stroke:#ca8a04,color:#111
    class UC01,UC02,UC03 primary
    class ML,OP,FA actor
```

---

## 5. Use Case Specifications

Measurable targets are collected in [nfr.md](nfr.md). Situations that go wrong are collected in [edge-case-research.md](edge-case-research.md). The message flows and mode changes are drawn in [sequence-flows.md](../4-detailed-design/sequence-flows.md) and [lifecycles.md](../4-detailed-design/lifecycles.md).

### UC-01 Fly autonomously to a commanded target

| Field | Description |
|-------|-------------|
| Goal | The drone takes off, flies to the target by itself, avoids obstacles on the way and lands safely. This is the base mission of the roadmap. |
| Primary actor | Operator |
| Supporting actors | Companion computer (AI and safety layer), flight controller, sensors, ML engineer (offline) |
| Preconditions | Pre-flight checklist completed; battery above the minimum level; GPS lock; geofence loaded; RC transmitter on and linked; model version has passed the simulation targets; flight area is open and clear of people |
| Trigger | The operator sends a command and arms the drone |
| Success postcondition | Drone landed and disarmed at the target; flight log saved |
| Failure postcondition | Drone in a known safe state (hovering, returning, landed or under manual control); event logged with the reason |

**Main flow**

1. The operator sends a high-level command (target coordinates or a named location) from the ground station (UC-01.2).
2. The system validates the command against the geofence, battery level and weather limits.
3. The drone takes off to the flying height.
4. Sensor data reaches the companion computer, and the neural network outputs forward, sideways and vertical velocity and yaw rate, at least 20 times per second.
5. The safety layer checks the limits and forwards the setpoints to the flight controller over MAVLink.
6. The drone detects obstacles and steers around them (UC-01.3).
7. The drone reaches the target and reports its arrival.
8. The drone lands and disarms, or returns home if commanded (UC-01.4).
9. The system saves the flight log.

**Alternative flows:** A1 command rejected, A2 new command during flight, A3 no free route to the target.
**Exceptions:** E1 operator takes over, E2 sensor failure or invalid model output, E3 command link lost, E4 battery low.
Expected reactions are in [edge-case-research.md](edge-case-research.md) (EC-01 to EC-06).

**Acceptance targets:** NFR-01 to NFR-05 in [nfr.md](nfr.md).

### UC-01.1 Train and deploy the navigation model

| Field | Description |
|-------|-------------|
| Goal | Produce a versioned model that flies the drone in simulation and later on the real drone |
| Primary actor | ML engineer |
| Preconditions | Simulator and flight stack running together; measurable targets written in [nfr.md](nfr.md) |
| Postcondition | A model that meets the targets is exported to ONNX, versioned and deployed to the companion computer; the previous version stays available for rollback |

**Main flow**

1. Build an expert planner in simulation that already knows the map.
2. Record training data in many randomized worlds.
3. Train the network with imitation learning, then fine-tune with reinforcement learning if needed.
4. Evaluate against the Stage 3 targets.
5. Export to ONNX, version the model and deploy it.
6. When real flights differ from the simulation, add real data and retrain (Stage 5).

**Rule:** only a model that meets the targets in simulation is deployed to the real drone.

### UC-02 Scan crops and fertilize

| Field | Description |
|-------|-------------|
| Goal | Find out where the crops need attention, then apply the right amount of fertilizer only where it is needed |
| Primary actor | Farmer (with the operator flying) |
| Supporting actors | Companion computer, flight controller, camera, pump and flow sensor, aviation and spraying authority |
| Preconditions | Field boundary and no-spray zones defined; geofence loaded; weather within limits; battery and tank level checked; weight and balance verified; local spraying rules checked; protective gear available when fertilizer is used |
| Trigger | The farmer requests a field survey or approves a treatment plan |
| Postcondition | Drone landed; images, crop map and treatment record saved (what was applied, where, how much); pump, tube and tank cleaned after fertilizer use |

**Main flow, phase A: scan (UC-02.1 and UC-02.2)**

1. The farmer draws the field boundary on a map and chooses the mission type.
2. The system plans a coverage path of parallel passes at a constant height above the crop.
3. The drone flies the path using UC-01 for navigation and obstacle avoidance, and captures geotagged images.
4. The images are processed into a crop health map and plant locations with a small vision model.
5. The system marks the zones that need treatment and proposes a dose for each zone.

**Main flow, phase B: fertilize (UC-02.3)**

6. The farmer reviews and approves the treatment plan.
7. The system checks battery, tank level, payload weight and balance.
8. The drone flies to the first target, approaches it and hovers stably at low height.
9. The pump turns on only while the hover is stable. The flow sensor measures the dose and the pump turns off when the dose is reached.
10. Before each next plant or zone, the drone checks the battery and the tank level.
11. When everything is done, or the tank or battery is low, the drone returns home and lands.
12. The system logs what was applied, where, when and how much.

**Alternative flows:** A1 tank or battery low (refill and resume), A2 plant not found, A3 scan only.
**Exceptions:** E1 unstable hover, E2 leak or no flow, E3 link lost or danger.
Expected reactions are in [edge-case-research.md](edge-case-research.md) (EC-07 to EC-11). The flow is drawn in [sequence-flows.md](../4-detailed-design/sequence-flows.md).

**Rules taken from the roadmap**

- The pump only runs while the drone hovers stably over a plant, and turns off immediately if anything goes wrong.
- Start with water, because mistakes are cheap, then move to fertilizer with careful dosing.
- Use the exact amount recommended for the plant, wear gloves and eye protection, clean the system after every use, and check the local spraying rules.

**Acceptance targets:** NFR-06 to NFR-08 in [nfr.md](nfr.md). The payload weight limit is explained in [payload-and-thrust-check.md](../notes/payload-and-thrust-check.md).

### UC-03 Operate manually as a backup

| Field | Description |
|-------|-------------|
| Goal | A human can take over at any moment and fly the drone without the AI, so the drone is never "AI or nothing" |
| Primary actor | Remote pilot (operator) |
| Supporting actors | Flight controller, RC transmitter and receiver, telemetry link |
| Preconditions | RC transmitter on, linked and tested before every flight; failsafe settings loaded |
| Trigger | The operator moves the mode switch, or the system asks for a takeover |
| Postcondition | Drone under human control or landed; the event and its reason are logged |

**Operating modes**

| Mode | Who flies | Role of the AI | When it is used |
|------|-----------|----------------|-----------------|
| Autonomous | AI sets velocity, flight controller stabilizes | Decides where to go | Normal missions (UC-01, UC-02) |
| Supervised autonomy | Same, with the operator's hand on the override switch | Decides where to go | First real flights (Stage 5 ladder, steps 5 and 6) |
| Assisted manual | Human flies with the sticks, flight controller stabilizes | Optional: brakes before obstacles | Tight areas, operator training |
| Manual | Human flies with the RC only | Disconnected | Backup when the AI fails or is not trusted |
| Failsafe | Flight controller | None | Return to launch or land automatically |

The transitions between modes are drawn in [lifecycles.md](../4-detailed-design/lifecycles.md).

**Main flow (takeover)**

1. The operator flips the mode switch on the RC transmitter (UC-03.1).
2. The flight controller ignores the AI setpoints and follows the RC inputs. Stabilization stays active.
3. The system tells the operator that manual mode is active.
4. The operator flies and lands the drone manually, or hands control back after the checks (UC-03.3).

**Alternative flows:** A1 the system asks for a takeover, A2 the operator resumes autonomy.
**Exceptions:** E1 RC link lost, E2 RC link and GPS lost, E3 battery critical, E4 kill switch as a last resort (it makes the drone fall).
Expected reactions are in [edge-case-research.md](edge-case-research.md) (EC-12 to EC-15).

**Key rule.** The manual path is independent of the companion computer. The RC receiver connects to the flight controller, so a crash or freeze of the AI cannot block manual control.

**Acceptance targets:** NFR-09 to NFR-11 in [nfr.md](nfr.md).

---

## 6. Prioritization

Initial estimates on a scale from 1 to 5 for value, technical risk and effort of each primary use case. These are judgment calls, not measurements. Review them and change them as you learn more.

| Use case | Value | Technical risk | Effort |
|----------|-------|----------------|--------|
| UC-01 Autonomous flight | 5 | 4 | 5 |
| UC-02 Crops and fertilizing | 4 | 4 | 4 |
| UC-03 Manual backup | 5 | 2 | 2 |

UC-03 offers the same value as UC-01 for less than half the effort. The chart plots value against effort (score divided by 5.5 so that no point sits on the border) and puts the technical risk in each label.

```mermaid
quadrantChart
    title Value versus effort of the primary use cases
    x-axis Low effort --> High effort
    y-axis Low value --> High value
    quadrant-1 Big bets
    quadrant-2 Do first
    quadrant-3 Fill in later
    quadrant-4 Question it
    UC-01 risk 4: [0.91, 0.91]
    UC-02 risk 4: [0.73, 0.73]
    UC-03 risk 2: [0.36, 0.91]
```

**Suggested delivery order:** UC-01 and UC-03 together, then UC-02 with water only, then UC-02 with fertilizer. Ideas for making the use cases better are in [use-case-improvement-suggestions.md](../notes/use-case-improvement-suggestions.md).

---

## 7. Open Questions

- What does "commands" mean in practice: coordinates, named missions or natural language?
- What is the target environment: outdoor field, garden, greenhouse? This decides GPS or visual navigation.
- What size is a typical field or plot, and how many plants per flight?
- Who is the operator: only you, or non-technical farmers? This shapes the ground station.
- What is the target weight class of the drone? It changes the regulatory category.
- Is the scan processed on board during the flight or on the ground after landing?

---

## 8. Related Documents

| Document | What it holds |
|----------|---------------|
| [domain-model.md](domain-model.md) | The concepts behind these use cases (class diagram) |
| [nfr.md](nfr.md) | Measurable targets for each use case |
| [edge-case-research.md](edge-case-research.md) | What goes wrong and how the drone reacts |
| [requirements-spec.md](requirements-spec.md) | Functional requirements, to be derived from the main flows (next step) |
| [sequence-flows.md](../4-detailed-design/sequence-flows.md) | Message flow of UC-01 and activity flow of UC-02 |
| [lifecycles.md](../4-detailed-design/lifecycles.md) | Operating modes of UC-03 |
| [rtm.md](../cross-cutting/traceability/rtm.md) | Use cases traced to the roadmap stages and requirements |
| [use-case-improvement-suggestions.md](../notes/use-case-improvement-suggestions.md) | Suggestions to make the use cases better |
| [payload-and-thrust-check.md](../notes/payload-and-thrust-check.md) | Design check for the weight of the liquid tank |