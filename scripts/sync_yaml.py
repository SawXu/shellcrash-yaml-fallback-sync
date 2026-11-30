from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


REPO_API_URL = "https://api.github.com/repos/juewuy/ShellCrash"
RAW_URL_TEMPLATE = (
    "https://raw.githubusercontent.com/juewuy/ShellCrash/{branch}/"
    "rules/clash_providers/DustinWin_RS_Full_NoAds.yaml"
)
OUTPUT_PATH = Path("generated/DustinWin_RS_Full_NoAds.yaml")
OFFICIAL_MRS_BASE_URL = (
    "https://github.com/DustinWin/ruleset_geodata/releases/download/"
    "mihomo-ruleset"
)
AI_PLATFORM_GROUP_NAME = "🤖 AI 平台"
MANUAL_SELECT_GROUP_NAME = "👉 手动选择"
AI_PLATFORM_PROXIES_PREFIX = (
    f"name: {AI_PLATFORM_GROUP_NAME}, type: select, proxies: [🚀 节点选择,"
)
GAMING_PLATFORM_GROUP_NAME = "🕹️ 游戏平台"
DIRECT_GROUP_NAME = "🎯 本地直连"
GAMING_PLATFORM_PROXIES_PREFIX = (
    f"name: {GAMING_PLATFORM_GROUP_NAME}, type: select, proxies: ["
)
AUTO_SELECT_GROUP_NAME = "♻️ 自动选择"
AUTO_SELECT_GROUP_MARKER = f"name: {AUTO_SELECT_GROUP_NAME},"
PROXIES_LIST_PATTERN = re.compile(r"(proxies:\s*\[)([^\]]*)(\])")
REGION_GROUP_NAMES = (
    "🇭🇰 香港节点",
    "🇹🇼 台湾节点",
    "🇯🇵 日本节点",
    "🇸🇬 新加坡节点",
    "🇺🇸 美国节点",
)
URL_TEST_OPTION_PATTERN = re.compile(r"(?:interval|tolerance):\s*\d+,\s*")
MRS_URL_PATTERN = re.compile(
    r'https://[^"]*/DustinWin/ruleset_geodata@[^"/]+/(?P<filename>[^"/]+\.mrs)'
)


def fetch_text(url: str) -> str:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(url, headers=headers)
    with urlopen(request) as response:
        return response.read().decode("utf-8")


def parse_default_branch(payload: str) -> str:
    default_branch = json.loads(payload).get("default_branch")
    if not default_branch:
        raise ValueError("default_branch is missing from repository metadata")
    return default_branch


def build_upstream_url(branch: str) -> str:
    return RAW_URL_TEMPLATE.format(branch=branch)


def parse_default_branch_from_ls_remote(output: str) -> str:
    for line in output.splitlines():
        if not line.endswith("\tHEAD"):
            continue
        if not line.startswith("ref: refs/heads/"):
            continue
        return line.removeprefix("ref: refs/heads/").removesuffix("\tHEAD")
    raise ValueError("HEAD default branch is missing from ls-remote output")


