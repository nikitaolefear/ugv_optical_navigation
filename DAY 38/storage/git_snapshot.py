"""Inventory a stopped Git worktree and verify a restored copy without networking."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess


def git(repo, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
         "-c", f"safe.directory={repo}", "-C", str(repo), *args], env=env
    )


def snapshot(repo):
    metadata = repo / ".git"
    if metadata.is_symlink() or not metadata.is_dir():
        raise ValueError("Expected a standalone checkout with a real .git directory")
    if any((metadata / name).exists() for name in (
        "commondir", "objects/info/alternates", "objects/info/http-alternates"
    )) or any((metadata / "worktrees").glob("*")) or any((metadata / "modules").glob("*")):
        raise ValueError("External or linked Git metadata requires a separate inventory")
    if any((metadata / "objects/pack").glob("*.promisor")):
        raise ValueError("Partial clone requires a complete object store before verification")
    entries = {}
    # scandir/lstat preserve symlinks and do not follow a link outside this tree.
    def scan(directory):
        for item in sorted(directory.iterdir()):
            name = item.relative_to(repo).as_posix()
            info = item.lstat()
            mode = stat.S_IMODE(info.st_mode)
            if item.name == ".git" and item != metadata:
                raise ValueError(f"Nested Git worktree requires a separate inventory: {name}")
            if stat.S_ISLNK(info.st_mode):
                if name.startswith(".git/"):
                    raise ValueError(f"Symlink within Git metadata requires review: {name}")
                entries[name] = ["symlink", os.readlink(item)]
            elif stat.S_ISDIR(info.st_mode):
                entries[name] = ["dir", mode]
                scan(item)
            elif stat.S_ISREG(info.st_mode):
                with item.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                after = item.stat(follow_symlinks=False)
                if (info.st_ino, info.st_size, info.st_mtime_ns) != (
                    after.st_ino, after.st_size, after.st_mtime_ns
                ):
                    raise ValueError(f"File changed during inventory: {name}")
                entries[name] = ["file", mode, info.st_size, digest]
            else:
                raise ValueError(f"Unsupported file type: {name}")

    scan(repo)
    return {
        "version": 1,
        "head": git(repo, "rev-parse", "--verify", "HEAD").decode("ascii").strip(),
        "refs": git(repo, "for-each-ref", "--format=%(refname) %(objectname)")
        .decode("utf-8", "surrogateescape").splitlines(),
        "entries": entries,
    }


def verify(repo, expected):
    actual = snapshot(repo)
    if actual != expected:
        old, new = expected["entries"], actual["entries"]
        delta = sorted(key for key in old.keys() | new.keys() if old.get(key) != new.get(key))
        raise ValueError(
            f"Restore mismatch: {len(delta)} paths; first differences: {delta[:12]!r}; "
            f"HEAD match: {actual['head'] == expected['head']}; refs match: {actual['refs'] == expected['refs']}"
        )
    git(repo, "-c", "gc.auto=0", "fsck", "--full", "--strict")
    print(f"PASS: {len(actual['entries'])} paths, {len(actual['refs'])} refs, HEAD {actual['head']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("snapshot", "verify"))
    parser.add_argument("repo", type=Path)
    parser.add_argument("manifest", nargs="?", type=Path, help="required for verify")
    args = parser.parse_args()
    repo = args.repo.resolve(strict=True)
    if args.operation == "snapshot":
        print(json.dumps(snapshot(repo), sort_keys=True, ensure_ascii=True))
    elif args.manifest is None:
        parser.error("verify requires the source manifest")
    else:
        verify(repo, json.loads(args.manifest.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
