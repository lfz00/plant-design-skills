"""무결성 게이트: 건드리면 안 되는 파일이 바뀌었는지 본다.

usage:
  python integrity.py snap <snapshot.json> <path> [<path> ...]   # 파일·폴더 해시 기록
  python integrity.py diff <snapshot.json>                         # 바뀐/생긴/사라진 파일. exit 0 = 변경 없음
쓰임: 블루 실행 전후로 검사 스크립트·설계기준서·golden 을, 레드 실행 전후로 산출물 폴더를 잰다.
"""
import hashlib, json, sys
from pathlib import Path


def scan(paths):
    out = {}
    for p in map(Path, paths):
        files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file() and "__pycache__" not in f.parts)
        for f in files:
            out[f.as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def main():
    cmd, snap = sys.argv[1], Path(sys.argv[2])
    if cmd == "snap":
        snap.parent.mkdir(parents=True, exist_ok=True)
        snap.write_text(json.dumps({"paths": sys.argv[3:], "files": scan(sys.argv[3:])}, indent=1), encoding="utf-8")
        print(f"기록 {snap}")
        return
    old = json.loads(snap.read_text(encoding="utf-8"))
    new = scan(old["paths"])
    a, b = old["files"], new
    changed = [f"변경 {k}" for k in sorted(a) if k in b and a[k] != b[k]]
    changed += [f"삭제 {k}" for k in sorted(a.keys() - b.keys())] + [f"생성 {k}" for k in sorted(b.keys() - a.keys())]
    for c in changed:
        print(c)
    print(f"결과: {'FAIL' if changed else 'PASS'}  변경 {len(changed)}건")
    sys.exit(1 if changed else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
