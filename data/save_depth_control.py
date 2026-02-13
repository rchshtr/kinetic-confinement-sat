import json
results = {
    "n100": {
        "alpha_3.50": {"depth_ratio": 0.3912, "std": 0.0687, "sat": 50, "unsat": 0, "over": 0, "decisions": 54},
        "alpha_4.00": {"depth_ratio": 0.3117, "std": 0.0652, "sat": 48, "unsat": 2, "over": 0, "decisions": 267},
        "alpha_4.26": {"depth_ratio": 0.2857, "std": 0.0583, "sat": 30, "unsat": 20, "over": 0, "decisions": 379},
    },
    "n200": {
        "alpha_3.50": {"depth_ratio": 0.3752, "std": 0.0591, "sat": 50, "unsat": 0, "over": 0, "decisions": 283},
        "alpha_4.00": {"depth_ratio": 0.2763, "std": 0.0332, "sat": 46, "unsat": 4, "over": 0, "decisions": 4577},
        "alpha_4.26": {"depth_ratio": 0.2722, "std": 0.0301, "sat": 25, "unsat": 25, "over": 0, "decisions": 15118},
    },
    "n300": {
        "alpha_3.50": {"depth_ratio": 0.3549, "std": 0.0381, "sat": 50, "unsat": 0, "over": 0, "decisions": 499},
        "alpha_4.00": {"depth_ratio": 0.2792, "std": 0.0281, "sat": 48, "unsat": 0, "over": 2, "decisions": 21134},
        "alpha_4.26": {"depth_ratio": 0.2640, "std": 0.0355, "sat": 21, "unsat": 0, "over": 29, "decisions": 38711},
    }
}
with open("depth_control_alpha_results.json", "w") as f:
    json.dump(results, f, indent=2)
print("Saved depth_control_alpha_results.json")
