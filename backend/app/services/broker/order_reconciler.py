"""Order & Position Reconciler."""
from typing import Any, Dict, List


def reconcile_orders(
    local_orders: List[Dict[str, Any]],
    remote_orders: List[Dict[str, Any]],
) -> Dict[str, Any]:
    local_map = {str(o.get("id") or o.get("client_order_id")): o for o in local_orders}
    remote_map = {str(o.get("id") or o.get("client_order_id")): o for o in remote_orders}

    missing_remote = [k for k in local_map if k not in remote_map]
    missing_local = [k for k in remote_map if k not in local_map]
    mismatches = []
    for k in set(local_map) & set(remote_map):
        if local_map[k].get("status") != remote_map[k].get("status"):
            mismatches.append({
                "order_id": k,
                "local_status": local_map[k].get("status"),
                "remote_status": remote_map[k].get("status"),
            })

    return {
        "in_sync": not (missing_remote or missing_local or mismatches),
        "missing_remote": missing_remote,
        "missing_local": missing_local,
        "status_mismatches": mismatches,
    }
