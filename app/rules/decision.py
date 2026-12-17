def decide(results, reject_on_block=False):
    fails = [r for r in results if r["status"] == "FAIL"]
    unknown = [r for r in results if r["status"] == "UNKNOWN"]
    blocks = [r for r in fails if r["severity"] == "BLOCK"]
    if blocks and reject_on_block:
        rec = "REJECT"
    elif fails or unknown:
        rec = "REVIEW"
    else:
        rec = "APPROVE"
    reasons = [f"{r['rule_code']}: {r['detail']}" for r in fails]
    reasons += [f"{r['rule_code']}: could not be checked - {r['detail']}" for r in unknown]
    return {"recommendation": rec, "reasons": reasons}
