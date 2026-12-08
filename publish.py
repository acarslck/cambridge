"""Build local MSIX, commit changes, bump the release tag, and trigger GitHub Actions."""

import re
import subprocess
import sys
from pathlib import Path
from typing import Sequence


BASE_DIR = Path(__file__).resolve().parent
TAG_PATTERN = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")

RELEASE_TITLES = {
    "patch": "Hata Düzeltmeleri ve İyileştirmeler",
    "minor": "Yeni Özellikler ve İyileştirmeler",
    "major": "Büyük Sürüm Güncellemesi",
}

COMMIT_TYPE_HIGHLIGHTS = {
    "feat": "Yeni özellikler eklendi.",
    "fix": "Bazı sorunlar giderildi.",
    "perf": "Uygulama daha akıcı hale getirildi.",
    "style": "Görünüm iyileştirildi.",
    "refactor": "Kod yapısı iyileştirildi.",
    "docs": "Dokümantasyon güncellendi.",
    "test": "Testler iyileştirildi.",
    "build": "Derleme ve yayınlama süreci iyileştirildi.",
    "ci": "Otomatik derleme süreci iyileştirildi.",
    "chore": "Bakım ve kararlılık iyileştirmeleri yapıldı.",
}

PATH_HIGHLIGHTS = {
    "ui/": "Arayüz ve kullanım deneyimi iyileştirildi.",
    "core/": "Görüntü aktarım özellikleri iyileştirildi.",
    "utils/": "Yardımcı işlevler iyileştirildi.",
}


def run_git(*args: str, capture_output: bool = True) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=BASE_DIR,
        capture_output=capture_output,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode:
        detail = (result.stderr or "").strip() if capture_output else ""
        command = "git " + " ".join(args)
        raise RuntimeError(f"{command} başarısız oldu." + (f" {detail}" if detail else ""))
    return result.stdout.strip() if capture_output else ""


def parse_tag(tag: str) -> tuple[int, int, int] | None:
    match = TAG_PATTERN.fullmatch(tag)
    if match is None:
        return None
    return tuple(int(component) for component in match.groups())


def current_version() -> tuple[int, int, int]:
    versions = [
        version
        for tag in run_git("tag", "--list", "v*").splitlines()
        if (version := parse_tag(tag)) is not None
    ]
    return max(versions, default=(0, 0, 0))


def next_version(
    version: tuple[int, int, int], part: str
) -> tuple[int, int, int]:
    if part == "major":
        return version[0] + 1, 0, 0
    if part == "minor":
        return version[0], version[1] + 1, 0
    if part == "patch":
        return version[0], version[1], version[2] + 1
    raise ValueError("Sürüm türü patch, minor veya major olmalı.")


def latest_tag() -> str | None:
    tags = [
        (version, tag)
        for tag in run_git("tag", "--list", "v*").splitlines()
        if (version := parse_tag(tag)) is not None
    ]
    return max(tags, default=(None, None))[1]


def generate_release_notes(
    part: str, subjects: Sequence[str], changed_paths: Sequence[str]
) -> tuple[str, list[str]]:
    if part not in RELEASE_TITLES:
        raise ValueError("Sürüm türü patch, minor veya major olmalı.")

    highlights: list[str] = []
    for subject in subjects:
        match = re.match(
            r"^(feat|fix|perf|refactor|docs|test|build|ci|chore|style)"
            r"(?:\([^)]*\))?!?:\s*(.+)$",
            subject.strip(),
            re.IGNORECASE,
        )
        if match:
            highlight = COMMIT_TYPE_HIGHLIGHTS[match.group(1).lower()]
            if highlight not in highlights:
                highlights.append(highlight)

    for path in changed_paths:
        normalized = path.replace("\\", "/")
        for prefix, highlight in PATH_HIGHLIGHTS.items():
            if normalized.startswith(prefix) and highlight not in highlights:
                highlights.append(highlight)
                break

    if not highlights:
        highlights.append("Bakım ve kararlılık iyileştirmeleri yapıldı.")
    return RELEASE_TITLES[part], highlights[:8]


