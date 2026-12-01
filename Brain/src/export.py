"""Export selected generation with normalization and parity evidence."""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
import numpy as np
from checkpoints import CheckpointStore, atomic_json, digest
from config import ENV_SCHEMA
from policy import Policy


def export_onnx(agent, path):
    import onnx
    from onnx import helper as h, numpy_helper as nh, TensorProto as T
    init = [nh.from_array(agent.obs_rms.mean.astype(np.float32), "mean"),
            nh.from_array(np.sqrt(agent.obs_rms.var+1e-8).astype(np.float32), "std"),
            nh.from_array(np.array(-10,np.float32), "low"), nh.from_array(np.array(10,np.float32), "high")]
    nodes = [h.make_node("Sub", ["observation","mean"],["centered"]),
             h.make_node("Div", ["centered","std"],["scaled"]),
             h.make_node("Clip", ["scaled","low","high"],["normalized"])]
    prev = "normalized"
    for i, layer in enumerate(agent.actor.layers):
        w,b = layer.get_weights()
        init.extend([nh.from_array(w,f"w{i}"),nh.from_array(b,f"b{i}")])
        nxt = "action" if i == len(agent.actor.layers)-1 else f"a{i}"
        nodes.extend([h.make_node("MatMul",[prev,f"w{i}"],[f"m{i}"]),
                      h.make_node("Add",[f"m{i}",f"b{i}"],[f"z{i}"]),
                      h.make_node("Tanh",[f"z{i}"],[nxt])])
        prev=nxt
    graph=h.make_graph(nodes,"DroniActor",[h.make_tensor_value_info("observation",T.FLOAT,[None,24])],
                       [h.make_tensor_value_info("action",T.FLOAT,[None,4])],init)
    model=h.make_model(graph,opset_imports=[h.make_opsetid("",13)],producer_name="Droni")
    model.ir_version=9
    onnx.checker.check_model(model)
    onnx.save(model,str(path))


def export_bundle(run, selector, target, with_onnx=False):
    from ppo_tf import PPOAgent
    path=CheckpointStore(run).resolve(selector)
    state=json.loads((path/"state.json").read_text())
    if state["env_schema"] != ENV_SCHEMA:
        raise ValueError("Environment version mismatch")
    agent=PPOAgent.load(path)
    target=Path(target)
    if target.exists():
        raise FileExistsError("Export target exists; use a new version directory")
    target.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".export-",dir=target.parent))
    try:
        arrays=dict(mean=agent.obs_rms.mean,var=agent.obs_rms.var)
        for i,layer in enumerate(agent.actor.layers):
            arrays[f"w{i}"],arrays[f"b{i}"]=layer.get_weights()
        np.savez(stage/"policy.npz",**arrays)
        if with_onnx:
            export_onnx(agent,stage/"policy.onnx")
        manifest=dict(bundle_schema=1,env_schema=ENV_SCHEMA,action="tanh4_direction_abs_speed",
                      obs_dim=24,act_dim=4,layers=len(agent.actor.layers),generation=path.name,
                      environment=state["provenance"]["config"]["environment"],
                      validation=state["validation"],flight_qualified=False,
                      sha256={p.name:digest(p) for p in stage.iterdir()})
        atomic_json(stage/"manifest.json",manifest)
        policy=Policy(stage)
        # Broad numerical probes + physically plausible center observation.
        probes=np.random.default_rng(42).normal(size=(128,24)).astype(np.float32)
        probes=np.concatenate([probes,np.zeros((1,24),np.float32),np.full((1,24),100,np.float32)])
        expected=np.array([agent.act(agent.obs_rms(x),True)[0] for x in probes])
        actual=np.array([policy.predict(x) for x in probes])
        error=float(np.max(np.abs(actual-expected)))
        np.testing.assert_allclose(actual,expected,atol=2e-5,rtol=2e-5)
        evidence={"probes":len(probes),"numpy_max_abs_error":error,"tolerance":2e-5}
        if with_onnx:
            import onnxruntime as ort
            options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
            session=ort.InferenceSession(str(stage/"policy.onnx"),sess_options=options,providers=["CPUExecutionProvider"])
            result=session.run(None,{"observation":probes})[0]
            np.testing.assert_allclose(result,expected,atol=2e-5,rtol=2e-5)
            evidence["onnx_max_abs_error"]=float(np.max(np.abs(result-expected)))
        atomic_json(stage/"parity.json",evidence)
        os.rename(stage,target)
        return evidence
    finally:
        if stage.exists(): shutil.rmtree(stage)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run",required=True)
    ap.add_argument("--checkpoint",default="best")
    ap.add_argument("--out",required=True)
    ap.add_argument("--onnx",action="store_true")
    args=ap.parse_args()
    print(json.dumps(export_bundle(args.run,args.checkpoint,args.out,args.onnx),indent=2))


if __name__=="__main__": main()
