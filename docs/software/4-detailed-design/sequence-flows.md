> Implementation note (2026-12-01): this document includes planned product behavior. Current scope and evidence are in docs/engineering/STATUS.md and TEST_REPORT.md; see ADRs 0002–0004 for the PPO baseline.

# Sequence Flows

> **Location:** `docs/software/4-detailed-design/sequence-flows.md` · **Status:** Draft v0.1 · **Date:** 28 November 2026
>
> Message and activity flows of the use cases in [use-cases.md](../1-problem-space/use-cases.md). The mission logic of Stage 6 (watering) is described in the roadmap and should be merged here when the detailed design starts.

## 1. Autonomous Flight (UC-01)

The messages between the operator, the companion computer, the neural network, the safety layer and the flight controller. Every command passes the safety layer before it reaches the flight controller. It follows the architecture of Stage 2 of the roadmap.

```mermaid
sequenceDiagram
    actor OP as Operator
    participant SE as Sensors
    participant CC as Companion computer
    participant NN as Neural network
    participant SL as Safety layer
    participant FC as Flight controller

    OP->>CC: Go to target
    CC->>CC: Check geofence, battery and weather limits
    CC->>FC: Arm and take off
    loop At least 20 decisions per second
        SE->>CC: Camera and distance data
        FC->>CC: Position, velocity, orientation
        CC->>NN: Synchronized inputs
        NN->>SL: Velocity command
        SL->>FC: Checked setpoint over MAVLink
    end
    CC-->>OP: Arrived at target
    CC->>FC: Land and disarm
    CC-->>OP: Flight log saved
    Note over FC: The flight controller keeps the drone stable at all times
```

| Step | Use case step | Requirement it supports |
|------|---------------|-------------------------|
| Go to target, check limits | UC-01 main flow 1 and 2 | EC-01 in [edge-case-research.md](../1-problem-space/edge-case-research.md) |
| Loop of five messages | UC-01 main flow 4 to 6 | NFR-03 (20 decisions per second) in [nfr.md](../1-problem-space/nfr.md) |
| Arrived, land, log saved | UC-01 main flow 7 to 9 | UC-01 postcondition |

## 2. Scan and Fertilize (UC-02)

The two phases of UC-02 and the decision points that keep the pump safe. If the hover is not stable, the pump stays off and the drone keeps trying to settle.

```mermaid
flowchart TD
    START(["Farmer requests a survey"]) --> A1

    subgraph PA["Phase A: scan (UC-02.1 and UC-02.2)"]
        A1["Farmer draws field boundary"] --> A2["Plan parallel coverage path"]
        A2 --> A3["Fly path using UC-01<br/>and capture geotagged images"]
        A3 --> A4["Build crop health map<br/>and mark zones to treat"]
    end

    A4 --> D1{"Treatment wanted?"}
    D1 -- "no: scan only" --> END1(["Scan complete, data saved"])
    D1 -- "yes" --> B1

    subgraph PB["Phase B: fertilize (UC-02.3)"]
        B1["Farmer approves treatment plan"] --> B2["Check battery, tank and balance"]
        B2 --> B3["Fly to zone and hover"]
        B3 --> D2{"Hover stable?"}
        D2 -- "no: pump stays off" --> B3
        D2 -- "yes" --> B4["Pump on until dose reached,<br/>then pump off and log dose"]
        B4 --> D3{"More zones, and<br/>battery and tank OK?"}
        D3 -- "yes" --> B3
        D3 -- "no" --> B5["Return home, land,<br/>save treatment record"]
    end

    B5 --> END2(["Mission complete"])

    classDef phaseA fill:#dcfce7,stroke:#16a34a,color:#111
    classDef phaseB fill:#fce7f3,stroke:#db2777,color:#111
    classDef gate fill:#fef9c3,stroke:#ca8a04,color:#111
    class A1,A2,A3,A4 phaseA
    class B1,B2,B3,B4,B5 phaseB
    class D1,D2,D3 gate
```

| Decision | Rule | Requirement it supports |
|----------|------|-------------------------|
| Treatment wanted? | Scan only is allowed (UC-02 A3) | UC-02.3 is an «extend» of UC-02 |
| Hover stable? | The pump never runs outside a stable hover | NFR-08 |
| More zones, and battery and tank OK? | Check before every next plant or zone; refill and resume (UC-02 A1) | EC-07 |

## 3. Still to Draw

- Takeover and resume between autonomous and manual flight (UC-03.1 and UC-03.3). The modes are in [lifecycles.md](lifecycles.md).
- Training and deployment of the model (UC-01.1).
- Failsafe sequence for link loss during spraying (EC-11).