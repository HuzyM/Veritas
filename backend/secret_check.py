"""Small tracked-file guard for recognizable credential formats. Never print matches."""

import re
import subprocess

PATTERN = re.compile(
    rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----"
    rb"|gh[pousr]_[A-Za-z0-9]{35,}|github_pat_[A-Za-z0-9_]{40,}"
    rb"|(?:AKIA|ASIA)[0-9A-Z]{16}|sk-[a-zA-Z0-9_-]{32,}"
)


def suspicious(data: bytes) -> bool:
    return PATTERN.search(data) is not None


def check_index() -> None:
    entries = subprocess.check_output(["git", "ls-files", "--stage", "-z"], timeout=15)
    for item in entries.split(b"\0"):
        if not item:
            continue
        mode, digest, stage = item.split(b"\t", 1)[0].split()
        if stage != b"0" or mode not in (b"100644", b"100755"):
            raise ValueError("Review non-regular index entry")
        blob = subprocess.check_output(
            ["git", "cat-file", "blob", digest.decode("ascii")], timeout=10
        )
        if suspicious(blob):
            raise ValueError(
                "Possible credential in Git index. Review privately before committing."
            )


if __name__ == "__main__":
    check_index()
