# Domain Model

> **Location:** `docs/software/1-problem-space/domain-model.md` · **Status:** Draft v0.1 · **Date:** 28 November 2026
>
> Starting point derived from [use-cases.md](use-cases.md). The attributes are first proposals and change as the requirements are written.

## 1. Class Diagram

The main concepts of the system and how they relate. The filled diamond marks the four parts the drone is made of.

```mermaid
classDiagram
    class Command {
        +kind
        +target
        +validated
    }
    class Mission {
        +type
        +state
        +flightLog
    }
    class Field {
        +boundary
        +noSprayZones
        +cropHealthMap
    }
    class Sensor {
        +type
        +updateRate
        +accuracy
    }
    class Drone {
        +mode
        +batteryLevel
        +position
    }
    class Payload {
        +tankLevel
        +flowRate
        +pumpState
    }
    class NavigationModel {
        +version
        +onnxExport
        +decisionsPerSecond
    }
    class SafetyLayer {
        +geofence
        +speedLimit
        +batteryLimit
    }
    class FlightMode {
        <<enumeration>>
        Autonomous
        SupervisedAutonomy
        AssistedManual
        Manual
        Failsafe
    }

    Mission "1" -- "1..*" Command : is made of
    Mission "1" -- "0..1" Field : covers
    Mission "*" -- "1" Drone : is flown by
    Drone *-- "1..*" Sensor : has
    Drone *-- "0..1" Payload : carries
    Drone *-- "1" NavigationModel : runs
    Drone *-- "1" SafetyLayer : is protected by
    Drone -- "1" FlightMode : is in
```

## 2. Glossary

| Concept | Meaning | Used in |
|---------|---------|---------|
| Command | A high-level instruction from the operator, for example go to a target, hold or return home | UC-01, UC-01.2 |
| Mission | One job for the drone: a flight, a scan or a treatment. It is made of commands and flown by one drone | UC-01, UC-02 |
| Field | The area to scan and treat, with its boundary, no-spray zones and the crop health map | UC-02 |
| Drone | The vehicle, with its current mode, battery level and position | All |
| Sensor | Camera, distance sensor, IMU, GPS or barometer that feeds the companion computer or the flight controller | UC-01, UC-02 |
| Payload | The liquid tank, pump and flow sensor used for watering or fertilizing | UC-02.3 |
| NavigationModel | The neural network that turns sensor data into velocity commands, exported to ONNX | UC-01, UC-01.1 |
| SafetyLayer | The deterministic checks (geofence, speed limit, battery limit) between the neural network and the flight controller | UC-01, UC-03 |
| FlightMode | The five operating modes of the drone, see [lifecycles.md](../4-detailed-design/lifecycles.md) | UC-03 |

## 3. Related Documents

- [use-cases.md](use-cases.md) for the use cases that use these concepts.
- [aggregate-model.md](../3-high-level-design/aggregate-model.md) for the grouping of these concepts into aggregates (later step).
- [erd.md](../4-detailed-design/erd.md) for the data structures (later step).