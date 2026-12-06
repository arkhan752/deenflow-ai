"""Sanitized monitoring; no source text, approvals, or secrets."""
def summary(stock,discovered,saved,errors,target):
    warnings=[]
    if stock["verified_unused"]<target:warnings.append("VERIFIED_INVENTORY_BELOW_TARGET")
    if stock["pending_review"]:warnings.append("CANDIDATES_REQUIRE_REVIEW")
    if errors:warnings.append("SOURCE_CHECKS_HELD")
    return {"verified_unused":stock["verified_unused"],"pending_review":stock["pending_review"],"discovered":discovered,"saved":saved,"source_check_errors":errors,"target":target,"warnings":warnings,"publication_changes":False}