def collect_changes(tag: str | None) -> tuple[list[str], list[str]]:
    if tag:
        range_spec = f"{tag}..HEAD"
        commits = run_git("log", "--format=%s", range_spec).splitlines()
        changed = run_git("diff", "--name-only", range_spec).splitlines()
    else:
        commits = run_git("log", "-10", "--format=%s").splitlines()
        changed = run_git("diff", "--name-only", "HEAD").splitlines()
    untracked = run_git(
        "ls-files", "--others", "--exclude-standard"
    ).splitlines()
    return commits, list(dict.fromkeys(changed + untracked))


def confirm(prompt: str) -> bool:
    return input(prompt).strip().lower() in ("y", "yes", "e", "evet")


def build_local_msix(tag: str) -> Path:
    if sys.platform != "win32":
        raise RuntimeError("Yerel MSIX paketi Windows üzerinde oluşturulmalıdır.")

    output_path = BASE_DIR / "msix" / "output" / f"CamBridge-{tag}.msix"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            "--name",
            "CamBridge",
            "--icon",
            "assests/images/camBridge.ico",
            "--add-data",
            "assests;assests",
            "--collect-all",
            "cv2_enumerate_cameras",
            "main.py",
        ],
        cwd=BASE_DIR,
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "msix/build_msix.py",
            "--version",
            tag,
            "--output",
            str(output_path),
        ],
        cwd=BASE_DIR,
        check=True,
    )
    return output_path


def main() -> int:
    try:
        branch = run_git("branch", "--show-current")
        if branch != "main":
            raise ValueError(
                f"Bu yayın akışı main dalı için hazırlandı. Geçerli dal: {branch}"
            )

        staged = subprocess.run(
            ["git", "diff", "--cached", "--quiet"],
            cwd=BASE_DIR,
            check=False,
        )
        if staged.returncode == 1:
            raise ValueError(
                "Önceden stage edilmiş değişiklikler var. Önce commit edin "
                "veya stage'den çıkarın."
            )
        if staged.returncode != 0:
            raise RuntimeError("Git stage durumu kontrol edilemedi.")

        part = input(
            "Sürüm türü [patch/minor/major] (varsayılan: patch): "
        ).strip().lower() or "patch"
        version = next_version(current_version(), part)
        version_text = ".".join(str(component) for component in version)
        tag = f"v{version_text}"
        print(f"\nOluşturulacak sürüm: CamBridge {tag}")

        status = run_git("status", "--short")
        if status:
            print("\nCommit edilecek çalışma ağacı:")
            print(status)
            if not confirm("Değişiklikleri stage edip commit etmek için Y yazın: "):
                print("İşlem iptal edildi.")
                return 0
            run_git("add", "--all", capture_output=False)
            staged_files = run_git("diff", "--cached", "--name-only")
            if staged_files:
                print("\nCommit edilecek dosyalar:")
                print(staged_files)
                message = input(
                    "Commit mesajı (boş bırakırsanız varsayılan kullanılır): "
                ).strip() or "Prepare CamBridge release"
                run_git("commit", "-m", message, capture_output=False)

        base_tag = latest_tag()
        subjects, paths = collect_changes(base_tag)
        title, highlights = generate_release_notes(part, subjects, paths)
        print(f"\nSürüm notları: {title}")
        for highlight in highlights:
            print(f"- {highlight}")

        existing_local = run_git("tag", "--list", tag)
        existing_remote = run_git(
            "ls-remote", "--tags", "origin", f"refs/tags/{tag}"
        )
        if existing_local or existing_remote:
            raise ValueError(f"{tag} etiketi zaten mevcut.")

        if not confirm("\nmain dalını ve sürüm etiketini GitHub'a göndermek için Y yazın: "):
            print("İşlem iptal edildi.")
            return 0

        msix_path = build_local_msix(tag)
        run_git("push", "-u", "origin", "main", capture_output=False)
        tag_message = "\n".join(
            [f"CamBridge {tag}", "", title, *(f"- {highlight}" for highlight in highlights)]
        )
        run_git(
            "tag",
            "-a",
            tag,
            "-m",
            tag_message,
            capture_output=False,
        )
        run_git("push", "origin", tag, capture_output=False)
        print(
            f"\nCamBridge {tag} etiketi gönderildi. GitHub Actions testleri "
            "çalıştırıp EXE paketini GitHub Release'e ekleyecek."
        )
        print(f"MSIX paketi proje içinde kaydedildi: {msix_path}")
        print("MSIX paketi GitHub'a gönderilmedi.")
        return 0
    except (
        EOFError,
        OSError,
        ValueError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as error:
        print(f"[Hata] {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
