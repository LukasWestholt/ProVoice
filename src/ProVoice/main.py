# =========================================
# file: main.py
#   python main.py participantid=001 environment=city secondary_task=none functionname="Adjust seat positioning" modeltype=combined state_model=xlstm w_fcd=0.7
#   python main.py participantid=001 environment=city secondary_task=none functionname="Adjust seat positioning" modeltype=state state_model=xlstm
#   python main.py participantid=001 environment=city secondary_task=none functionname="Adjust seat positioning" modeltype=fcd
# =========================================Adjust in-car temperature
from __future__ import annotations
import sys
import time
from ProVoice.data_collector import DataCollector
from ProVoice.logger import Logger
from ProVoice.decision_engine import (
    CombinedFusionStrategy,
    XGBoostLoAStrategy,
    StateLevelsLoAStrategy,
    StateXLSTMLoAStrategy,
)
from ProVoice.provoice_actuator import ProVoiceActuator
import ProVoice.webui.app as dashboard

# import ProVoice.logo as logo

# logo.print_mech()
# fallback: LoA0
class LoAZeroFallback:
    def __init__(self, reason: str = "fallback LoA0"):
        self.reason = reason

    def decide(self, data: dict) -> dict:
        return {
            "action": "manual_control",
            "level": "low",
            "LoA": 0,
            "message": self.reason,
            "probs": [1.0, 0.0, 0.0, 0.0, 0.0],
            "fallback": True,
        }


def _parse_kv_argv(argv):
    out = {}
    for tok in argv[1:]:
        tok = tok.strip().strip(",")
        if not tok or "=" not in tok:
            continue
        k, v = tok.split("=", 1)
        out[k.strip().lower()] = v.strip()
    return out

def main():
    args = _parse_kv_argv(sys.argv)
    participantid = args.get("participantid", "")
    environment = args.get("environment", "")
    secondary_task = args.get("secondary_task", "")
    functionname = args.get("functionname", "Adjust seat positioning")
    emotion = args.get("emotion", args.get("affect", ""))
    modeltype = args.get("modeltype", "combined").lower()  # fcd | state | combined
    state_model = args.get("state_model", args.get("statemodel", "classic")).lower()
    w_fcd = float(args.get("w_fcd", "0.5"))
    window_sz = int(args.get("window", "256"))

    logger = Logger(raw_data_file="data/raw_data.jsonl", processed_data_file="data/decisions.csv")
    strategy = None
    fcd_engine = None
    state_engine = None

    # --- FCD only ---
    if modeltype == "fcd":
        try:
            fcd_engine = XGBoostLoAStrategy(
                model_path="trained_models/fcd_levels.pkl",
                default_function=functionname,
                conservative=True,
            )
            strategy = fcd_engine
        except Exception as e:
            print("[main] FCD load error:", e)
            strategy = LoAZeroFallback("FCD model load error → LoA0")

    elif modeltype == "collection":
        try:
            fcd_engine = XGBoostLoAStrategy(
                model_path="trained_models/fcd_levels.pkl",
                default_function=functionname,
                conservative=True,
            )
            strategy = fcd_engine
        except Exception as e:
            print("[main] FCD load error:", e)
            strategy = LoAZeroFallback("FCD model load error → LoA0")
    # STATE only
    elif modeltype == "state":
        try:
            if state_model == "xlstm":
                state_engine = StateXLSTMLoAStrategy(
                    model_path="trained_models/state_xlstm.pt",
                    default_function=functionname,
                    window=window_sz,
                    fcd_fallback=None,
                )
            else:
                state_engine = StateLevelsLoAStrategy(
                    model_path="trained_models/state_levels.pkl",
                    default_function=functionname,
                    conservative=True,
                    prob_threshold=0.0,
                    fcd_fallback=None,
                )
            strategy = state_engine
        except Exception as e:
            print("[main] STATE load error:", e)
            strategy = LoAZeroFallback("STATE model load error → LoA0")

    # COMBINED (fusion of FCD + State)
    else:
        # FCD
        try:
            fcd_engine = XGBoostLoAStrategy(
                model_path="trained_models/fcd_levels.pkl",
                default_function=functionname,
                conservative=True,
            )
        except Exception as e:
            print("[main] FCD load error:", e)
            fcd_engine = LoAZeroFallback("FCD model load error → LoA0")
        # STATE
        try:
            if state_model == "xlstm":
                state_engine = StateXLSTMLoAStrategy(
                    model_path="trained_models/state_xlstm.pt",
                    default_function=functionname,
                    window=window_sz,
                    fcd_fallback=None,
                )
            else:
                state_engine = StateLevelsLoAStrategy(
                    model_path="trained_models/state_levels.pkl",
                    default_function=functionname,
                    conservative=True,
                    prob_threshold=0.0,
                    fcd_fallback=None,
                )
        except Exception as e:
            print("[main] STATE load error:", e)
            state_engine = LoAZeroFallback("STATE model load error → LoA0")

        try:
            strategy = CombinedFusionStrategy(
                fcd_strategy=fcd_engine,
                state_strategy=state_engine,
                w_fcd=w_fcd,
                conservative=True,
            )
        except Exception as e:
            print("[main] Combined init error:", e)
            strategy = fcd_engine if fcd_engine is not None else LoAZeroFallback("Combined init error → LoA0")

    actuator = ProVoiceActuator()
    static_context = {
        "participantid": participantid,
        "environment": environment,
        "secondary_task": secondary_task,
        "functionname": functionname,
        "emotion": emotion,
    }
    data_collector = DataCollector(
        visual=True, physiological=True, context=True, sample_rate=20.0,
        logger=logger, decision_engine=strategy, actuator=actuator,
        function_name=functionname,
        static_context=static_context,
    )

    dashboard.data_collector = data_collector
    dashboard.actuator = actuator

    data_collector.start()

    dashboard.app.run(debug=False, host="0.0.0.0", port=8050, use_reloader=False, threaded=True)
