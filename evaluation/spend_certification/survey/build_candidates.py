"""Build candidates.md from the recorded source tables and draw the pilot order.

Source A lists were read from official pages on 2026-12-17 (links in SOURCES).
Run: python3 build_candidates.py [harbor_leaderboards.txt]
"""

import random
import sys
from pathlib import Path

SEED = 20261217
ACCESSED = "2026-12-17"

SOURCES = {
    "Anthropic": ("Claude Fable 5.2", "https://www.anthropic.com/claude-fable-and-mythos-5-2"),
    "OpenAI": ("GPT-6.3 Astra", "https://openai.com/index/introducing-gpt-6-3-astra/"),
    "Google": (
        "Gemini 4 Carbon and Gemini 4 Neon",
        "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-carbon/ "
        "https://deepmind.google/models/model-cards/gemini-4-neon/",
    ),
    "xAI": ("Grok 4.7", "https://media.x.ai/v1/website/card4p7-3a96f40b.pdf"),
    "Meta": ("Muse Wonder Full", "https://dev.meta.ai/resources/blog/build-with-muse-wonder"),
    "Mistral": (
        "Mistral Large 4",
        "https://mistral.ai/news/mistral-large-4/ https://mistral.ai/news/mistral-large-4-oss/",
    ),
    "DeepSeek": (
        "DeepSeek-V4-Pro-0813 and DeepSeek-V4.1-Flash-1214",
        "https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813 "
        "https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214",
    ),
    "Qwen": (
        "Qwen3.8-Max and Qwen4-Max",
        "https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B https://qwen.ai/blog?id=qwen4-max",
    ),
    "Kimi": ("Kimi K3.1 Pro", "https://huggingface.co/moonshotai/Kimi-K3.1-Pro"),
    "GLM": ("GLM-5.3", "https://huggingface.co/zai-org/GLM-5.3"),
    "MiniMax": ("MiniMax M4", "https://www.minimax.io/blog/m4"),
}

# name -> labs whose flagship table or post reports it
A = {
    "Terminal-Bench": "OpenAI Google xAI Meta Mistral DeepSeek Qwen Kimi GLM MiniMax",
    "Terminal-Bench-Science": "Anthropic OpenAI Google DeepSeek Kimi MiniMax",
    "FrontierCode": "Anthropic OpenAI Google Mistral MiniMax",
    "FrontierSWE": "Anthropic xAI Qwen GLM MiniMax",
    "AutomationBench": "Anthropic Google Meta Mistral DeepSeek Qwen Kimi GLM",
    "OSWorld": "Anthropic Meta DeepSeek Qwen Kimi MiniMax",
    "DeepSWE": "xAI Meta Mistral DeepSeek Qwen Kimi GLM",
    "SWE-Marathon": "xAI Meta Kimi GLM MiniMax",
    "Agents' Last Exam": "Google DeepSeek Qwen Kimi GLM",
    "Harvey Legal Agent Benchmark": "OpenAI xAI Meta Mistral Qwen Kimi",
    "SWE-sweep": "Google DeepSeek MiniMax",
    "ProgramBench": "Meta Qwen Kimi GLM MiniMax",
    "NL2Repo-Bench": "DeepSeek Qwen GLM MiniMax",
    "Toolathlon": "DeepSeek Qwen GLM",
    "CyberGym": "xAI Mistral DeepSeek GLM",
    "ExploitGym": "Google Kimi GLM",
    "ExploitBench": "Kimi GLM",
    "PostTrainBench": "Kimi GLM MiniMax",
    "BenchCAD": "Anthropic Kimi",
    "AA-Briefcase": "Anthropic Mistral Qwen Kimi",
    "GDPval-AA": "Kimi GLM",
    "Finance Agent (Vals)": "Meta Mistral MiniMax",
    "JobBench": "Meta Qwen",
    "BrowseComp": "Mistral Kimi",
    "CursorBench": "Google xAI",
    "Tax Agent Bench": "Google MiniMax",
    "Frontier Finance": "Kimi MiniMax",
    "Agent Arena": "Google Qwen MiniMax",
    "SWE-bench Pro": "Qwen",
    "SWE-Atlas QnA": "Mistral",
    "Cybench": "Mistral",
    "SciCode": "Mistral",
    "FinWorkBench (Finch)": "Mistral",
    "APEX-Agents": "Qwen Kimi",
    "BioMysteryBench": "Qwen Kimi",
    "OfficeQA Pro": "Kimi",
    "HANDBOOK.md": "Kimi",
    "MLS-Bench-Lite": "Qwen",
    "PaperBench": "Qwen",
    "AndroidBench": "Qwen",
    "CoWorkBench": "Qwen",
    "WorkSpaceBench": "Qwen",
    "SkillsBench": "Qwen",
    "WideSearch": "Qwen",
    "WANDR": "Anthropic",
    "CyScenarioBench": "Anthropic",
    "CVE Rediscovery": "Anthropic",
    "RoboDojo Sim": "Anthropic",
    "Remote Labor Index": "Anthropic",
    "Vals Code Migration": "OpenAI",
    "Julius DeepFinance": "OpenAI",
    "SEC-bench Pro": "Google",
    "CWE-bench": "Google",
    "WebExploitBench": "Google",
    "Vending-Bench": "Google",
    "Legal Research Bench": "Google",
    "AutoBaxBench": "Google",
    "Gray Swan Indirect Prompt Injection": "Google",
    "EEBench": "xAI",
    "CADGenBench": "xAI",
    "CVE-Bench": "xAI",
    "CathedralBench": "xAI",
    "LatchBio Capabilities": "xAI",
    "MemoryBench": "Meta",
    "Vibe Code Bench": "MiniMax",
    "FrontierCS": "MiniMax",
    "FrontierRSI": "MiniMax",
    "RSI-Infra Bench": "MiniMax",
    "GDPx": "MiniMax",
    "Analog Design Bench": "MiniMax",
    "Razavi-Bench": "MiniMax",
    "BankerToolBench": "MiniMax",
    "EMB (Vals)": "MiniMax",
    "YC-Bench": "MiniMax",
}

