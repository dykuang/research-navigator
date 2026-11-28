"""Pure, read-only opportunity detection over the existing unified projection."""
import hashlib
import json


def digest(value):
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def opportunity(graph):
    """Return explainable structural reasons, not a scientific judgement.

    Only confirmed interview answers, active research entities and explicit
    scientific/evidence relationships count. Session refs, layout changes,
    placeholder answers and context-only links cannot trigger an offer.
    """
    scientific_types = {
        "ResearchQuestion", "Hypothesis", "ResearchBranch", "Idea", "Experiment",
        "ExperimentRun", "Result", "Claim", "Baseline", "Milestone",
        "Source", "EvidenceLink", "Decision", "Artifact",
    }
    nodes = {n["id"]: n for n in graph["nodes"]
             if n["type"] in scientific_types
             and n.get("statuses", {}).get("lifecycle_status", "active") == "active"}
    edges = sorted((e["from"], e["type"], e["to"]) for e in graph["edges"]
                   if e["from"] in nodes and e["to"] in nodes
                   and e["from"] != e["to"]
                   and not e.get("provenance", {}).get("context_only"))
    answers = {n["id"]: n for n in graph["nodes"]
               if n["type"] == "InterviewAnswer"
               and n.get("statuses", {}).get("answer_status") == "answered"}
    questions = {n["id"] for n in graph["nodes"] if n["type"] == "InterviewQuestion"}
    confirmed = sorted((e["from"], e["to"]) for e in graph["edges"]
                       if e["type"] == "has-answer"
                       and e["from"] in questions and e["to"] in answers)
    candidates = sorted(n["id"] for n in nodes.values()
                        if n["type"] in {"Hypothesis", "ResearchBranch"})
    reasons = []
    if edges:
        reasons.append("connected-research-entities")
    if len(candidates) >= 2:
        reasons.append("multiple-hypotheses-or-routes")
    if confirmed:
        reasons.append("confirmed-interview-answer")
    fingerprint = digest({
        "project_id": graph["project_id"],
        "entities": sorted((n["id"], n["type"]) for n in nodes.values()),
        "edges": edges,
        "confirmed": [(q, a, answers[a].get("label"), answers[a].get("metadata"))
                      for q, a in confirmed],
    })
    return {"eligible": bool(reasons), "why_now": reasons,
            "structure": fingerprint, "scientific_nodes": len(nodes),
            "scientific_edges": len(edges), "confirmed_answers": len(confirmed),
            "candidate_ids": candidates, "node_count": len(graph["nodes"]),
            "edge_count": len(graph["edges"])}
