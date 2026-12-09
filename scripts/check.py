#!/usr/bin/env python3
"""Keep the project steerable by a non-developer and cheap for agents to read.

Python 3.8+, stdlib only. Exit 1 when something must be fixed before finishing.
Lines starting with "재조사:" mean the same thing is being fixed repeatedly: stop and research.
"""
import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

LIMITS = {
    "AGENTS.md": 4000, "docs/CURRENT.md": 3000, "docs/DESIGN.md": 8000,
    "docs/BRIEF.md": 3000, "docs/VOC.md": 15000, "docs/DECISIONS.md": 30000,
    "docs/MANUAL.md": 6000,
}
OTHER_DOC_LIMIT = 8000
FORBIDDEN_DOCS = {
    "docs/WORKLOG.md": "작업일지는 커밋 본문에 쓴다",
    "docs/SPEC.md": "데이터·API 계약은 코드 옆 주석과 테스트에 둔다",
}
MAX_ACTIVE = 3
MAX_HUMAN_TASKS = 5
REPEAT_TAG = 3      # same [V-xxx] tag in the last 30 commits
REPEAT_FILE = 6     # same source file in the last 20 commits
REPEAT_SUBJECT = 5  # identical subject in the last 30 commits -> automated noise
HUMAN_SECTIONS = ("## 네가 할 것", "## 상태")
JARGON = ("SHA", "델타", "Orca", "워커", "독립 리뷰", "정제 통합", "출고 후보", "rebase", "cherry-pick", "HEAD")
HASH = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
ID = re.compile(r"\b[A-Z][A-Z0-9]{0,4}-\d{2,}\b")
TAG = re.compile(r"\[([A-Za-z][A-Za-z0-9]*-\d+)\]")


def read(path):
    return path.read_text(encoding="utf-8-sig")


def sections(text):
    """Split markdown into {"## heading": body} for level-2 headings."""
    found, current = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line.strip()
            found[current] = []
        elif current:
            found[current].append(line)
    return {key: "\n".join(lines) for key, lines in found.items()}


def check_sizes(root):
    found = []
    for name, limit in LIMITS.items():
        path = root / name
        if path.is_file() and len(read(path)) > limit:
            found.append("%s: %d자 (한도 %d). 끝난 내용은 VOC_DONE·DECISIONS_OLD로 옮기거나 지우세요."
                         % (name, len(read(path)), limit))
    for name, reason in FORBIDDEN_DOCS.items():
        if (root / name).is_file():
            found.append("%s: 만들지 않는 문서입니다 (%s)." % (name, reason))
    docs = root / "docs"
    if docs.is_dir():
        for path in sorted(docs.glob("*.md")):
            name = "docs/" + path.name
            if name in LIMITS or name in FORBIDDEN_DOCS or path.name.endswith("_OLD.md") or path.name.endswith("_DONE.md"):
                continue
            size = len(read(path))
            if size > OTHER_DOC_LIMIT:
                found.append("%s: %d자. 기능별 인계 문서는 만들지 않습니다. 필요한 사실만 코드·테스트·CURRENT로 옮기세요."
                             % (name, size))
    return found


def check_current(root):
    path = root / "docs/CURRENT.md"
    if not path.is_file():
        return ["docs/CURRENT.md가 없습니다."]
    text = read(path)
    parts = sections(text)
    headings = list(parts)
    found = []
    if not headings or headings[0] != "## 네가 할 것":
        found.append("docs/CURRENT.md: 첫 절은 '## 네가 할 것'이어야 합니다 (사람이 할 확인·결정).")
    tasks = [line for line in parts.get("## 네가 할 것", "").splitlines()
             if re.match(r"\s*(\d+\.|-)\s+\S", line) and "(없음)" not in line]
    if len(tasks) > MAX_HUMAN_TASKS:
        found.append("docs/CURRENT.md: '네가 할 것'이 %d개입니다 (최대 %d). 가장 중요한 것만 남기세요."
                     % (len(tasks), MAX_HUMAN_TASKS))
    human = "\n".join(parts.get(name, "") for name in HUMAN_SECTIONS)
    words = [word for word in JARGON
             if (re.search(r"\b%s\b" % re.escape(word), human) if word.isascii() else word in human)]
    words += sorted(set(HASH.findall(human)))[:3] + sorted(set(ID.findall(human)))[:3]
    if words:
        found.append("docs/CURRENT.md: 사람용 절에 은어·ID·해시가 있습니다: %s. 쉬운 말로 바꾸세요."
                     % ", ".join(words))
    return found


def check_voc(root):
    path = root / "docs/VOC.md"
    if not path.is_file():
        return []
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in read(path).splitlines() if line.lstrip().startswith("| V-")]
    active = [row[0] for row in rows if "진행" in row]
    if len(active) > MAX_ACTIVE:
        return ["동시 진행 %d건 (한도 %d): %s. 하나를 끝내거나 보류로 바꾸세요."
                % (len(active), MAX_ACTIVE, ", ".join(active))]
    return []


def git_lines(root, *args):
    try:
        result = subprocess.run(["git", "-C", str(root)] + list(args), stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, check=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    return [line for line in result.stdout.decode("utf-8", "replace").splitlines() if line.strip()]


def check_repeats(root):
    """Return research notices. They never fail the check: they ask the agent to stop and look around."""
    if not (root / ".git").exists():
        return []
    decisions = root / "docs/DECISIONS.md"
    acknowledged = read(decisions) if decisions.is_file() else ""
    notices = []
    subjects = git_lines(root, "log", "-30", "--format=%s")
    repeated = {subject for subject, count in Counter(subjects).items() if count >= REPEAT_SUBJECT}
    tags = Counter(tag for subject in subjects if subject not in repeated for tag in set(TAG.findall(subject)))
    for tag, count in tags.most_common():
        if count >= REPEAT_TAG and ("재조사 완료: " + tag) not in acknowledged:
            notices.append("재조사: 최근 커밋 30개 중 %d개가 %s입니다. 멈추고 다른 방법을 조사하세요. "
                           "끝나면 DECISIONS.md에 '재조사 완료: %s'를 적으세요." % (count, tag, tag))
    files = Counter(path for path in git_lines(root, "log", "-20", "--name-only", "--format=")
                    if not path.endswith(".md") and not path.startswith("docs/"))
    for path, count in files.most_common(5):
        if count >= REPEAT_FILE and ("재조사 완료: " + path) not in acknowledged:
            notices.append("재조사: %s를 최근 커밋 20개 중 %d번 고쳤습니다. 구조나 라이브러리 선택을 다시 보세요. "
                           "끝나면 DECISIONS.md에 '재조사 완료: %s'를 적으세요." % (path, count, path))
    for subject, count in Counter(subjects).most_common(3):
        if count >= REPEAT_SUBJECT:
            notices.append("주의: 같은 커밋 메시지가 %d번 있습니다 ('%s'). 자동 갱신 커밋은 만들지 않습니다."
                           % (count, subject[:60]))
    return notices


def run(root):
    problems = check_sizes(root) + check_current(root) + check_voc(root)
    return problems, check_repeats(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]), help="프로젝트 폴더")
    root = Path(parser.parse_args().root).resolve()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    problems, notices = run(root)
    for line in problems:
        print("고칠 것: " + line)
    for line in notices:
        print(line)
    if not problems and not notices:
        print("OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