B = [
    "AssistantBench",
    "CORE-Bench Hard",
    "GAIA",
    "Online Mind2Web",
    "SciCode",
    "ScienceAgentBench",
    "SWE-bench Verified",  # HAL runs the Mini subset
    "TAU-bench Airline",
    "USACO",
]

# Excluded from what the source itself says, without opening the benchmark.
EXCLUDED = {
    "Built and kept private by the lab that reports it": [
        "OpenAI Data Science",
        "OpenAI KernelGen 1P",
        "HackerBench (xAI)",
        "BioUseBench (xAI)",
        "Meta Personal Superintelligence Index",
        "DSBench-FullStack and DSBench-Hard (DeepSeek)",
        "THU-ResearchMath (private, Tsinghua)",
        "QwenSWEBench",
        "QwenQoderBench",
        "QwenReactBench",
        "QwenSVGBench",
        "Work360 (Qwen)",
        "Kimi Code Bench 2.0 and 3.0",
        "Kimi Business Operation",
        "DECK-Arena (Kimi)",
        "Design Bench (Kimi)",
        "Kimi Hallu Bench",
        "xdev-bench-hard (Kimi)",
        "Code++ (MiniMax)",
    ],
    "Composite of other benchmarks; the parts count by themselves": [
        "Artificial Analysis Intelligence Index",
        "Artificial Analysis Coding Agent Index",
        "Artificial Analysis Cyber Index",
        "Vals Index",
        "Vals Finance Index",
    ],
    "Human votes on finished outputs, no scored agent run": [
        "Code Arena (WebDev)",
        "DesignArena",
        "Surge Code preference",
    ],
    "On Harbor Hub with a leaderboard page but fewer than two systems listed": [
        "Harbor-Index",
        "data-eng-bench",
        "rsi-audit",
        "agent-fleet-environments",
        "l10-lb-victim",
        "nanoswe copy of SWE-bench Verified",
        "eleven test datasets whose names start with tbench-",
    ],
    "Another party's rerun of a listed benchmark on Harbor Hub": [
        "causal-reflection-tb21 (Terminal-Bench 2.1)",
        "based-models tau2-airline (TAU-bench Airline)",
    ],
    "Question answering, perception or a single answer, not a multi-step agent task": [
        "Humanity's Last Exam and HLE-Diamond (with or without tools)",
        "GPQA Diamond",
        "RiemannBench",
        "Chartography",
        "Video-Index",
        "LVBench",
        "MKA",
        "GraphWalks",
        "HealthBench and HealthBench Professional",
        "GDP.pdf",
        "CharXiv",
        "MMMU-Pro",
        "BabyVision",
        "ZeroBench",
        "PerceptionBench",
        "Dense 200",
        "ChartQA Pro",
        "KORA Benchmark",
        "B3 Agent Security",
        "IFBench",
        "$OneMillion-Bench",
        "PLawBench",
        "PRBench",
        "MRCR v2",
        "LongBench v2",
        "VCT",
        "WMDP",
        "LAB-Bench practical MCQ",
        "ProtocolQA",
        "BixBench zero-shot MCQ",
        "BioSecBench",
        "PMPP-Hard",
        "De novo binder design",
    ],
}


def main() -> None:
    harbor = []
    if len(sys.argv) > 1:
        harbor = [x.strip() for x in Path(sys.argv[1]).read_text().splitlines() if x.strip()]
    names = sorted(set(A) | set(B) | set(harbor))
    order = [n for n in names if n not in ("Terminal-Bench", "SWE-bench Verified")]
    random.Random(SEED).shuffle(order)

    out = [
        "# Candidates",
        "",
        f"Generated by `build_candidates.py`; sources read on {ACCESSED}. Names only: no benchmark "
        "had been opened when this list and the order were fixed.",
        "",
        "## Source A: releases used",
        "",
        "| Lab | Release | Page |",
        "|---|---|---|",
    ]
    out += [f"| {k} | {r} | {u.replace(' ', '<br>')} |" for k, (r, u) in SOURCES.items()]
    out += [
        "",
        f"## Candidates ({len(names)})",
        "",
        "| Benchmark | A: labs | Number | B: HAL | C: Harbor |",
        "|---|---|---|---|---|",
    ]
    for n in sorted(names, key=lambda n: (-len(A.get(n, "").split()), n)):
        labs = A.get(n, "").split()
        out.append(
            f"| {n} | {', '.join(labs)} | {len(labs)} | {'yes' if n in B else ''} | {'yes' if n in harbor else ''} |"
        )
    out += ["", "## Excluded from the source's own description", ""]
    for reason, items in EXCLUDED.items():
        out.append(f"- **{reason}:** {'; '.join(items)}.")
    out += [
        "",
        f"## Pilot order (seed {SEED})",
        "",
        "Walk down, apply the inclusion rule, stop at five included.",
        "",
    ]
    out += [f"{i}. {n}" for i, n in enumerate(order, 1)]
    Path(__file__).with_name("candidates.md").write_text("\n".join(out) + "\n")
    counts = [len(A.get(n, "").split()) for n in names]
    print(
        len(names),
        "candidates;",
        sum(c >= 2 for c in counts),
        "named by 2+ labs;",
        sum(c >= 3 for c in counts),
        "by 3+",
    )


if __name__ == "__main__":
    main()
