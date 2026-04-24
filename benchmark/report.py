from typing import List
from datetime import datetime


def generate_report(results: List[dict], output_path: str = "BENCHMARK.md") -> None:
    lines = []

    lines.append("# BENCHMARK REPORT — Lab #17: Multi-Memory Agent\n")
    lines.append(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*\n")

    # --- Summary table ---
    lines.append("## 1. Results Summary\n")
    lines.append("| # | Group | Scenario | No-memory | With-memory | Pass? |")
    lines.append("|---|-------|----------|-----------|-------------|-------|")

    pass_count = 0
    for r in results:
        nm = r["no_memory_response"][:60].replace("\n", " ")
        wm = r["with_memory_response"][:60].replace("\n", " ")
        status = "✅ Pass" if r["pass"] else "❌ Fail"
        if r["pass"]:
            pass_count += 1
        lines.append(
            f"| {r['id']} | {r['group']} | {r['name']} | {nm}... | {wm}... | {status} |"
        )

    lines.append(f"\n**Pass rate: {pass_count}/10**\n")

    # --- Metrics comparison ---
    lines.append("## 2. Metrics Comparison\n")
    lines.append("| # | Metric | No-memory | With-memory | Delta |")
    lines.append("|---|--------|-----------|-------------|-------|")

    for r in results:
        nm = r["no_memory_metrics"]
        wm = r["with_memory_metrics"]
        for metric in ["response_relevance", "context_utilization", "token_efficiency"]:
            delta = round(wm[metric] - nm[metric], 2)
            sign = "+" if delta >= 0 else ""
            lines.append(
                f"| {r['id']} | {metric} | {nm[metric]} | {wm[metric]} | {sign}{delta} |"
            )

    # --- Memory hit rate ---
    lines.append("\n## 3. Memory Hit Rate Analysis\n")
    group_pass: dict = {}
    for r in results:
        g = r["group"]
        group_pass.setdefault(g, []).append(r["pass"])

    lines.append("| Group | Scenarios | Pass | Hit rate |")
    lines.append("|-------|-----------|------|----------|")
    for group, passes in group_pass.items():
        total = len(passes)
        passed = sum(passes)
        rate = f"{round(passed/total*100)}%"
        lines.append(f"| {group} | {total} | {passed} | {rate} |")

    # --- Token budget breakdown ---
    lines.append("\n## 4. Token Budget Breakdown\n")
    lines.append("| # | Short-term | Long-term | Episodic | Semantic | Total | Budget |")
    lines.append("|---|------------|-----------|----------|----------|-------|--------|")

    for r in results:
        b = r.get("budget", {})
        lines.append(
            f"| {r['id']} "
            f"| {b.get('short_term_tokens', 0)} "
            f"| {b.get('long_term_tokens', 0)} "
            f"| {b.get('episodic_tokens', 0)} "
            f"| {b.get('semantic_tokens', 0)} "
            f"| {b.get('total', 0)} "
            f"| {b.get('budget', 3000)} |"
        )

    # --- Detail per scenario ---
    lines.append("\n## 5. Conversation Details\n")
    for r in results:
        lines.append(f"### Scenario {r['id']}: {r['name']}")
        lines.append(f"**Group:** {r['group']}  ")
        lines.append(f"**Pass:** {'✅' if r['pass'] else '❌'}  \n")
        lines.append(f"**No-memory response:**")
        lines.append(f"> {r['no_memory_response'][:300]}\n")
        lines.append(f"**With-memory response:**")
        lines.append(f"> {r['with_memory_response'][:300]}\n")
        lines.append("---\n")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Report saved to {output_path}")
