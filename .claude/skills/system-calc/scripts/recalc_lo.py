"""LibreOffice 헤드리스로 xlsx 를 재계산해 제자리에 쓴다. xlsx 레이어 recalc.py 와 같은 JSON 을 낸다.

usage: python recalc_lo.py <calc.xlsx> [timeout_seconds]
쓰는 곳: Windows. xlsx 레이어의 recalc.py 는 socket.AF_UNIX 를 써서 Windows 에서 돌지 않는다.
판정은 종료 코드가 아니라 JSON status 로 한다 (errors_found 도 exit 0).
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from openpyxl import load_workbook

CANDIDATES = [r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"]


def soffice():
    found = shutil.which("soffice") or next((c for c in CANDIDATES if os.path.isfile(c)), None)
    if not found:
        sys.exit(json.dumps({"error": "soffice 없음: LibreOffice 를 설치하세요"}, ensure_ascii=False))
    return found


def main():
    src = Path(sys.argv[1]).resolve()
    timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    with tempfile.TemporaryDirectory() as out, tempfile.TemporaryDirectory() as profile:
        r = subprocess.run([soffice(), f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--norestore", "--calc",
                            "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", out, str(src)],
                           capture_output=True, text=True, timeout=timeout)
        res = Path(out) / src.name
        if r.returncode or not res.is_file():
            sys.exit(json.dumps({"error": "재계산 실패", "detail": (r.stdout + r.stderr)[-500:]}, ensure_ascii=False))
        shutil.copyfile(res, src)
    wb_f, wb_v = load_workbook(src), load_workbook(src, data_only=True)
    total, errors = 0, {}
    for ws in wb_f.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    total += 1
                    v = wb_v[ws.title][c.coordinate].value
                    if isinstance(v, str) and v.startswith("#"):
                        errors.setdefault(v, []).append(f"{ws.title}!{c.coordinate}")
    n = sum(len(v) for v in errors.values())
    print(json.dumps({"status": "errors_found" if n else "success", "total_formulas": total, "total_errors": n,
                      "error_summary": {k: {"count": len(v), "locations": v[:100]} for k, v in errors.items()}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