def resolve_default_branch() -> str:
    try:
        return parse_default_branch(fetch_text(REPO_API_URL))
    except (HTTPError, URLError, ValueError):
        result = subprocess.run(
            [
                "git",
                "ls-remote",
                "--symref",
                "https://github.com/juewuy/ShellCrash",
                "HEAD",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return parse_default_branch_from_ls_remote(result.stdout)


def download_upstream() -> str:
    branch = resolve_default_branch()
    return fetch_text(build_upstream_url(branch))


def rewrite_mrs_url(line: str) -> str:
    def replace(match: re.Match[str]) -> str:
        filename = match.group("filename")
        return f"{OFFICIAL_MRS_BASE_URL}/{filename}"

    return MRS_URL_PATTERN.sub(replace, line)


def inject_manual_select_into_ai_platform(line: str) -> str:
    if AI_PLATFORM_PROXIES_PREFIX not in line:
        return line
    if MANUAL_SELECT_GROUP_NAME in line:
        return line
    return line.replace(
        f"{AI_PLATFORM_PROXIES_PREFIX} ",
        f"{AI_PLATFORM_PROXIES_PREFIX} {MANUAL_SELECT_GROUP_NAME}, ",
        1,
    )


def inject_direct_into_gaming_platform(line: str) -> str:
    if GAMING_PLATFORM_PROXIES_PREFIX not in line:
        return line
    if DIRECT_GROUP_NAME in line:
        return line
    closing_index = line.rfind("]")
    if closing_index == -1:
        return line
    return f"{line[:closing_index]}, {DIRECT_GROUP_NAME}{line[closing_index:]}"


def rewrite_region_group_to_select(line: str) -> str:
    for name in REGION_GROUP_NAMES:
        marker = f"name: {name}, type: url-test"
        if marker not in line:
            continue

        prefix, sep, filter_part = line.partition(', filter: "')
        rewritten_prefix = prefix.replace("type: url-test", "type: select", 1)
        rewritten_prefix = URL_TEST_OPTION_PATTERN.sub("", rewritten_prefix)
        return f"{rewritten_prefix}{sep}{filter_part}"

    return line


def remove_auto_select_from_proxies(line: str) -> str:
    if AUTO_SELECT_GROUP_NAME not in line or "proxies:" not in line:
        return line

    def replace(match: re.Match[str]) -> str:
        prefix, items_str, suffix = match.groups()
        items = [
            item.strip()
            for item in items_str.split(",")
            if item.strip() and item.strip() != AUTO_SELECT_GROUP_NAME
        ]
        return f"{prefix}{', '.join(items)}{suffix}"

    return PROXIES_LIST_PATTERN.sub(replace, line, count=1)


def rewrite_line(line: str) -> str:
    return remove_auto_select_from_proxies(
        rewrite_region_group_to_select(
            inject_direct_into_gaming_platform(
                inject_manual_select_into_ai_platform(rewrite_mrs_url(line))
            )
        )
    )


def transform_content(content: str) -> str:
    rewritten = (
        "\n".join(
            rewrite_line(line)
            for line in content.splitlines()
            if AUTO_SELECT_GROUP_MARKER not in line
        )
        + "\n"
    )

    if AUTO_SELECT_GROUP_NAME in rewritten:
        raise ValueError(
            f"Failed to remove {AUTO_SELECT_GROUP_NAME} from generated content"
        )

    missing_regions = [
        name
        for name in REGION_GROUP_NAMES
        if f"name: {name}, type: select" not in rewritten
    ]
    if missing_regions:
        raise ValueError(
            f"Missing target region groups: {', '.join(missing_regions)}"
        )

    if f"name: {MANUAL_SELECT_GROUP_NAME}, type: select" not in rewritten:
        raise ValueError(
            f"Upstream is missing the {MANUAL_SELECT_GROUP_NAME} group definition"
        )

    if f"{AI_PLATFORM_PROXIES_PREFIX} {MANUAL_SELECT_GROUP_NAME}," not in rewritten:
        raise ValueError(
            f"Failed to inject {MANUAL_SELECT_GROUP_NAME} into {AI_PLATFORM_GROUP_NAME} proxies"
        )

    if f"name: {DIRECT_GROUP_NAME}, type: select" not in rewritten:
        raise ValueError(
            f"Upstream is missing the {DIRECT_GROUP_NAME} group definition"
        )

    if GAMING_PLATFORM_PROXIES_PREFIX not in rewritten:
        raise ValueError(
            f"Upstream is missing the {GAMING_PLATFORM_GROUP_NAME} group definition"
        )

    gaming_platform_line = next(
        line
        for line in rewritten.splitlines()
        if GAMING_PLATFORM_PROXIES_PREFIX in line
    )
    if DIRECT_GROUP_NAME not in gaming_platform_line:
        raise ValueError(
            f"Failed to inject {DIRECT_GROUP_NAME} into "
            f"{GAMING_PLATFORM_GROUP_NAME} proxies"
        )

    return rewritten


def check_output(content: str, output_path: Path = OUTPUT_PATH) -> bool:
    return output_path.exists() and output_path.read_text(encoding="utf-8") == content


def write_output(content: str, output_path: Path = OUTPUT_PATH) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output = transform_content(download_upstream())

    if args.check:
        if not check_output(output):
            raise SystemExit("generated file is out of date")
        return 0

    write_output(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
