"""재현성 게이트: 같은 build 명령을 두 번 돌려 산출물 바이트가 같은지 본다. exit 0 = 같음.

usage: python same_twice.py -- python <skill>/scripts/xxx_build.py <args...> --out {out}
{out} 자리에 임시 폴더가 두 번 들어간다.
"""
import hashlib, subprocess, sys, tempfile
from pathlib import Path


def digest(d):
    return {p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(d).rglob("*")) if p.is_file()}


def main():
    cmd = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if not any("{out}" in c for c in cmd):
        sys.exit("명령에 {out} 자리표시가 필요함")
    runs = []
    for _ in range(2):
        d = tempfile.mkdtemp(prefix="same_twice_")
        r = subprocess.run([c.replace("{out}", d) for c in cmd], capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            print(r.stdout, r.stderr)
            sys.exit(f"build 실패 (exit {r.returncode})")
        runs.append(digest(d))
    a, b = runs
    diff = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    for k in sorted(a):
        print(f"{'SAME' if k not in diff else 'DIFF'}  {a[k][:16]}  {k}")
    print(f"\n결과: {'PASS (확인함)' if not diff and a else 'FAIL'}  파일 {len(a)}개, 다른 파일 {len(diff)}개")
    sys.exit(1 if diff or not a else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
