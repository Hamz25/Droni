"""Pure shadow safety checks. Does not arm, send MAVLink, or certify flight."""
from dataclasses import dataclass
import math
import numpy as np
from config import ENV_SCHEMA


def vector(value, n):
    x=np.asarray(value,dtype=np.float64)
    if x.shape != (n,) or not np.isfinite(x).all():
        raise ValueError(f"Expected {n} finite values")
    return x


def observation(snapshot):
    if snapshot["schema"] != ENV_SCHEMA or snapshot["frame"] != "ENU_WORLD":
        raise ValueError("Frame/schema mismatch")
    if len(snapshot["ranges_valid"]) != 8 or not all(v is True for v in snapshot["ranges_valid"]):
        raise ValueError("All eight calibrated ranges required")
    p=vector(snapshot["position_enu"],3)
    g=vector(snapshot["goal_enu"],3)
    v=vector(snapshot["velocity_enu"],3)
    rpy=vector(snapshot["rpy_enu"],3)
    omega=vector(snapshot["angular_velocity_world_enu"],3)
    last=vector(snapshot["last_action"],4)
    ranges=vector(snapshot["ranges_m"],8)
    if (ranges<0).any() or (np.abs(last)>1).any() or (np.abs(rpy)>math.pi).any():
        raise ValueError("Invalid range, action or attitude bounds")
    return np.concatenate([g-p,v,rpy,omega,last,np.clip(ranges/3.,0,1)]).astype(np.float32)


def action_to_velocity(action,speed_limit):
    a=vector(action,4)
    if (np.abs(a)>1+1e-6).any() or not math.isfinite(speed_limit) or speed_limit<=0:
        raise ValueError("Invalid bounded action/speed")
    a=np.clip(a,-1,1)
    norm=np.linalg.norm(a[:3])
    return np.zeros(3) if norm<1e-9 else a[:3]/norm*abs(a[3])*speed_limit


def enu_to_ned(velocity):
    e,n,u=vector(velocity,3)
    return np.array([n,e,-u])


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    velocity_enu: object = None


@dataclass(frozen=True)
class SafetyGate:
    max_speed: float = .3
    max_age_s: float = .15
    min_battery: float = .3
    horizontal_limit: float = 2.5
    min_z: float = .3
    max_z: float = 2.5
    clearance_m: float = .35
    horizon_s: float = 1.

    def check(self, action, snapshot, now_s):
        try:
            obs=observation(snapshot)
            if snapshot["manual_override"] is not False:
                return Decision(False,"manual_override")
            if snapshot["estimator_valid"] is not True:
                return Decision(False,"invalid_estimator")
            stamps=vector(snapshot["timestamps_s"],4) # state, ranges, goal, supervisor
            if not math.isfinite(now_s) or (stamps>now_s).any() or (now_s-stamps>self.max_age_s).any():
                return Decision(False,"stale_or_future_telemetry")
            battery=float(snapshot["battery_fraction"])
            if not math.isfinite(battery) or not self.min_battery <= battery <= 1:
                return Decision(False,"battery")
            if (np.abs(obs[6:8])>0.6).any():
                return Decision(False,"tilt")
            if min(snapshot["ranges_m"])<self.clearance_m:
                return Decision(False,"clearance")
            velocity=action_to_velocity(action,self.max_speed)
            pos=vector(snapshot["position_enu"],3)
            goal=vector(snapshot["goal_enu"],3)
            for point in (pos,goal,pos+velocity*self.horizon_s):
                if (np.abs(point[:2])>self.horizontal_limit).any() or not self.min_z <= point[2] <= self.max_z:
                    return Decision(False,"geofence")
            return Decision(True,"shadow_only",velocity)
        except (ValueError,TypeError,KeyError,OverflowError):
            return Decision(False,"invalid_contract")
